from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat
from sqlalchemy.orm import Session

from ..database import get_db
from ..errors import ApiError, RESOURCE_NOT_FOUND
from ..models import EvidenceMark, ErrorTrace, ExperimentLog, StudyAsset
from ..serializers import envelope, json_text, parse_json
from ..services.projects import require_project
from ..services.report_gen import report, snapshot
from .ws import broadcast

router = APIRouter(prefix="/api/v1/projects/{project_id}", tags=["workbench"])


@router.get("/workbench")
def workbench(project_id: str, db: Session = Depends(get_db)):
    return envelope(snapshot(db, project_id))


@router.get("/report")
def export_report(project_id: str, db: Session = Depends(get_db)):
    return envelope(report(snapshot(db, project_id)))


class ImageMark(BaseModel):
    model_config = ConfigDict(extra="forbid")
    box: tuple[FiniteFloat, FiniteFloat, FiniteFloat, FiniteFloat]


class AudioMark(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seconds: FiniteFloat = Field(ge=0)


@router.put("/records/{record_id}/evidence/{asset_id}")
@router.delete("/records/{record_id}/evidence/{asset_id}")
def evidence(project_id: str, record_id: str, asset_id: str, request: Request,
             background: BackgroundTasks, db: Session = Depends(get_db), mark: ImageMark | AudioMark | None = None):
    require_project(db, project_id, for_write=True)
    asset = db.get(StudyAsset, asset_id)
    model, field = (ErrorTrace, "evidence_ids") if record_id.startswith("tr_") else (ExperimentLog, "linked_asset_ids")
    row = db.get(model, record_id, with_for_update=True)
    if not row or not asset or row.project_id != project_id or asset.project_id != project_id:
        raise ApiError("当前项目中没有这条记录或素材", code=RESOURCE_NOT_FOUND, status_code=404)
    ids = parse_json(getattr(row, field), [])
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise ApiError("原有关联格式异常，已保留原数据。请记录项目和记录 ID，按 M5 验收文档修复关联。",
                       code=40902, status_code=409)
    attach = request.method == "PUT"
    position = db.get(EvidenceMark, (project_id, record_id, asset_id))
    changed = (asset_id in ids) != attach
    if not attach and position:
        db.delete(position)
        changed = True
    elif attach and mark is not None:
        if isinstance(mark, AudioMark) != (asset.asset_type == "audio_clip"):
            raise ApiError("定位方式与素材类型不符")
        if isinstance(mark, ImageMark):
            left, top, right, bottom = mark.box
            if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
                raise ApiError("框选范围无效")
        value = mark.model_dump_json()
        if not position or position.position != value:
            if position:
                position.position = value
            else:
                db.add(EvidenceMark(project_id=project_id, record_id=record_id, asset_id=asset_id, position=value))
            changed = True
    if (asset_id in ids) != attach:
        ids = ids + [asset_id] if attach else [i for i in ids if i != asset_id]
        setattr(row, field, json_text(ids))
    if changed:
        db.commit()
        background.add_task(broadcast, project_id, "EVIDENCE_CHANGED", {"record_id": record_id})
    else:
        db.rollback()
    return envelope({"record_id": record_id, "asset_id": asset_id, "linked": attach})
