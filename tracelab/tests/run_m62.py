"""Isolated board recognition rehearsal. No real provider, key or user data."""
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

import requests
from PIL import Image

from run_m4 import BACKEND, FRONTEND, NODE, PYTHON, TESTS, VITE, check_offline_version, port, run, serve

FAKE = "local-test-placeholder-only"
MODE = "ocr_flash"


def mock_server():
    base = Path(os.environ["TRACELAB_DATA_DIR"]).parent
    if not base.name.startswith("tracelab-m62-") or os.environ.get("TRACELAB_AI_API_KEY") != FAKE:
        raise RuntimeError("Use run_m62.py without arguments")
    sys.path.insert(0, str(BACKEND))
    import uvicorn
    from app.services import vision
    from app.main import app

    def mock(path, body, mime, key):
        assert key == FAKE
        with (base / "calls").open("a") as f:
            print(path, file=f)
        if path == "/v1/tools/ocr":
            assert b"rich_layout_recognition" in body
            for _ in range(250):
                if not (base / "hold").exists():
                    break
                time.sleep(.04)
            if (base / "fail").exists():
                raise vision.RecognitionError("模拟网络超时")
            raw = ("<｜ref｜>标题<｜/ref｜><｜box｜>[[40,72,480,198]]<｜/box｜>第 3 讲  线性模型\n"
                   "<｜ref｜>公式<｜/ref｜><｜box｜>[[40,290,450,480]]<｜/box｜>Y = X W + b\n"
                   "<｜ref｜>公式<｜/ref｜><｜box｜>[[40,620,760,780]]<｜/box｜>(n × d) · (d × k) → (n × k)")
            return {"page_count": 1, "pages": [{"index": 0, "text": raw, "finish_reason": "stop"}]}
        assert path == "/v1/chat/completions"
        review = {"transcription": "第 3 讲  线性模型\nY = XW + b\n(n × d) · (d × k) → (n × k)",
                  "uncertain": [1], "note": "请核对第二行的 W 是否带有下标。"}
        return {"choices": [{"message": {"content": json.dumps(review)}, "finish_reason": "stop"}],
                "usage": {"total_tokens": 268}}

    vision._post = mock
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[2]), log_level="warning")


def dpapi(base):
    if os.name != "nt":
        return
    env = dict(os.environ, LOCALAPPDATA=str(base / "isolated"))
    (base / "isolated").mkdir()
    cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
           str(BACKEND / "Start-TraceLab.ps1"), "-Mode", "ocr", "-CheckOnly"]
    def check(*args):
        output = subprocess.check_output(cmd + list(args), env=env, timeout=30)
        assert FAKE.encode() not in output and b"Configured: True Vision: ocr Auto: False" in output
    check("-SaveKey")
    assert FAKE.encode() not in (base / "isolated/TraceLab/deepseek.dpapi").read_bytes()
    env.pop("TRACELAB_AI_API_KEY")
    check()
    print("PASS DPAPI save and reload in temporary profile with fake key")


def integration(base, api):
    def call(method, path, status=200, **kw):
        r = requests.request(method, api + "/api/v1" + path, timeout=5, **kw)
        assert FAKE not in r.text
        assert r.status_code == status, (method, path, r.status_code, r.text[:160])
        if status == 200:
            return r.json()["data"]

    def create():
        return "/projects/" + call("POST", "/projects", json={"title": "OCR", "course_name": "试验"})["id"]

    def upload(root, op, color="white", kind="blackboard_photo"):
        img = io.BytesIO()
        Image.new("RGB", (80, 60), color).save(img, "PNG")
        return call("POST", "/assets/upload", files={"file": ("board.png", img.getvalue(), "image/png")},
                    data={"project_id": root.split("/")[-1], "operation_id": op, "device_source": "phone",
                          "asset_type": kind})

    def wait(root, asset, state):
        for _ in range(100):
            rows = call("GET", root + "/assets")["assets"]
            row = next(r for r in rows if r["asset_id"] == asset)
            if row["recognition"]["state"] == state:
                return row
            time.sleep(.06)
        raise AssertionError(row["recognition"])

    def count():
        return (base / "calls").read_text().count("/tools/ocr") if (base / "calls").exists() else 0

    hold, fail = base / "hold", base / "fail"
    a, b = create(), create()
    hold.touch()
    first = upload(a, "one")
    asset = first["asset_id"]
    assert first["recognition"]["state"] == "running"
    assert requests.get(api + first["file_url"], timeout=3).content.startswith(b"\x89PNG")
    assert upload(a, "one")["asset_id"] == asset
    duplicate = upload(a, "two")
    assert duplicate["recognition"]["ticket"] == first["recognition"]["ticket"]
    path = "/assets/" + asset + "/recognize"
    call("POST", b + path, 404, json={"mode": MODE})
    call("POST", a + path, 409, json={"mode": "ocr"})
    call("POST", a + path, json={"mode": MODE})
    with closing(sqlite3.connect(base / "data/tracelab.db")) as db:
        db.execute("UPDATE study_assets SET corrected_content='人工保留' WHERE id=?", (asset,))
        db.commit()
        hold.unlink()
        row = wait(a, asset, "ready")
        assert row["corrected_content"] == "人工保留" and "X W" in row["raw_content"]
        assert "XW" in row["recognition"]["review_text"]
        assert row["confidence"] is None and len(row["uncertain_boxes"]) == 1
        assert row["recognition"]["tokens"] == 268 and row["recognition"]["pages"] == 1
        assert wait(a, duplicate["asset_id"], "ready")["recognition"]["cached"]
        cached = upload(a, "three")
        assert cached["recognition"]["cached"] and not cached["corrected_content"] and count() == 1
        assert upload(a, "hand", "red", "handwriting")["recognition"] is None
        print("PASS nonblocking upload, duplicate operations, manual content, project isolation and cache")
        fail.touch()
        bad = upload(b, "failed")["asset_id"]
        rec = wait(b, bad, "failed")["recognition"]
        fail.unlink()
        assert upload(b, "repeat")["recognition"]["state"] == "failed" and count() == 2
        retry = b + "/assets/" + bad + "/recognize"
        call("POST", retry, 409, json={"mode": MODE})
        call("POST", retry, json={"mode": MODE, "ticket": rec["ticket"]})
        wait(b, bad, "ready")
        assert "上限" in upload(b, "limit", "red")["recognition"]["note"] and count() == 3
        print("PASS failure, explicit retry, stale request, limit and no implicit rebilling")
        hold.touch()
        c = create()
        late = upload(c, "late")["asset_id"]
        for _ in range(50):
            if count() == 4:
                break
            time.sleep(.03)
        assert count() == 4
        sent = (base / "calls").read_text()
        call("DELETE", c)
        hold.unlink()
        time.sleep(.4)
        assert (base / "calls").read_text() == sent
        assert not db.execute("SELECT * FROM image_recognitions WHERE asset_id=?", (late,)).fetchall()
        assert not db.execute("SELECT * FROM study_assets WHERE id=?", (late,)).fetchall()
        print("PASS late result after project deletion discarded")
    return a, asset


def main():
    api_port, ui_port = port(), port()
    api, site = "http://127.0.0.1:" + api_port, "http://127.0.0.1:" + ui_port
    with tempfile.TemporaryDirectory(prefix="tracelab-m62-") as tmp:
        base = Path(tmp)
        for key in list(os.environ):
            if key.startswith(("TRACELAB_", "VITE_TRACELAB_")):
                del os.environ[key]
        os.environ.update(TRACELAB_DATA_DIR=str(base / "data"), TRACELAB_CORS_ORIGINS=site,
                          TRACELAB_SERVER_URL=api, VITE_TRACELAB_API_BASE=api, ZHIXU_URL=site,
                          TRACELAB_VISION_MODE=MODE, TRACELAB_VISION_AUTO="1", TRACELAB_VISION_LIMIT="2",
                          TRACELAB_AI_PROVIDER="deepseek", TRACELAB_AI_API_KEY=FAKE,
                          TRACELAB_AI_MODEL_NAME="deepseek-flash", NO_PROXY="127.0.0.1,localhost",
                          TRACELAB_SCREENSHOTS=os.getenv("M62_SCREENSHOTS", str(base / "shots")))
        cmd = [PYTHON, "-B", str(Path(__file__).resolve()), "--mock", api_port]
        with serve(cmd, BACKEND, api + "/api/v1/health"):
            root, asset = integration(base, api)
        os.environ["TRACELAB_VISION_AUTO"] = "0"
        dist = base / "dist"
        run(NODE, VITE, "build", "--outDir", dist, "--logLevel", "error", cwd=FRONTEND)
        check_offline_version(dist)
        ui = [NODE, VITE, "preview", "--host", "127.0.0.1", "--port", ui_port, "--outDir", dist, "--strictPort"]
        with serve(cmd, BACKEND, api + "/api/v1/health"), serve(ui, FRONTEND, site):
            rows = requests.get(api + "/api/v1" + root + "/assets", timeout=4).json()["data"]["assets"]
            assert next(r for r in rows if r["asset_id"] == asset)["recognition"]["state"] == "ready"
            print("PASS persisted recognition after restart")
            run(NODE, "ui_m62.cjs", cwd=TESTS)
        dpapi(base)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--mock"]:
        mock_server()
    else:
        main()
