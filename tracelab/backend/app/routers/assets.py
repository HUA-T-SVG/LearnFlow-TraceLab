import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..errors import ApiError
from ..models import StudyAsset
from ..serializers import envelope, to_asset
from ..services.projects import require_project
from ..services.uploads import ASSET_KINDS, check_asset_meta, save_upload

router = APIRouter(prefix="/api/v1", tags=["assets"])


@router.post("/assets/upload")
def upload_asset(
    project_id: str = Form(..., min_length=1, max_length=48),
    device_source: str = Form(..., min_length=1, max_length=16),
    asset_type: str = Form(..., min_length=1, max_length=32),
    file: UploadFile = File(...),
    audio_timestamp_sec: float | None = Form(None),
    db: Session = Depends(get_db),
):
    require_project(db, project_id)
    check_asset_meta(asset_type, device_source)

    if audio_timestamp_sec is not None and audio_timestamp_sec < 0:
        raise ApiError("audio_timestamp_sec 不能是负数")

    asset_id = f"ast_{uuid.uuid4().hex[:10]}"
    file_path = save_upload(file, project_id, asset_id, ASSET_KINDS[asset_type])

    asset = StudyAsset(
        id=asset_id,
        project_id=project_id,
        device_source=device_source,
        asset_type=asset_type,
        file_path=file_path,
        audio_timestamp_sec=float(audio_timestamp_sec or 0.0),
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    # 视觉识别与转写属于 M6，本轮 raw_content / uncertain_boxes 先留空
    return envelope(to_asset(asset), "素材已上传")


@router.get("/projects/{project_id}/assets")
def list_project_assets(
    project_id: str,
    asset_type: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    require_project(db, project_id)
    query = select(StudyAsset).where(StudyAsset.project_id == project_id)
    counter = select(func.count()).select_from(StudyAsset).where(StudyAsset.project_id == project_id)
    if asset_type:
        query = query.where(StudyAsset.asset_type == asset_type)
        counter = counter.where(StudyAsset.asset_type == asset_type)

    assets = db.scalars(query.order_by(StudyAsset.created_at.desc()).limit(limit).offset(offset)).all()
    total = db.scalar(counter) or 0
    return envelope({"total": total, "assets": [to_asset(item) for item in assets]})
