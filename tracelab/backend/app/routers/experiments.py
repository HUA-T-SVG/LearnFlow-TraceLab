import json
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ExperimentLog
from ..schemas import ExperimentLogCreate
from ..serializers import envelope, to_experiment
from ..services.projects import require_project

router = APIRouter(prefix="/api/v1", tags=["experiments"])


def _json_text(value) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


@router.post("/experiments/log")
def log_experiment(payload: ExperimentLogCreate, db: Session = Depends(get_db)):
    require_project(db, payload.project_id)

    log = ExperimentLog(
        id=f"exp_{uuid.uuid4().hex[:10]}",
        project_id=payload.project_id,
        run_name=payload.run_name,
        hyperparams=_json_text(payload.hyperparams),
        metrics=_json_text(payload.metrics),
        hypothesis_note=payload.hypothesis_note,
        linked_asset_ids=_json_text(payload.linked_asset_ids),
    )
    db.add(log)
    db.commit()
    db.refresh(log)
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
