"""仅配合 run_m4.py 的一次性服务和 SQLite 目录使用。"""
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import requests

from verify_m4 import API, BASE, ROOT, create, upload

STATE = ROOT.parent / "m5-state.json"


def call(method, path, expected=200, **kwargs):
    res = requests.request(method, API + path, timeout=10, **kwargs)
    assert res.status_code == expected, (path, res.status_code, res.text[:300])
    body = res.json()
    return body["data"] if expected == 200 else body["code"]


def prepare(db):
    project = create("M5 checks")
    other = create("M5 isolation")
    root = "/projects/" + project
    asset = upload(project).json()["data"]["asset_id"]
    foreign = upload(other).json()["data"]["asset_id"]

    def log(ids, expected=200, **metrics):
        return call("POST", "/experiments/log", expected, json={
            "project_id": project, "run_name": "M5", "linked_asset_ids": ids, "metrics": metrics
        })

    for bad in [asset, "{}", "null", "not-json", json.dumps(asset), [12], [None], [""], ["  "], [asset, {}]]:
        assert log(bad, 400) == 40001
    for bad in [[foreign], [asset, "ast_missing"]]:
        assert log(bad, 404) == 40402
    assert call("GET", root + "/experiments")["total"] == 0
    first = log([asset, asset], score=0.125, tag="baseline", flag=True)
    second = log(json.dumps([asset]), score=0.25, tag="changed", flag=False)
    assert first["linked_asset_ids"] == second["linked_asset_ids"] == [asset]
    print("PASS M5 link validation, project ownership, deduplication and legacy JSON arrays")

    records = {}
    for level in (1, 2, 3):
        trace = call("POST", "/traces/capture", json={
            "project_id": project, "error_type": "Example", "code_snippet": "line1\n~~~\n## literal"
        })
        assert set(k for k in trace if k.startswith("hint_l")) == {"hint_l1"}
        tid = trace["trace_id"]
        with db:
            db.execute("""UPDATE error_traces SET unlocked_level=?, hint_l1='probe_L1',
                       hint_l2='probe_L2', hint_l3='probe_L3' WHERE id=?""", (level, tid))
        detail = "/traces/" + tid
        sources = [
            call("GET", detail), call("PATCH", detail + "/resolve"),
            next(t for t in call("GET", root + "/traces")["traces"] if t["trace_id"] == tid),
            next(e for e in call("GET", root + "/workbench")["events"] if e["id"] == tid)["data"]
        ]
        for data in sources:
            assert {k:v for k,v in data.items() if k.startswith("hint_l")} == {
                f"hint_l{i}":f"probe_L{i}" for i in range(1, level+1)
            }, (level, data)
        url = f"{root}/records/{tid}/evidence/{asset}"
        call("PUT", url, json={"seconds": level / 4})
        records[tid] = level / 4
    print("PASS M5 L1/L2/L3 filtering on capture, detail, list, resolve and workbench")

    with db:
        db.execute("UPDATE study_assets SET device_source=? WHERE id=?", ("phone\n### unexpected\n<img>",asset))
    md = call("GET", root + "/report")["markdown"]
    assert "probe_L" not in md and "\n### unexpected" not in md and "<img>" not in md
    assert "\n~~~~python\n" in md and "\n~~~\n## literal\n~~~~" in md
    assert "\n\n\n" not in md.split("## 过程记录")[0]
    assert '"score": "+0.125"' in md and '"flag": "-1"' not in md
    print("PASS Markdown escaping, code fences, blank descriptions and mixed metric types")

    # Simulate an old malformed association and verify that edits never overwrite its raw payload.
    rid = first["experiment_id"]
    with db:
        db.execute("UPDATE experiment_logs SET linked_asset_ids='{}' WHERE id=?", (rid,))
    for method in ("PUT", "DELETE"):
        assert call(method, f"{root}/records/{rid}/evidence/{asset}",409) == 40902
    assert db.execute("SELECT linked_asset_ids FROM experiment_logs WHERE id=?", (rid,)).fetchone() == ("{}",)
    tool = [sys.executable, str(Path(__file__).resolve().parents[1] / "repair_links.py"), project, rid]
    env = dict(os.environ, TRACELAB_DATABASE_URL="sqlite:///" + (ROOT / "tracelab.db").as_posix())
    subprocess.run(tool, env=env, check=True, timeout=20)
    assert db.execute("SELECT linked_asset_ids FROM experiment_logs WHERE id=?", (rid,)).fetchone() == ("{}",)
    subprocess.run([*tool, "--apply"], env=env, check=True, timeout=20)
    backups = [json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "link-backups").glob("*.json")]
    assert any(b["record"] == rid and b["original"] == "{}" for b in backups)
    call("PUT", f"{root}/records/{rid}/evidence/{asset}")
    assert call("GET", root + "/report")["markdown"] == md
    call("DELETE", "/projects/"+other)
    STATE.write_text(json.dumps([project, asset, records, md]), encoding="utf-8")
    print("PASS malformed legacy association protected, preview, backup, repair and re-link")


def after_restart(db):
    project, asset, records, md = json.loads(STATE.read_text(encoding="utf-8"))
    root = "/projects/" + project
    events = call("GET", root + "/workbench")["events"]
    for tid, seconds in records.items():
        event = next(e for e in events if e["id"] == tid)
        assert event["positions"] == {asset:{"seconds":seconds}}
    assert call("GET", root + "/report")["markdown"] == md
    call("DELETE", root)
    assert not db.execute("SELECT 1 FROM evidence_marks WHERE project_id=?", (project,)).fetchone()
    print("PASS independent marks for shared asset, restart persistence and project cleanup")


if __name__ == "__main__":
    if not ROOT.parent.name.startswith("tracelab-m4-") or not BASE.startswith("http://127.0.0.1:"):
        raise RuntimeError("请通过隔离测试入口运行")
    with closing(sqlite3.connect(ROOT / "tracelab.db")) as connection:
        if "--after-restart" in sys.argv:
            after_restart(connection)
        else:
            prepare(connection)
