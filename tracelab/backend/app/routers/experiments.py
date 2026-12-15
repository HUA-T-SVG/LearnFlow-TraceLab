import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..errors import RESOURCE_NOT_FOUND, ApiError
from ..models import ExperimentLog, StudyAsset
from ..schemas import ExperimentLogCreate
from ..serializers import envelope, json_text, to_experiment
from ..services.projects import require_project
from .ws import broadcast

router = APIRouter(prefix="/api/v1", tags=["experiments"])


@router.post("/experiments/log")
def log_experiment(payload: ExperimentLogCreate, background: BackgroundTasks, db: Session = Depends(get_db)):
    log = ExperimentLog(
        id=f"exp_{uuid.uuid4().hex[:10]}",
        project_id=payload.project_id,
        run_name=payload.run_name,
        hyperparams=json_text(payload.hyperparams),
        metrics=json_text(payload.metrics),
        hypothesis_note=payload.hypothesis_note,
        linked_asset_ids=json_text(payload.linked_asset_ids),
    )
    require_project(db, payload.project_id, for_write=True)
    # 在同一个事务内核对归属，跨项目和不存在的 ID 返回相同的错误。
    for start in range(0, len(payload.linked_asset_ids), 500):
        ids = payload.linked_asset_ids[start:start + 500]
        count = db.scalar(select(func.count()).select_from(StudyAsset).where(
            StudyAsset.project_id == payload.project_id, StudyAsset.id.in_(ids)))
        if count != len(ids):
            raise ApiError("当前项目中找不到指定的关联素材", code=RESOURCE_NOT_FOUND, status_code=404)
    db.add(log)
    db.commit()
    background.add_task(broadcast, log.project_id, "EXPERIMENT_LOGGED", {"experiment_id": log.id}, "pc")
    return envelope(to_experiment(log), "实验记录已保存")


@router.get("/projects/{project_id}/experiments")
def list_project_experiments(
    project_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    require_project(db, project_id)
    logs = db.scalars(
        select(ExperimentLog)
        .where(ExperimentLog.project_id == project_id)
        .order_by(ExperimentLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    total = (
        db.scalar(
            select(func.count()).select_from(ExperimentLog).where(ExperimentLog.project_id == project_id)
        )
        or 0
    )
    return envelope({"total": total, "experiments": [to_experiment(item) for item in logs]})
