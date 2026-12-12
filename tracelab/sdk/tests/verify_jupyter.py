"""真实 Jupyter 内核回归测试（F1）。

用 nbclient 执行一个两单元 Notebook：第一单元初始化钩子，第二单元制造
numpy 维度错误，然后回查后端最新异常的 tensor_summary。IPython 会往
用户命名空间里塞 _ih/_oh/In/Out 等名字，本测试要求 X/W 仍然出现在摘要里。

依赖（开发环境额外安装，不进 requirements.txt）：
    ipykernel nbclient nbformat

执行：.venv\\Scripts\\python.exe ..\\sdk\\tests\\verify_jupyter.py
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
import time
from pathlib import Path

import nbformat
import requests
from nbclient import NotebookClient

SDK_DIR = Path(__file__).resolve().parents[1]

# 验收报告 F1 里实际出现的 12 个 IPython 注入名，再补几个常见变体
INTERNAL_NAMES = {
    "_", "_ih", "_oh", "_dh", "In", "Out", "get_ipython", "exit", "quit", "open", "display", "_exit_code",
}
INTERNAL_PATTERN = re.compile(r"_(?:i+|o+)+$|_i\d+$|_o\d+$|_\d+$")

PASSED = 0
FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    global PASSED
    if ok:
        PASSED += 1
        print(f"[PASS] {name}")
    else:
        FAILED.append(name)
        print(f"[FAIL] {name} {detail}")


def is_internal(name: str) -> bool:
    return name in INTERNAL_NAMES or name.startswith("__") or bool(INTERNAL_PATTERN.fullmatch(name))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    session = requests.Session()
    session.trust_env = False

    created = session.post(
        f"{base}/api/v1/projects",
        json={
            "title": f"Jupyter 回归 {time.strftime('%H%M%S')}",
            "course_name": "机器学习",
            "description": "F1：IPython 注入变量不得挤掉学生变量",
        },
        timeout=10,
    ).json()
    project_id = created["data"]["id"]

    init_cell = "\n".join(
        [
            "import sys",
            f'sys.path.insert(0, r"{SDK_DIR}")',
            "import tracelab_hook",
            f'tracelab_hook.init(project_id="{project_id}", server_url="{base}")',
            'print("hook_ready")',
        ]
    )
    error_cell = "\n".join(
        [
            "import numpy as np",
            "X = np.zeros((64, 128), dtype=np.float32)",
            "W = np.zeros((64, 10), dtype=np.float32)",
            "X @ W",
        ]
    )
    after_cell = 'print("after_error_cell_ok")'

    notebook = nbformat.v4.new_notebook(
        cells=[
            nbformat.v4.new_code_cell(init_cell),
            nbformat.v4.new_code_cell(error_cell),
            nbformat.v4.new_code_cell(after_cell),
        ]
    )

    with tempfile.TemporaryDirectory() as workdir:
        client = NotebookClient(
            notebook,
            timeout=args.timeout,
            kernel_name="python3",
            allow_errors=True,
            resources={"metadata": {"path": workdir}},
        )
        client.execute()

    error_outputs = [out for out in notebook.cells[1].outputs if out.output_type == "error"]
    check(
        "Notebook 单元照常显示原始异常",
        len(error_outputs) == 1 and error_outputs[0].ename == "ValueError",
        str([(out.ename, out.evalue[:80]) for out in error_outputs]),
    )
    after_text = "".join(
        out.get("text", "") for out in notebook.cells[2].outputs if out.output_type == "stream"
    )
    check("报错后内核仍可继续执行", "after_error_cell_ok" in after_text, after_text[:120])

    traces = None
    for _ in range(20):
        data = session.get(f"{base}/api/v1/projects/{project_id}/traces", timeout=10).json()["data"]
        if data["total"]:
            traces = data
            break
        time.sleep(0.25)

    check("后端收到 Notebook 上报的异常", bool(traces), "5 秒内没有新异常")

    if traces:
        latest = traces["traces"][0]
        summary = latest["tensor_summary"]
        print(f"变量摘要: {summary}")
        check("异常落在同一项目", latest["project_id"] == project_id, latest["project_id"])
        check("报错行仍被定位", "X @ W" in latest["code_snippet"], latest["code_snippet"][-120:])
        check("X 与 W 都进入变量摘要", {"X", "W"} <= set(summary), str(summary))
        check(
            "X 形状与类型正确",
            summary.get("X", "").startswith("ndarray(shape=[64, 128], dtype=float32)"),
            summary.get("X", ""),
        )
        check(
            "W 形状与类型正确",
            summary.get("W", "").startswith("ndarray(shape=[64, 10], dtype=float32)"),
            summary.get("W", ""),
        )
        internals = sorted(name for name in summary if is_internal(name))
        check("摘要里没有 IPython 注入变量", not internals, str(internals))
        check("摘要不超过 12 项", len(summary) <= 12, f"{len(summary)} 项: {list(summary)}")

    session.delete(f"{base}/api/v1/projects/{project_id}", timeout=10)
    print(f"\n项目 {project_id} 已清理")
    print(f"结果: {PASSED} 通过, {len(FAILED)} 失败")
    if FAILED:
        print("失败项: " + ", ".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
