import json
import math
from datetime import datetime
from typing import Any

from .errors import ApiError
from .models import ErrorTrace, ExperimentLog, Project, StudyAsset


def envelope(data: Any = None, message: str = "ok", code: int = 0) -> dict[str, Any]:
    return {"code": code, "message": message, "data": data}


def iso_time(value: datetime | None) -> str | None:
    return value.isoformat(timespec="seconds") if value else None


def json_text(value: Any) -> str:
    """兼容旧客户端传入的字符串，同时禁止写入响应无法表示的浮点数。"""
    parsed = value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except ValueError:
            return value
    try:
        encoded = json.dumps(parsed, ensure_ascii=False, allow_nan=False)
    except ValueError as exc:
        raise ApiError("实验数据和异常摘要中的数值必须是有限数字") from exc
    return value if isinstance(value, str) else encoded


def _finite_float(text: str) -> float | None:
    value = float(text)
    return value if math.isfinite(value) else None


def parse_json(raw: str | None, fallback: Any) -> Any:
    if raw is None or raw == "":
        return fallback
    try:
        # 历史记录中的 NaN、Infinity 或溢出指数只影响相应字段。
        return json.loads(raw, parse_float=_finite_float, parse_constant=_finite_float)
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
    from .services.recognition import describe
    from .services import transcription
    recognition = describe(asset)
    # 历史异常值不能进入 JSON 响应。沿用未提供时间戳时的默认值，不改动原记录。
    timestamp = asset.audio_timestamp_sec
    url = asset_url(asset.file_path)
    return {
        "asset_id": asset.id,
        "project_id": asset.project_id,
        "device_source": asset.device_source,
        "asset_type": asset.asset_type,
        "file_url": url,
        **({"playback_url": url + "?playback=wav"}
           if asset.asset_type == "audio_clip" and url.lower().endswith(".aac") else {}),
        "raw_content": asset.raw_content,
        "corrected_content": asset.corrected_content,
        "recognition": recognition,
        "transcription": transcription.describe(asset),
        "confidence": None if asset.transcription or (recognition and asset.recognition) else (
            asset.confidence if asset.confidence is not None and math.isfinite(asset.confidence) else 0.0),
        "uncertain_boxes": parse_json(asset.uncertain_boxes, []),
        "audio_timestamp_sec": timestamp if timestamp is not None and math.isfinite(timestamp) and timestamp >= 0 else 0.0,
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
        # 所有读取路径（含修复响应）共用同一解锁边界。
        for level in (1, 2, 3):
            if level <= trace.unlocked_level:
                key = f"hint_l{level}"
                item[key] = getattr(trace, key)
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
