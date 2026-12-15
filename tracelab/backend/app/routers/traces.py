import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db, get_for_update
from ..errors import RESOURCE_NOT_FOUND, ApiError
from ..models import ErrorTrace
from ..schemas import TraceCapture
from ..serializers import envelope, json_text, to_trace
from ..services.projects import require_project
from .ws import broadcast

router = APIRouter(prefix="/api/v1", tags=["traces"])


@router.post("/traces/capture")
def capture_trace(payload: TraceCapture, background: BackgroundTasks, db: Session = Depends(get_db)):
    trace = ErrorTrace(
        id=f"tr_{uuid.uuid4().hex[:10]}",
        project_id=payload.project_id,
        error_type=payload.error_type,
        error_message=payload.error_message,
        code_snippet=payload.code_snippet,
        tensor_summary=json_text(payload.tensor_summary),
        # 匹配板书证据与 L1~L3 提示由 M6 生成，这里保持空值
        matched_concept="",
        evidence_ids="[]",
        unlocked_level=1,
    )
    require_project(db, payload.project_id, for_write=True)
    db.add(trace)
    db.commit()
    data = to_trace(trace)
    background.add_task(broadcast, trace.project_id, "ERROR_CAPTURED",
                        {"trace_id": trace.id, "evidence_ids": data["evidence_ids"]}, "pc")
    return envelope(data, "异常已记录")


@router.get("/projects/{project_id}/traces")
def list_project_traces(
    project_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    require_project(db, project_id)
    traces = db.scalars(
        select(ErrorTrace)
        .where(ErrorTrace.project_id == project_id)
        .order_by(ErrorTrace.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    total = (
        db.scalar(
            select(func.count()).select_from(ErrorTrace).where(ErrorTrace.project_id == project_id)
        )
        or 0
    )
    return envelope({"total": total, "traces": [to_trace(item) for item in traces]})


@router.get("/traces/{trace_id}")
def get_trace(trace_id: str, db: Session = Depends(get_db)):
    trace = db.get(ErrorTrace, trace_id)
    if trace is None:
        raise ApiError(f"报错记录 {trace_id} 不存在", code=RESOURCE_NOT_FOUND, status_code=404)
    return envelope(to_trace(trace))


@router.patch("/traces/{trace_id}/resolve")
def resolve_trace(trace_id: str, background: BackgroundTasks, db: Session = Depends(get_db),
                  project_id: str | None = Query(None)):
    trace = get_for_update(db, ErrorTrace, trace_id)
    if trace is None or (project_id is not None and trace.project_id != project_id):
        raise ApiError(f"报错记录 {trace_id} 不存在", code=RESOURCE_NOT_FOUND, status_code=404)
    trace.is_resolved = True
    db.commit()
    background.add_task(broadcast, trace.project_id, "TRACE_RESOLVED", {"trace_id": trace.id})
    return envelope(to_trace(trace), "已标记为独立修复")
