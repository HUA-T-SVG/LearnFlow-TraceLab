"""Use via tracelab/tests/run_m4.py on its disposable backend."""
import json
import os
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from pathlib import Path

import requests
from websockets.exceptions import InvalidStatus, ConnectionClosed
from websockets.sync.client import connect

BASE = os.environ["TRACELAB_SERVER_URL"]
API = BASE + "/api/v1"
ROOT = Path(os.environ["TRACELAB_DATA_DIR"])
STATE = ROOT.parent / "m4-test.json"
WAV = (Path(__file__).resolve().parents[2] / "tests/fixtures/sample_lecture.wav").read_bytes()


def create(title):
    return requests.post(API + "/projects", json={"title": title, "course_name": "M4"}, timeout=10).json()["data"]["id"]


def upload(project, body=WAV, operation="m4-same-upload", timestamp="0"):
    return requests.post(API + "/assets/upload", timeout=15,
                         data={"project_id": project, "asset_type": "audio_clip", "device_source": "phone",
                               "operation_id": operation, "audio_timestamp_sec": timestamp},
                         files={"file": ("sample.wav", body, "audio/wav")})


def room(project, device, origin=None):
    return connect(BASE.replace("http", "ws", 1) + f"/ws/{project}?device={device}",
                   origin=origin, open_timeout=5, close_timeout=3)


def receive(ws, name):
    end = time.monotonic() + 5
    while True:
        msg = json.loads(ws.recv(timeout=max(0, end - time.monotonic())))
        assert set(msg) == {"event", "timestamp", "sender", "payload"}
        if msg["event"] == name:
            return msg
        assert msg["event"] == "ROOM_STATE", msg


def barrier(ws):
    ws.send('{"event":"PING"}')
    assert receive(ws, "PONG")["sender"] == "server"


def fixes():
    # Direct database checks are reserved for the disposable SQLite runner.
    assert ROOT.parent.name.startswith("tracelab-m4-") and BASE.startswith("http://127.0.0.1:")
    for field in ["title", "course_name"]:
        response = requests.post(API + "/projects", timeout=5,
                                 json={"title": "M4", "course_name": "test", field: " \t\u3000 "})
        assert (response.status_code, response.json()["code"]) == (400, 40001)
    print("PASS whitespace-only titles and courses rejected")
    project = create("M4 upload validation")
    folder = ROOT / "uploads" / project
    with closing(sqlite3.connect(ROOT / "tracelab.db")) as db:
        for op in ["", " ", "a"*81, ["valid", "other"]]:
            result = upload(project, operation=op)
            assert (result.status_code, result.json()["code"]) == (400, 40001), result.text
        for stamp in ["-1", "NaN", "Infinity", "-Infinity", "1e999"]:
            result = upload(project, timestamp=stamp)
            assert (result.status_code, result.json()["code"]) == (400, 40001), result.text
        assert not folder.exists()
        for table in ["upload_receipts", "study_assets"]:
            assert not db.execute(f"SELECT 1 FROM {table} WHERE project_id=?", (project,)).fetchone()
        print("PASS empty, duplicate and invalid operation IDs, negative and nonfinite timestamps: no writes")

        first, second = [upload(project, operation=None, timestamp="1.5").json()["data"] for _ in range(2)]
        assert first["asset_id"] != second["asset_id"] and first["audio_timestamp_sec"] == 1.5
        with db:
            db.execute("UPDATE study_assets SET audio_timestamp_sec=?,confidence=? WHERE id=?",
                       (float("inf"), float("inf"), first["asset_id"]))
        rows = requests.get(f"{API}/projects/{project}/assets", timeout=5).json()["data"]["assets"]
        assert sorted(row["audio_timestamp_sec"] for row in rows) == [0, 1.5]
        assert next(r for r in rows if r["asset_id"] == first["asset_id"])["confidence"] == 0
        print("PASS omitted operation ID and legacy nonfinite timestamp and confidence")
        for route, fields in [
            ("experiments/log", {"run_name": "Bad metric", "metrics": {"loss": [float("nan")]}}),
            ("experiments/log", {"run_name": "Bad param", "hyperparams": '{"lr":1e999}'}),
            ("traces/capture", {"error_type": "Bad summary", "tensor_summary": {"x": float("inf")}}),
        ]:
            result = requests.post(f"{API}/{route}", timeout=10, headers={"Content-Type": "application/json"},
                                   data=json.dumps({"project_id": project, **fields}))
            assert (result.status_code, result.json()["code"]) == (400, 40001), result.text
        for table in ["experiment_logs", "error_traces"]:
            assert not db.execute(f"SELECT 1 FROM {table} WHERE project_id=?", (project,)).fetchone()
        print("PASS nonfinite nested metrics, hyperparameters and trace summaries rejected before commit")
        with room(project, "pc") as ws, ThreadPoolExecutor(6) as pool:
            barrier(ws)
            results = list(pool.map(upload, [project] * 6))
            assert all(r.status_code == 200 for r in results)
            assert len({r.json()["data"]["asset_id"] for r in results}) == 1
            assert upload(project, WAV + b"!").status_code == 409
            assert len(list(folder.iterdir())) == 3
            receive(ws, "ASSET_ADDED")
            barrier(ws)
        print("PASS six concurrent retries, one new asset and broadcast, conflict rejected")
        with db:
            db.execute("BEGIN IMMEDIATE")
            busy = upload(project, operation="slow-write")
            assert busy.status_code == 503 and busy.json()["code"] == 50301, busy.text
            assert busy.headers.get("Retry-After") == "2"
        assert not list(ROOT.glob("upload-*.tmp"))
        assert upload(project, operation="slow-write").status_code == 200
        print("PASS SQLite busy response, staging cleanup and recovery")

        with db:
            db.execute("""INSERT INTO review_challenges
                       (id, project_id, source_trace_id, flawed_content, planted_flaw_truth,
                        student_annotation_path, student_voice_explain, passed, feedback, created_at)
                       VALUES (?, ?, '', '', '', '', '', 0, '', CURRENT_TIMESTAMP)""", ("review-"+project, project))
        url = BASE + first["file_url"]
        assert requests.head(url, timeout=5).status_code == 200
        part = requests.get(url, headers={"Range": "bytes=0-9"}, timeout=5)
        assert part.status_code == 206 and part.content == WAV[:10]
        with (ROOT / first["file_url"].removeprefix("/static/")).open("rb"):
            deletion = requests.delete(f"{API}/projects/{project}", timeout=10)
            deletion.raise_for_status()
            if os.name == "nt":
                assert deletion.json()["data"]["cleanup_pending"] is True
            assert requests.get(url, timeout=5).status_code == 404
            assert not db.execute("SELECT 1 FROM review_challenges WHERE project_id=?", (project,)).fetchone()
        deadline = time.monotonic() + 22
        while time.monotonic() < deadline and db.execute(
                "SELECT 1 FROM pending_upload_cleanup WHERE project_id=?", (project,)).fetchone():
            time.sleep(.2)
        assert not folder.exists()
        assert not db.execute("SELECT 1 FROM pending_upload_cleanup WHERE project_id=?", (project,)).fetchone()
        print("PASS file ranges, deletion with open handle, stale URL denied, cleanup retry and review removal")

        for index in range(6):
            project = create("M4 delete race")
            trace = requests.post(API + "/traces/capture", timeout=10,
                                  json={"project_id": project, "error_type": "Test"}).json()["data"]["trace_id"]
            with ThreadPoolExecutor(5) as pool:
                # Hold the SQLite writer to force overlap between deletion and all four writes.
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    if index % 2 == 0:
                        deletion = pool.submit(requests.delete, f"{API}/projects/{project}", timeout=10)
                        time.sleep(.1)
                    writes = [
                        pool.submit(upload, project),
                        pool.submit(requests.post, API + "/traces/capture", timeout=10,
                                    json={"project_id": project, "error_type": "Race"}),
                        pool.submit(requests.post, API + "/experiments/log", timeout=10,
                                    json={"project_id": project, "run_name": "Race"}),
                        pool.submit(requests.patch, f"{API}/traces/{trace}/resolve", timeout=10),
                    ]
                    if index % 2:
                        time.sleep(.1)
                        deletion = pool.submit(requests.delete, f"{API}/projects/{project}", timeout=10)
                    time.sleep(.2)
                deletion.result().raise_for_status()
                for job in writes:
                    assert job.result().status_code in (200, 404), job.result().text
            assert upload(project).status_code == 404
            assert not (ROOT / "uploads" / project).exists()
            for table in ["upload_receipts", "study_assets", "error_traces", "experiment_logs"]:
                assert not db.execute(f"SELECT 1 FROM {table} WHERE project_id=?", (project,)).fetchone(), table
        print("PASS six deletion races with upload, trace, resolve and experiment writes: no orphan rows or files")


def test():
    a, b = create("WS-A"), create("WS-B")
    for project, dev, origin in [(a, "invalid", None), ("proj_missing", "tablet", None),
                                 (a, "pc", "https://unlisted.invalid")]:
        try:
            with room(project, dev, origin):
                raise AssertionError("Unexpected subscription")
        except InvalidStatus as exc:
            assert exc.response.status_code == 403
    print("PASS invalid room / device / origin rejected")

    with ExitStack() as stack:
        phone, tablet, pc, other = [stack.enter_context(room(project, device)) for project, device in
                                     ((a, "phone"), (a, "tablet"), (a, "pc"), (b, "pc"))]
        for client in [phone, tablet, pc, other]:
            barrier(client)
        phone.send("bad json")
        receive(phone, "ERROR")
        phone.send('{"event":"ASSET_ADDED","payload":{}}')
        receive(phone, "ERROR")
        barrier(phone)
        print("PASS heartbeat, malformed and unsupported messages")
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(upload, [a] * 4))
        ids = {r.json()["data"]["asset_id"] for r in results}
        assert len(ids) == 1
        asset = ids.pop()
        assert upload(a, WAV + b"!").status_code == 409
        assert len(list((ROOT / "uploads" / a).iterdir())) == 1
        for client in [phone, tablet, pc]:
            event = receive(client, "ASSET_ADDED")
            assert event["payload"]["asset_id"] == asset
            assert event["sender"] == "phone"
            barrier(client)
        barrier(other)
        print("PASS concurrent retry, one file and one event, conflict, isolation")
        trace = requests.post(API + "/traces/capture", json={
            "project_id": a, "error_type": "ValueError", "error_message": "M4 test",
            "code_snippet": "x @ w", "tensor_summary": {}
        }, timeout=10).json()["data"]["trace_id"]
        for client in [phone, tablet, pc]:
            assert receive(client, "ERROR_CAPTURED")["payload"] == {"trace_id": trace, "evidence_ids": []}
        msg = {"event": "HANDOFF_FOCUS", "sender": "phone",
               "payload": {"target_device": "pc", "focus_type": "trace", "target_id": trace}}
        tablet.send(json.dumps(msg))
        focus = receive(pc, "HANDOFF_FOCUS")
        assert focus["sender"] == "tablet" and focus["payload"] == msg["payload"]
        assert receive(tablet, "HANDOFF_RESULT")["payload"]["sent"] == 1
        msg["payload"]["target_device"] = "phone"
        other.send(json.dumps(msg))
        receive(other, "ERROR")
        msg["payload"]["target_id"] = "tr_missing"
        tablet.send(json.dumps(msg))
        receive(tablet, "ERROR")
        barrier(phone)
        barrier(other)
        print("PASS trace capture, targeted handoff, missing and foreign targets")
        requests.delete(API + "/projects/" + b, timeout=10).raise_for_status()
        try:
            other.recv(timeout=3)
        except ConnectionClosed:
            assert other.close_code == 4404
        else:
            raise AssertionError("Expected deleted project to disconnect")
        STATE.write_text(json.dumps([a, asset]))


if __name__ == "__main__":
    if "--fixes-only" in sys.argv:
        fixes()
    elif "--after-restart" in sys.argv:
        project_id, asset_id = json.loads(STATE.read_text())
        assert upload(project_id).json()["data"]["asset_id"] == asset_id
        listing = requests.get(API + "/projects/" + project_id + "/assets", timeout=10).json()["data"]
        assert listing["total"] == 1
        assert requests.get(BASE + listing["assets"][0]["file_url"], timeout=10).content == WAV
        print("PASS same upload receipt and bytes after backend restart")
    else:
        test()
