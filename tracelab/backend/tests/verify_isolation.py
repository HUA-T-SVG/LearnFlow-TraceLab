"""M1 读取、项目隔离与实验记录检查。

用法（后端已启动）：
    .venv\\Scripts\\python.exe tests\\verify_isolation.py --project-id proj_xxx

会核对指定项目的素材/异常是否与新建项目互相隔离，并补写一条实验指标，
用于验证重启后端后数据仍在。全部通过时退出码为 0。
"""

from __future__ import annotations

import argparse
import base64
import sys
import time

import requests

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


def tiny_png() -> bytes:
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--project-id", required=True)
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    session = requests.Session()
    session.trust_env = False

    project = session.get(f"{base}/api/v1/projects/{args.project_id}", timeout=10).json()
    check("指定项目存在", project.get("code") == 0, str(project)[:300])
    counts = (project.get("data") or {}).get("counts", {})
    check("项目统计里有素材与报错", counts.get("assets", 0) >= 2 and counts.get("traces", 0) >= 1, str(counts))

    assets = session.get(f"{base}/api/v1/projects/{args.project_id}/assets", timeout=10).json()["data"]
    kinds = {item["asset_type"] for item in assets["assets"]}
    check("素材包含板书与录音", {"blackboard_photo", "audio_clip"} <= kinds, str(kinds))
    check("素材总数与项目统计一致", assets["total"] == counts.get("assets", -1), f"{assets['total']} vs {counts.get('assets')}")

    reachable = 0
    for item in assets["assets"]:
        response = session.get(f"{base}{item['file_url']}", timeout=10)
        if response.status_code == 200 and len(response.content) > 0:
            reachable += 1
    check("每个素材的文件都能下载", reachable == assets["total"], f"{reachable}/{assets['total']}")

    traces = session.get(f"{base}/api/v1/projects/{args.project_id}/traces", timeout=10).json()["data"]
    check("异常记录可读回", traces["total"] >= 1, str(traces["total"]))
    if traces["traces"]:
        first = traces["traces"][0]
        check("异常带有出错行与变量形状", bool(first["code_snippet"]) and bool(first["tensor_summary"]), str(first)[:200])

    experiment = session.post(
        f"{base}/api/v1/experiments/log",
        json={
            "project_id": args.project_id,
            "run_name": f"verify_{time.strftime('%H%M%S')}",
            "hyperparams": {"lr": 0.001, "batch_size": 32, "scaler": "StandardScaler"},
            "metrics": {"val_acc": 0.912, "train_loss": 0.21},
            "hypothesis_note": "标准化后验证集更稳",
        },
        timeout=10,
    ).json()
    check("写入实验参数与指标", experiment.get("code") == 0, str(experiment)[:300])

    logs = session.get(f"{base}/api/v1/projects/{args.project_id}/experiments", timeout=10).json()["data"]
    latest = logs["experiments"][0] if logs["experiments"] else {}
    check(
        "实验指标回读一致",
        latest.get("metrics", {}).get("val_acc") == 0.912 and latest.get("hyperparams", {}).get("scaler") == "StandardScaler",
        str(latest)[:300],
    )

    created = session.post(
        f"{base}/api/v1/projects",
        json={"title": f"隔离检查 {time.strftime('%H:%M:%S')}", "course_name": "联调", "description": "空项目"},
        timeout=10,
    ).json()
    other_id = created["data"]["id"]
    other_assets = session.get(f"{base}/api/v1/projects/{other_id}/assets", timeout=10).json()["data"]
    other_traces = session.get(f"{base}/api/v1/projects/{other_id}/traces", timeout=10).json()["data"]
    check("新项目初始没有素材与报错", other_assets["total"] == 0 and other_traces["total"] == 0, str(other_traces))

    upload = session.post(
        f"{base}/api/v1/assets/upload",
        data={"project_id": other_id, "device_source": "phone", "asset_type": "blackboard_photo"},
        files={"file": ("isolated.png", tiny_png(), "image/png")},
        timeout=10,
    ).json()
    check("新项目可独立上传", upload.get("code") == 0, str(upload)[:300])

    assets_after = session.get(f"{base}/api/v1/projects/{args.project_id}/assets", timeout=10).json()["data"]
    check("原项目素材数量不受影响", assets_after["total"] == assets["total"], f"{assets_after['total']} vs {assets['total']}")

    removed = session.delete(f"{base}/api/v1/projects/{other_id}", timeout=10).json()
    gone = session.get(f"{base}/api/v1/projects/{other_id}/assets", timeout=10)
    check("测试项目已清理且返回 404", removed.get("code") == 0 and gone.status_code == 404, f"{removed} / {gone.status_code}")

    print(f"\n项目 {args.project_id}: 素材 {assets['total']}，异常 {traces['total']}，实验 {logs['total']}")
    print(f"结果: {PASSED} 通过, {len(FAILED)} 失败")
    if FAILED:
        print("失败项: " + ", ".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
