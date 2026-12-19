"""Offline ASR integration. Uses synthetic timing, a temporary database and local mock replies."""
import io
import math
import os
import sqlite3
import struct
import sys
import tempfile
import time
import wave
from contextlib import closing, contextmanager
from pathlib import Path

import requests

from run_m4 import BACKEND, FRONTEND, NODE, PYTHON, TESTS, VITE, port, run, serve

FAKE = "offline-m62-audio-placeholder"
LINES = ["先看输入矩阵，三十二行代表三十二个样本。", "矩阵乘法要求左矩阵的列数等于右矩阵的行数。", "最后检查输出维度，再把结果写进实验报告。"]


def mock_server():
    root = Path(os.environ["TRACELAB_DATA_DIR"]).parent
    if not root.name.startswith("tracelab-asr-") or os.environ.get("TRACELAB_AI_API_KEY") != FAKE:
        raise RuntimeError("Run the test launcher first")
    sys.path.insert(0, str(BACKEND))
    import uvicorn
    from app.services import asr, vision
    from app.main import app

    def mock(path, body, mime, key):
        assert key == FAKE and path == "/v1/tools/asr" and b"filename=\"clip.wav\"" in body
        with wave.open(io.BytesIO(body[body.index(b"RIFF"):])) as audio:
            duration = audio.getnframes() // 16
        with (root / "calls").open("a") as f:
            print(duration, file=f)
        index = len((root / "calls").read_text().splitlines())
        for _ in range(250):
            if not (root / "hold").exists():
                break
            time.sleep(.04)
        if index == 2:
            raise asr.RecognitionError("模拟第二段网络中断")
        # 第 2 次中断，第 3 次续传，第 5 次删除项目，第 6 次开始独立 UI 样例。
        line = {1: 0, 3: 1, 4: 2, 5: 0, 6: 0, 7: 1, 8: 2, 9: 0, 10: 1, 11: 2}[index]
        return {"text": LINES[line], "duration_ms": duration}

    asr._post = vision._post = mock
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[2]), log_level="warning")


def integration(base, api):
    def call(method, route, code=200, **kwargs):
        res = requests.request(method, api + "/api/v1" + route, timeout=6, **kwargs)
        assert FAKE not in res.text
        assert res.status_code == code, (res.status_code, res.text[:150])
        if code == 200:
            return res.json()["data"]

    def create(title):
        return "/projects/" + call("POST", "/projects", json={"title": title, "course_name": "机器学习"})["id"]

    def upload(project, seconds=56):
        buf = io.BytesIO()
        with wave.open(str(TESTS / "fixtures/sample_lecture.wav")) as sample:
            raw = sample.readframes(sample.getnframes())
        with wave.open(buf, "wb") as f:
            f.setparams((1, 2, 16000, 0, "NONE", "test"))
            f.writeframes(raw * (seconds//2))
        row = call("POST", "/assets/upload", files={"file": ("voice.wav", buf.getvalue(), "audio/wav")},
                   data={"project_id": project.split("/")[-1], "asset_type": "audio_clip",
                         "device_source": "phone", "audio_timestamp_sec": "365.5"})
        assert row["transcription"]["state"] == "idle"
        return row["asset_id"]

    def start(project, asset, code=200, ticket="", consent=True):
        return call("POST", project+"/assets/"+asset+"/transcribe", code,
                    json={"consent": consent, "ticket": ticket})

    def wait(project, asset, state):
        for _ in range(130):
            rows = call("GET", project+"/assets")["assets"]
            row = next(r for r in rows if r["asset_id"] == asset)
            if row["transcription"]["state"] == state:
                return row
            time.sleep(.05)
        raise AssertionError(row["transcription"])

    def calls():
        p = base / "calls"
        return list(map(int, p.read_text().splitlines())) if p.exists() else []

    hold = base / "hold"
    a, b = create("分段恢复"), create("隔离项目")
    x, y = upload(a), upload(a)
    start(b, x, 404)
    start(a, x, 400, consent=False)
    start(a, x, 400, consent="true")
    assert not calls()
    hold.touch()
    job = start(a, x)["transcription"]
    assert job["state"] == "running"
    assert start(a, x)["transcription"]["ticket"] == job["ticket"]
    assert start(a, y)["transcription"]["ticket"] == job["ticket"]
    with closing(sqlite3.connect(base/"data/tracelab.db")) as db:
        db.execute("UPDATE study_assets SET corrected_content='人工稿' WHERE id=?", (x,))
        db.commit()
        hold.unlink()
        failed = wait(a, x, "failed")["transcription"]
        assert len(failed["segments"]) == 1 and len(calls()) == 2
        assert wait(a, y, "failed")["transcription"]["segments"] == failed["segments"]
        start(a, x, 409)
        start(a, x, ticket=failed["ticket"])
        row = wait(a, x, "ready")
        segments = row["transcription"]["segments"]
        assert row["corrected_content"] == "人工稿" and row["raw_content"] == "\n".join(LINES)
        assert row["audio_timestamp_sec"] == 365.5
        assert len(segments) == 3 and segments[0]["start_ms"] == 0 and segments[-1]["end_ms"] == 56000
        assert [s["start_ms"] for s in segments[1:]] == [s["end_ms"] for s in segments[:-1]]
        assert len(calls()) == 4 and calls()[1] == calls()[2]
        assert wait(a, y, "ready")["corrected_content"] == ""
        cached = start(a, upload(a))
        assert cached["transcription"]["cached"] and cached["raw_content"] == row["raw_content"]
        assert len(calls()) == 4
        print("PASS consent, isolation, shared job, persisted partial transcript, resume, manual content and cache")
        z = upload(b)
        hold.touch()
        start(b, z)
        for _ in range(100):
            if len(calls()) == 5:
                break
            time.sleep(.04)
        assert len(calls()) == 5
        call("DELETE", b)
        hold.unlink()
        time.sleep(.5)
        assert len(calls()) == 5
        assert not db.execute("SELECT * FROM audio_transcriptions WHERE asset_id=?", (z,)).fetchall()
        print("PASS project deletion stops next segment and late result")
        db.execute("UPDATE audio_transcriptions SET charged_seconds=120 WHERE asset_id=?", (x,))
        db.commit()
        short = upload(a, 2)
        start(a, short)
        assert "额度" in wait(a, short, "failed")["transcription"]["note"] and len(calls()) == 5
        print("PASS project time limit stops external submission")
    ui = create("矩阵乘法与维度检查")
    upload(ui)
    return a, x, ui


def aac_playback(api, base):
    """ADTS with long silences and a late tone. The original browser duration is unreliable."""
    import av
    encoded = io.BytesIO()
    tone = b"".join(struct.pack("<h", int(12000*math.sin(2*math.pi*880*i/16000))) for i in range(1600))
    with av.open(encoded, "w", format="adts") as out:
        stream = out.add_stream("aac", rate=16000)
        stream.layout = "mono"
        for i in range(560):
            frame = av.AudioFrame("s16", "mono", 1600)
            frame.sample_rate = 16000
            frame.planes[0].update(tone if i in (10, 100, 260, 400, 520, 553) else bytes(3200))
            out.mux(stream.encode(frame))
        out.mux(stream.encode())
    raw = encoded.getvalue()
    pid = requests.post(api+"/api/v1/projects", json={"title": "AAC 回听", "course_name": "信号"}, timeout=5).json()["data"]["id"]
    def upload(data):
        return requests.post(api+"/api/v1/assets/upload", timeout=5,
                             files={"file": ("clip.aac", data, "audio/aac")},
                             data={"project_id": pid, "asset_type": "audio_clip",
                                   "device_source": "phone"}).json()["data"]
    item = upload(raw)
    url = api + item["playback_url"]
    original = api + item["file_url"]
    assert requests.get(original, timeout=5).content == raw
    assert requests.get(url.replace(pid, "proj_wrong"), timeout=5).status_code == 404
    assert requests.get(original[:-4]+".playback.wav", timeout=5).status_code == 404
    response = requests.get(url, timeout=10)
    assert response.status_code == 200 and response.headers["Content-Type"] == "audio/wav"
    with wave.open(io.BytesIO(response.content)) as wav:
        assert wav.getframerate() == 16000 and wav.getnframes() == 56064 * 16
        wav.setpos(55*16000)
        assert max(memoryview(wav.readframes(16000)).cast("h")) > 5000
    cache = base/"data"/"uploads"/pid/(item["asset_id"]+".playback.wav")
    stamp = cache.stat().st_mtime_ns
    tail = requests.get(url, headers={"Range": "bytes=-256"}, timeout=5)
    assert tail.status_code == 206 and tail.content == response.content[-256:]
    assert requests.head(url, timeout=5).status_code == 200 and cache.stat().st_mtime_ns == stamp
    assert requests.get(original, timeout=5).content == raw
    assert len((base/"calls").read_text().splitlines()) == 5
    print("PASS ASR disabled: local AAC preview, original bytes, late tone, scope, cache, HEAD and Range")
    return pid, url


@contextmanager
def test_directory():
    tmp = tempfile.TemporaryDirectory(prefix="tracelab-asr-")
    try:
        yield tmp.name
    finally:
        # Windows may release the SQLite handle just after the mock server exits.
        # Retry cleanup only, never rerun or skip assertions.
        for attempt in range(11):
            try:
                tmp.cleanup()
                break
            except OSError as exc:
                if getattr(exc, "winerror", None) not in (32, 267) or attempt == 10:
                    raise
                time.sleep(.1)


def main(*, browser=True):
    api_port, site_port = port(), port()
    api, site = "http://127.0.0.1:"+api_port, "http://127.0.0.1:"+site_port
    with test_directory() as tmp:
        base = Path(tmp)
        for k in list(os.environ):
            if k.startswith(("TRACELAB_", "VITE_TRACELAB_")):
                del os.environ[k]
        os.environ.update(TRACELAB_DATA_DIR=str(base/"data"), TRACELAB_CORS_ORIGINS=site,
                          TRACELAB_SERVER_URL=api, ZHIXU_URL=site, VITE_TRACELAB_API_BASE=api,
                          TRACELAB_ASR_ENABLED="1", TRACELAB_ASR_MINUTES="2",
                          TRACELAB_AI_PROVIDER="deepseek", TRACELAB_AI_MODEL_NAME="deepseek-flash",
                          TRACELAB_AI_API_KEY=FAKE, NO_PROXY="127.0.0.1,localhost",
                          ASR_SHOTS=os.getenv("ASR_SHOTS", str(base/"shots")))
        cmd = [PYTHON, "-B", str(Path(__file__).resolve()), "--mock", api_port]
        health = api+"/api/v1/health"
        with serve(cmd, BACKEND, health):
            project, asset, ui = integration(base, api)
        os.environ["ASR_PROJECT"] = ui.split("/")[-1]
        os.environ["TRACELAB_ASR_ENABLED"] = "0"
        with serve(cmd, BACKEND, health):
            rows = requests.get(api+"/api/v1"+project+"/assets", timeout=5).json()["data"]["assets"]
            assert next(r for r in rows if r["asset_id"] == asset)["transcription"]["state"] == "ready"
            assert requests.post(api+"/api/v1"+project+"/assets/"+asset+"/transcribe",
                                 json={"consent":True}, timeout=5).status_code == 503
            print("PASS restart and disabled state preserve prior transcript")
            if browser:
                pid, url = aac_playback(api, base)
                os.environ["ASR_AAC_PROJECT"] = pid
        if not browser:
            return
        os.environ["TRACELAB_ASR_ENABLED"] = "1"
        dist = base/"dist"
        run(NODE, VITE, "build", "--outDir", dist, "--logLevel", "error", cwd=FRONTEND)
        preview = [NODE, VITE, "preview", "--host", "127.0.0.1", "--port", site_port, "--outDir", dist, "--strictPort"]
        with serve(cmd, BACKEND, health), serve(preview, FRONTEND, site):
            run(NODE, "ui_asr.cjs", cwd=TESTS)
            assert requests.delete(api+"/api/v1/projects/"+pid, timeout=5).status_code == 200
            assert requests.get(url, timeout=5).status_code == 404
            assert not (base/"data"/"uploads"/pid).exists()
        calls = (base/"calls").read_text().splitlines()
        assert len(calls) == 11 and list(map(int, calls[8:])) == [24900, 24900, 6264]
        print("PASS exact request count across all runs")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--mock"]:
        mock_server()
    elif sys.argv[1:] == ["--repeat"]:
        for attempt in range(1, 21):
            main(browser=False)
            print(f"ASR round {attempt}/20 PASS", flush=True)
    else:
        main()
