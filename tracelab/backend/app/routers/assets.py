import math
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..errors import ApiError
from .. import config
from ..models import StudyAsset, UploadReceipt
from .ws import broadcast
from ..serializers import envelope, to_asset
from ..services.projects import require_project
from ..services.uploads import ASSET_KINDS, check_asset_meta, stage_upload

router = APIRouter(prefix="/api/v1", tags=["assets"])


async def check_operation_id(request: Request) -> None:
    # FastAPI 会把可选 Form 字段的空串转换为 None。读取已解析的表单，区分省略与显式传空。
    values = (await request.form()).getlist("operation_id")
    if len(values) > 1 or values == [""]:
        raise ApiError("operation_id 只能提供一次且不能为空")


@router.post("/assets/upload", dependencies=[Depends(check_operation_id)])
def upload_asset(
    background: BackgroundTasks,
    project_id: str = Form(..., min_length=1, max_length=48),
    device_source: str = Form(..., min_length=1, max_length=16),
    asset_type: str = Form(..., min_length=1, max_length=32),
    file: UploadFile = File(...),
    audio_timestamp_sec: float | None = Form(None),
    operation_id: str | None = Form(None, min_length=1, max_length=80, pattern="^[a-zA-Z0-9_-]+$"),
    db: Session = Depends(get_db),
):
    check_asset_meta(asset_type, device_source)

    if audio_timestamp_sec is not None and (not math.isfinite(audio_timestamp_sec) or audio_timestamp_sec < 0):
        raise ApiError("audio_timestamp_sec 必须是非负有限数字")

    # 先拒绝不存在的项目，临时文件不在公开目录下。落盘和计算摘要期间不持有写锁。
    require_project(db, project_id)
    db.rollback()
    asset_id = f"ast_{uuid.uuid4().hex[:10]}"
    staged, suffix, digest = stage_upload(file, ASSET_KINDS[asset_type])
    file_path = f"uploads/{project_id}/{asset_id}{suffix}"

    asset = StudyAsset(
        id=asset_id,
        project_id=project_id,
        device_source=device_source,
        asset_type=asset_type,
        file_path=file_path,
        audio_timestamp_sec=float(audio_timestamp_sec or 0.0),
    )
    saved = config.DATA_DIR / file_path
    published = False
    try:
        # 删除可能在临时写入期间完成，必须在写事务内再次检查。
        require_project(db, project_id, for_write=True)
        if operation_id:
            digest.update(f"|{device_source}|{asset_type}|{asset.audio_timestamp_sec}".encode())
            fingerprint = digest.hexdigest()
            # 同一项目的写入已串行化。重试只返回原素材，不产生第二次广播。
            receipt = db.get(UploadReceipt, (project_id, operation_id))
            if receipt is not None:
                if receipt.fingerprint != fingerprint:
                    raise ApiError("上传标识与已有素材冲突", code=40901, status_code=409)
                data = to_asset(db.get(StudyAsset, receipt.asset_id))
                db.rollback()
                return envelope(data, "素材已上传")
            db.add(UploadReceipt(project_id=project_id, operation_id=operation_id,
                                 asset_id=asset_id, fingerprint=fingerprint))
        db.add(asset)
        db.flush()
        saved.parent.mkdir(parents=True, exist_ok=True)
        staged.rename(saved)
        published = True
        db.commit()
    except Exception:
        if published:
            saved.unlink(missing_ok=True)
        db.rollback()
        raise
    finally:
        staged.unlink(missing_ok=True)
    # 视觉识别与转写属于 M6，本轮 raw_content / uncertain_boxes 先留空
    data = to_asset(asset)
    background.add_task(broadcast, project_id, "ASSET_ADDED",
                        {"asset_id": asset_id, "file_url": data["file_url"]}, device_source)
    return envelope(data, "素材已上传")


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
