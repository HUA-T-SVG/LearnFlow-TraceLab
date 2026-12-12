import json
from datetime import datetime
from typing import Any

from .models import ErrorTrace, ExperimentLog, Project, StudyAsset


def envelope(data: Any = None, message: str = "ok", code: int = 0) -> dict[str, Any]:
    return {"code": code, "message": message, "data": data}


def iso_time(value: datetime | None) -> str | None:
    return value.isoformat(timespec="seconds") if value else None


def parse_json(raw: str | None, fallback: Any) -> Any:
    if raw is None or raw == "":
        return fallback
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return raw


def asset_url(file_path: str) -> str:
    # 数据库中记录的是 uploads/<项目>/<素材>，对应 /static/uploads 下的文件。
    return "/static/" + file_path.replace("\\", "/").lstrip("/")


def to_project(project: Project, counts: dict[str, int] | None = None) -> dict[str, Any]:
    item = {
        "id": project.id,
        "title": project.title,
        "course_name": project.course_name,
        "description": project.description,
        "created_at": iso_time(project.created_at),
    }
    if counts is not None:
        item["counts"] = counts
    return item


def to_asset(asset: StudyAsset) -> dict[str, Any]:
    return {
        "asset_id": asset.id,
        "project_id": asset.project_id,
        "device_source": asset.device_source,
        "asset_type": asset.asset_type,
        "file_url": asset_url(asset.file_path),
        "raw_content": asset.raw_content,
        "corrected_content": asset.corrected_content,
        "confidence": asset.confidence,
        "uncertain_boxes": parse_json(asset.uncertain_boxes, []),
        "audio_timestamp_sec": asset.audio_timestamp_sec,
        "created_at": iso_time(asset.created_at),
    }


def to_trace(trace: ErrorTrace, with_hints: bool = True) -> dict[str, Any]:
    item = {
        "trace_id": trace.id,
        "project_id": trace.project_id,
        "error_type": trace.error_type,
        "error_message": trace.error_message,
        "code_snippet": trace.code_snippet,
        "tensor_summary": parse_json(trace.tensor_summary, {}),
        "matched_concept": trace.matched_concept,
        "evidence_ids": parse_json(trace.evidence_ids, []),
        "unlocked_level": trace.unlocked_level,
        "is_resolved": trace.is_resolved,
        "created_at": iso_time(trace.created_at),
    }
    if with_hints:
        item["hint_l1"] = trace.hint_l1
        item["hint_l2"] = trace.hint_l2
        item["hint_l3"] = trace.hint_l3
    return item


def to_experiment(log: ExperimentLog) -> dict[str, Any]:
    return {
        "experiment_id": log.id,
        "project_id": log.project_id,
        "run_name": log.run_name,
        "hyperparams": parse_json(log.hyperparams, {}),
        "metrics": parse_json(log.metrics, {}),
        "hypothesis_note": log.hypothesis_note,
        "linked_asset_ids": parse_json(log.linked_asset_ids, []),
        "created_at": iso_time(log.created_at),
    }
