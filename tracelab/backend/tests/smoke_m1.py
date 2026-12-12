"""M1 冒烟测试。

真实启动后端后执行：.venv\\Scripts\\python.exe tests\\smoke_m1.py
会新建一个项目，上传图片与音频，上报一次异常，写一条实验日志，
再核对读取接口与四类错误响应。全部通过时退出码为 0。
"""

from __future__ import annotations

import argparse
import base64
import io
import math
import struct
import sys
import time
import wave
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_IMAGE = REPO_ROOT / "tracelab_phone_capture.jpg"

_passed = 0
_failed: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> bool:
    global _passed
    if condition:
        _passed += 1
        print(f"[PASS] {name}")
    else:
        _failed.append(name)
        print(f"[FAIL] {name} {detail}")
    return condition


def make_wav(seconds: float = 1.0) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        frames = b"".join(
            struct.pack("<h", int(12000 * math.sin(2 * math.pi * 440 * i / 16000)))
            for i in range(int(16000 * seconds))
        )
        handle.writeframes(frames)
    return buffer.getvalue()


def tiny_png() -> bytes:
    # 1x1 透明 PNG，用作接口连通性检查，真实识别由前端上传原图
    return base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--image", type=Path, default=None)
    parser.add_argument("--audio", type=Path, default=None)
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    session = requests.Session()
    session.trust_env = False

    health = session.get(f"{base}/api/v1/health", timeout=10).json()
    check("健康检查返回 code=0", health.get("code") == 0)
    check("数据库连接正常", health.get("data", {}).get("db") == "ok", str(health))
    check("健康检查隐藏路径和连接串", not {"data_dir", "database_url"}.intersection(health["data"]))
    check("静态服务不提供数据库", session.head(f"{base}/static/tracelab.db", timeout=10).status_code == 404)

    title = f"M1 冒烟测试 {time.strftime('%H:%M:%S')}"
    created = session.post(
        f"{base}/api/v1/projects",
        json={"title": title, "course_name": "机器学习", "description": "接口自检"},
        timeout=10,
    ).json()
    project = created.get("data") or {}
    project_id = project.get("id", "")
    check("创建项目", created.get("code") == 0 and project_id.startswith("proj_"), str(created))

    listed = session.get(f"{base}/api/v1/projects", timeout=10).json()
    check(
        "项目列表包含新项目",
        any(item["id"] == project_id for item in listed.get("data", {}).get("projects", [])),
        str(listed),
    )

    image_path = args.image if args.image else DEFAULT_IMAGE
    image_bytes = image_path.read_bytes() if image_path.exists() else tiny_png()
    image_name = image_path.name if image_path.exists() else "board.png"
    if not image_path.exists():
        print(f"[WARN] 未找到 {image_path}，改用 1x1 PNG 检查接口")

    uploaded = session.post(
        f"{base}/api/v1/assets/upload",
        data={
            "project_id": project_id,
            "device_source": "phone",
            "asset_type": "blackboard_photo",
            "audio_timestamp_sec": "0",
        },
        files={"file": (image_name, image_bytes, "image/jpeg" if image_name.endswith(".jpg") else "image/png")},
        timeout=30,
    ).json()
    asset = uploaded.get("data") or {}
    check("上传板书图片", uploaded.get("code") == 0 and asset.get("asset_id", "").startswith("ast_"), str(uploaded)[:400])
    check("返回可访问的 file_url", str(asset.get("file_url", "")).startswith("/static/"), str(asset.get("file_url")))
    if asset.get("file_url"):
        static = session.get(f"{base}{asset['file_url']}", timeout=10)
        check("静态文件下载内容一致", static.status_code == 200 and static.content == image_bytes, f"status={static.status_code}")

    audio_bytes = args.audio.read_bytes() if args.audio else make_wav()
    audio_name = args.audio.name if args.audio else "recording.wav"
    audio_upload = session.post(
        f"{base}/api/v1/assets/upload",
        data={
            "project_id": project_id,
            "device_source": "phone",
            "asset_type": "audio_clip",
            "audio_timestamp_sec": str(time.time()),
        },
        files={"file": (audio_name, audio_bytes, "audio/wav")},
        timeout=30,
    ).json()
    check("上传课堂录音", audio_upload.get("code") == 0, str(audio_upload)[:400])

    assets = session.get(f"{base}/api/v1/projects/{project_id}/assets", timeout=10).json()
    check("按项目读取素材返回 2 条", assets.get("data", {}).get("total") == 2, str(assets)[:400])

    trace = session.post(
        f"{base}/api/v1/traces/capture",
        json={
            "project_id": project_id,
            "error_type": "RuntimeError",
            "error_message": "mat1 and mat2 shapes cannot be multiplied (64x128 and 64x10)",
            "code_snippet": "15: out = torch.matmul(x, self.W2)",
            "tensor_summary": {"x": "Tensor(shape=[64, 128])", "self.W2": "Tensor(shape=[64, 10])"},
        },
        timeout=10,
    ).json()
    trace_id = (trace.get("data") or {}).get("trace_id", "")
    check("上报异常", trace.get("code") == 0 and trace_id.startswith("tr_"), str(trace)[:400])
    check("默认只解锁 L1", (trace.get("data") or {}).get("unlocked_level") == 1, str(trace)[:200])

    resolved = session.patch(f"{base}/api/v1/traces/{trace_id}/resolve", timeout=10).json()
    check("标记异常已修复", (resolved.get("data") or {}).get("is_resolved") is True, str(resolved)[:200])

    experiment = session.post(
        f"{base}/api/v1/experiments/log",
        json={
            "project_id": project_id,
            "run_name": "exp_01_baseline",
            "hyperparams": {"lr": 0.001, "batch_size": 32, "scaler": "StandardScaler"},
            "metrics": {"val_acc": 0.912, "train_loss": 0.21},
            "hypothesis_note": "加入标准化后收敛更稳",
            "linked_asset_ids": [asset.get("asset_id", "")],
        },
        timeout=10,
    ).json()
    check("记录实验指标", experiment.get("code") == 0, str(experiment)[:300])

    experiments = session.get(f"{base}/api/v1/projects/{project_id}/experiments", timeout=10).json()
    first = (experiments.get("data") or {}).get("experiments", [{}])[0]
    check(
        "实验记录可回读且指标完整",
        experiments.get("data", {}).get("total") == 1 and first.get("metrics", {}).get("val_acc") == 0.912,
        str(experiments)[:400],
    )

    missing = session.get(f"{base}/api/v1/projects/proj_missing/assets", timeout=10)
    check(
        "不存在的项目返回 404/40401",
        missing.status_code == 404 and missing.json().get("code") == 40401,
        f"status={missing.status_code} body={missing.text[:200]}",
    )

    bad_type = session.post(
        f"{base}/api/v1/assets/upload",
        data={"project_id": project_id, "device_source": "phone", "asset_type": "video"},
        files={"file": ("clip.mp4", b"\x00\x00\x00", "video/mp4")},
        timeout=10,
    )
    check(
        "非法 asset_type 返回 40001",
        bad_type.status_code == 400 and bad_type.json().get("code") == 40001,
        f"status={bad_type.status_code} body={bad_type.text[:200]}",
    )

    wrong_file = session.post(
        f"{base}/api/v1/assets/upload",
        data={"project_id": project_id, "device_source": "phone", "asset_type": "blackboard_photo"},
        files={"file": ("note.txt", b"not an image", "text/plain")},
        timeout=10,
    )
    check(
        "错误文件类型返回 41501",
        wrong_file.status_code == 415 and wrong_file.json().get("code") == 41501,
        f"status={wrong_file.status_code} body={wrong_file.text[:200]}",
    )

    bad_body = session.post(f"{base}/api/v1/projects", json={"title": "只有标题"}, timeout=10)
    check(
        "缺字段返回 40001",
        bad_body.status_code == 400 and "course_name" in bad_body.text,
        f"status={bad_body.status_code} body={bad_body.text[:200]}",
    )

    print(f"\n项目 ID: {project_id}")
    print(f"素材 ID: {asset.get('asset_id')} / {audio_upload.get('data', {}).get('asset_id')}")
    print(f"异常 ID: {trace_id}")
    print(f"结果: {_passed} 通过, {len(_failed)} 失败")
    if _failed:
        print("失败项: " + ", ".join(_failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
