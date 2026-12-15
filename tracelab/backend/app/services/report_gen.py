"""M5 工作台与导出共用一次项目快照。章节和时间线不推断素材与异常之间的因果。"""
import json
import math
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import EvidenceMark, ErrorTrace, ExperimentLog, StudyAsset
from ..serializers import to_asset, to_experiment, to_project, to_trace
from .projects import require_project


def snapshot(db: Session, project_id: str) -> dict:
    # SQLite 的延迟事务不保证多次 SELECT 在同一快照中。
    if db.get_bind().dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN")
    project = require_project(db, project_id)
    events = []
    for kind, model, serialize in [
        ("asset", StudyAsset, to_asset), ("trace", ErrorTrace, to_trace), ("run", ExperimentLog, to_experiment)
    ]:
        for row in db.scalars(select(model).where(model.project_id == project_id)):
            data = serialize(row)
            events.append({"kind": kind, "id": row.id, "at": row.created_at.isoformat(), "data": data})
    events.sort(key=lambda e: (e["at"], e["id"]), reverse=True)
    assets = {e["id"] for e in events if e["kind"] == "asset"}
    marks = {(m.record_id, m.asset_id): json.loads(m.position) for m in
             db.scalars(select(EvidenceMark).where(EvidenceMark.project_id == project_id))}
    for event in events:
        if event["kind"] == "asset":
            continue
        field = "evidence_ids" if event["kind"] == "trace" else "linked_asset_ids"
        ids = event["data"][field]
        event["data"][field] = [i for i in ids if isinstance(i, str) and i in assets] if isinstance(ids, list) else []
        event["positions"] = {i: marks[event["id"], i] for i in event["data"][field] if (event["id"], i) in marks}
    return {"project": to_project(project), "events": events, "stats": {
        "total_runs": sum(e["kind"] == "run" for e in events),
        "total_errors": sum(e["kind"] == "trace" for e in events),
        "resolved_errors": sum(e["kind"] == "trace" and e["data"]["is_resolved"] for e in events),
        "total_assets": len(assets),
    }}


def inline(value) -> str:
    return re.sub(r"([\\\x60*_{}\[\]()#+!|<>~])", r"\\\1", " ".join(str(value).splitlines()))


def block(value, language="") -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)
    fence = "~" * (1 + max([2] + [len(s) for s in re.findall(r"~+", text)]))
    return f"\n{fence}{language}\n{text}\n{fence}\n"


def report(view: dict) -> dict:
    project, stats = view["project"], view["stats"]
    lines = ["# 实验报告证据链", "", f"## {inline(project['title'])}", "",
             f"课程 · {inline(project['course_name'])}　项目 ID · {project['id']}", "",
             *([inline(project["description"]), ""] if project["description"].strip() else []),
             f"实验 {stats['total_runs']} 次 · 已修复 {stats['resolved_errors']} / {stats['total_errors']} 条报错"
             f" · 素材 {stats['total_assets']} 份", "", "## 过程记录（按发生时间）"]
    if not view["events"]:
        lines.extend(["", "暂无记录。"])
    previous = None
    for event in reversed(view["events"]):
        d, kind = event["data"], event["kind"]
        title = {"asset": "课堂素材", "trace": "异常", "run": "实验"}[kind]
        lines.extend(["", f"### {d['created_at'].replace('T', ' ')} · {title} · {event['id']}", ""])
        if kind == "asset":
            lines.append(f"{inline(d['asset_type'])} · {inline(d['device_source'])} · 文件 {inline(d['file_url'])}")
            if d["asset_type"] == "audio_clip":
                lines.extend(["", f"录音时间戳 {d['audio_timestamp_sec']} 秒"])
            if d["corrected_content"] or d["raw_content"]:
                lines.append(block(d["corrected_content"] or d["raw_content"]))
            continue
        if kind == "trace":
            state = "已独立修复" if d["is_resolved"] else "待排查"
            lines.extend([f"{inline(d['error_type'])} · {state}", block(d["error_message"])])
            if d["code_snippet"]:
                lines.append(block(d["code_snippet"], "python"))
            if d["tensor_summary"]:
                lines.extend(["变量摘要", block(d["tensor_summary"])])
            if d["matched_concept"]:
                lines.append(f"知识点 · {inline(d['matched_concept'])}")
            ids = d["evidence_ids"]
        else:
            lines.extend([inline(d["run_name"]), "", "实验假设 · " + inline(d["hypothesis_note"] or "未填写"),
                          "", "超参数", block(d["hyperparams"]), "指标", block(d["metrics"])])
            if previous and isinstance(previous["metrics"], dict) and isinstance(d["metrics"], dict):
                deltas = {}
                for key, current in d["metrics"].items():
                    prior = previous["metrics"].get(key)
                    if type(current) in (int, float) and type(prior) in (int, float):
                        try:
                            change = current - prior
                            if math.isfinite(change):
                                deltas[key] = format(change, "+.8g")
                        except OverflowError:
                            continue
                if deltas:
                    lines.extend([f"相对上一次实验 {previous['experiment_id']} 的指标变化", block(deltas)])
            previous = d
            ids = d["linked_asset_ids"]
        lines.extend(["", "关联素材 · " + ("、".join(ids) if ids else "未关联")])
        for asset_id, mark in event["positions"].items():
            if "seconds" in mark:
                location = f"播放位置 {mark['seconds']:g} 秒"
            else:
                location = "原图区域（左、上、右、下） " + " / ".join(f"{n:.1%}" for n in mark["box"])
            lines.extend(["", f"{asset_id} · {location}"])
    return {"markdown": "\n".join(lines).strip() + "\n", "stats": stats}
