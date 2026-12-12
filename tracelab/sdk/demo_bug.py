"""可运行的维度报错示例。

先起后端，再执行：

    .venv\\Scripts\\python.exe demo_bug.py --project-id proj_xxx

会真实触发 numpy 的矩阵乘法、拼接维度错误；退出码为 1，终端里的
traceback 与平时完全一样。加 --dry-run 只打印将上报的 JSON，方便核对脱敏结果。
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import tracelab_hook  # noqa: E402

DEFAULT_SERVER = "http://127.0.0.1:8000"


def shape_mismatch() -> None:
    import numpy as np

    # 64 个样本、128 维特征，却用一个 (64, 10) 的权重去乘，真实 ValueError
    features = np.zeros((64, 128), dtype=np.float32)
    weight = np.zeros((64, 10), dtype=np.float32)
    merged = features @ weight
    print("不应执行到这里：", merged.shape)


def _load_private_sample():
    """模拟从本地成绩表读进来的数据，刻意放在别的函数里，避免字面量出现在报错行上下文。"""
    import numpy as np

    student_ids = np.arange(2024001, 2025001, dtype=np.int64)
    scores = np.full((800, 12), 92.5, dtype=np.float64)
    roster = {"示例同学": 92.5, "另一位同学": 88.0}
    return student_ids, scores, roster


def privacy_sample() -> None:
    import numpy as np

    student_ids, scores, roster = _load_private_sample()
    merged = np.concatenate([scores, student_ids], axis=1)
    print("不应执行到这里：", merged.shape, roster)


CASES = {"shape": shape_mismatch, "privacy": privacy_sample}


def main() -> int:
    parser = argparse.ArgumentParser(description="TraceLab 异常捕获示例")
    parser.add_argument("--project-id", default=os.getenv("TRACELAB_PROJECT_ID", ""))
    parser.add_argument("--server", default=os.getenv("TRACELAB_SERVER_URL", DEFAULT_SERVER))
    parser.add_argument("--case", choices=sorted(CASES), default="shape")
    parser.add_argument("--dry-run", action="store_true", help="只打印上报内容，不发请求")
    args = parser.parse_args()

    if not args.project_id:
        print("缺少项目 ID：加 --project-id proj_xxx，或设置环境变量 TRACELAB_PROJECT_ID", file=sys.stderr)
        return 2

    tracelab_hook.init(
        project_id=args.project_id,
        server_url=args.server,
        dry_run=args.dry_run or None,
        verbose=True,
    )

    case_name = {"shape": "矩阵维度不匹配", "privacy": "带私密数据的拼接错误"}[args.case]
    print(f"[demo] 项目 {args.project_id} · 场景：{case_name}")
    print(f"[demo] 上报地址 {args.server}" + ("（dry-run 不发送）" if args.dry_run else ""))
    CASES[args.case]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
