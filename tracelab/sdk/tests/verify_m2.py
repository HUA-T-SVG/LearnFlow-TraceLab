"""M2 自检：用本地假服务端收包，验证上报内容、脱敏与断线行为。

执行：.venv\\Scripts\\python.exe tests\\verify_m2.py
不依赖真实后端，适合交给验收同学先跑一遍。
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SDK_DIR = Path(__file__).resolve().parents[1]
DEMO = SDK_DIR / "demo_bug.py"
PYTHON = sys.executable

_received: list[dict] = []
_passed = 0
_failed: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    global _passed
    if condition:
        _passed += 1
        print(f"[PASS] {name}")
    else:
        _failed.append(name)
        print(f"[FAIL] {name} {detail}")


class Collector(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802  标准库要求的方法名
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        _received.append({"path": self.path, "payload": json.loads(raw), "raw": raw})
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"code":0,"message":"ok","data":{}}')

    def log_message(self, *args) -> None:
        return


def run_demo(server: str, case: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [PYTHON, str(DEMO), "--project-id", "proj_verify", "--server", server, "--case", case],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        cwd=str(SDK_DIR),
    )


def run_inline(code: str, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        [PYTHON, "-c", code],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        cwd=str(SDK_DIR),
    )


def main() -> int:
    server = ThreadingHTTPServer(("127.0.0.1", 0), Collector)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"

    shape = run_demo(base, "shape")
    check("脚本异常退出码为 1（异常没被吞掉）", shape.returncode == 1, str(shape.returncode))
    check("终端仍打印原始 traceback", "Traceback (most recent call last)" in shape.stderr, shape.stderr[:400])
    check("终端仍显示 ValueError 与维度信息", "ValueError" in shape.stderr and "matmul" in shape.stderr, shape.stderr[-300:])

    check("假服务端收到一次捕获请求", len(_received) == 1 and _received[0]["path"] == "/api/v1/traces/capture", str(_received)[:300])
    payload = _received[0]["payload"] if _received else {}
    check("error_type 为 ValueError", payload.get("error_type") == "ValueError", str(payload)[:200])
    check("code_snippet 命中出错行", "features @ weight" in payload.get("code_snippet", ""), payload.get("code_snippet", "")[:300])
    check(
        "tensor_summary 只有形状与类型",
        payload.get("tensor_summary", {}).get("features", "").startswith("ndarray(shape=[64, 128]"),
        str(payload.get("tensor_summary")),
    )
    check("上报里没有本机绝对路径", "D:\\\\" not in json.dumps(_received[0]["raw"] if _received else ""), _received[0]["raw"][:300] if _received else "")
    check("上报里没有数组数值", "[0. 0. 0." not in (_received[0]["raw"] if _received else ""), "")

    _received.clear()
    privacy = run_demo(base, "privacy")
    check("隐私样例同样保留 traceback", "Traceback" in privacy.stderr and privacy.returncode == 1, privacy.stderr[-300:])
    privacy_raw = _received[0]["raw"] if _received else ""
    check("隐私样例有上报", bool(privacy_raw), "")
    check("学号数值没有发出", "2024001" not in privacy_raw, privacy_raw[:500])
    check("成绩数值没有发出", "92.5" not in privacy_raw, privacy_raw[:500])
    check("花名册姓名没有发出", "示例同学" not in privacy_raw and "另一位同学" not in privacy_raw, privacy_raw[:500])
    check("完整路径没有发出", "D:\\\\软件创新大赛" not in privacy_raw, privacy_raw[:500])
    privacy_payload = _received[0]["payload"] if _received else {}
    check(
        "隐私样例仍保留形状摘要",
        privacy_payload.get("tensor_summary", {}).get("scores", "").startswith("ndarray(shape=[800, 12]"),
        str(privacy_payload.get("tensor_summary")),
    )

    offline = run_demo("http://127.0.0.1:9", "shape")
    check("后端断开时脚本异常仍完整显示", offline.returncode == 1 and "ValueError" in offline.stderr, offline.stderr[-300:])

    # 只测 SDK 上报，排除解释器启动、numpy 与 IPython 加载时间。
    timed = run_inline("""
import time, requests, tracelab_hook as hook
hook.init("proj_verify", server_url="http://127.0.0.1:9", dry_run=False)
started = time.perf_counter()
sent = hook._post("/api/v1/traces/capture", {"project_id": "proj_verify"})
print(time.perf_counter() - started)
assert not sent
""", timeout=30)
    elapsed = float(timed.stdout.strip().splitlines()[-1]) if timed.returncode == 0 else float("inf")
    check("断开时上报等待有上限（<6s）", elapsed < 6, f"{elapsed:.2f}s {timed.stderr[-200:]}")

    _received.clear()
    bad_metrics = run_inline(f"""
import tracelab_hook as hook
hook.init("proj_verify", server_url={base!r})
assert hook.log_experiment("bad", metrics={{"loss": [float("nan"), float("inf"), 0.5]}})
""")
    check("非有限指标明确提示并保留其余实验数据",
          bad_metrics.returncode == 0 and "null" in bad_metrics.stderr and len(_received) == 1
          and _received[0]["payload"]["metrics"]["loss"] == [None, None, 0.5], bad_metrics.stderr[-300:])

    _received.clear()
    ipython_code = f"""
import sys
sys.path.insert(0, r"{SDK_DIR}")
from IPython.core.interactiveshell import InteractiveShell
import tracelab_hook

shell = InteractiveShell.instance()
# 复刻真实 Notebook：IPython 预置名先于学生变量出现在用户命名空间里
shell.user_ns.update({{
    "_ih": [], "_oh": {{}}, "_dh": [], "In": [], "Out": {{}},
    "exit": object(), "quit": object(),
    "_": "", "_i": "", "_ii": "", "_iii": "", "_i1": "",
}})
tracelab_hook.init(project_id="proj_verify", server_url="{base}")
shell.run_cell("import numpy as np\\nX = np.zeros((64, 128))\\nW = np.zeros((64, 10))\\nX @ W")
tracelab_hook.shutdown()
"""
    notebook = run_inline(ipython_code)
    notebook_output = (notebook.stdout or "") + (notebook.stderr or "")
    check(
        "Jupyter 单元报错后仍显示 traceback",
        "ValueError" in notebook_output and "matmul" in notebook_output,
        notebook_output[-500:],
    )
    check("Jupyter 路径也上报了异常", len(_received) == 1 and _received[0]["path"] == "/api/v1/traces/capture", str(_received)[:200])
    jupyter_payload = _received[0]["payload"] if _received else {}
    summary = jupyter_payload.get("tensor_summary", {})
    check("Jupyter 摘要包含 X 与 W", {"X", "W"} <= set(summary), str(summary))
    check(
        "Jupyter 摘要没有被 IPython 注入变量占满",
        not (
            set(summary)
            & {"_ih", "_oh", "_dh", "In", "Out", "get_ipython", "exit", "quit", "_", "_i", "_ii", "_iii", "_i1"}
        ),
        str(summary),
    )
    check(
        "Jupyter X 形状与类型正确",
        summary.get("X", "").startswith("ndarray(shape=[64, 128]"),
        summary.get("X", ""),
    )
    check(
        "Jupyter W 形状与类型正确",
        summary.get("W", "").startswith("ndarray(shape=[64, 10]"),
        summary.get("W", ""),
    )
    check(
        "Jupyter 代码片段来自单元",
        "X @ W" in jupyter_payload.get("code_snippet", ""),
        jupyter_payload.get("code_snippet", "")[:300],
    )

    _received.clear()
    exp_code = f"""
import sys
sys.path.insert(0, r"{SDK_DIR}")
import tracelab_hook

tracelab_hook.init(project_id="proj_verify", server_url="{base}")

@tracelab_hook.track_exp(run_name="exp_verify_01", hyperparams={{"scaler": "StandardScaler"}})
def train(lr, epochs=5):
    return {{"val_acc": 0.912, "train_loss": 0.21}}

train(0.001)
tracelab_hook.shutdown()
"""
    experiment = run_inline(exp_code)
    check("track_exp 执行无错误", experiment.returncode == 0, (experiment.stderr or "")[-400:])
    check("track_exp 上报到实验接口", bool(_received) and _received[0]["path"] == "/api/v1/experiments/log", str(_received)[:200])
    exp_payload = _received[0]["payload"] if _received else {}
    check(
        "超参包含装饰器参数与函数入参",
        exp_payload.get("hyperparams", {}).get("scaler") == "StandardScaler"
        and exp_payload.get("hyperparams", {}).get("lr") == 0.001
        and exp_payload.get("hyperparams", {}).get("epochs") == 5,
        str(exp_payload.get("hyperparams")),
    )
    check("指标来自函数返回值", exp_payload.get("metrics", {}).get("val_acc") == 0.912, str(exp_payload.get("metrics")))

    server.shutdown()
    print(f"\n结果: {_passed} 通过, {len(_failed)} 失败")
    if _failed:
        print("失败项: " + ", ".join(_failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
