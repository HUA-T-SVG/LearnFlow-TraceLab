import shutil
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..errors import RESOURCE_NOT_FOUND, ApiError
from ..models import ErrorTrace, ExperimentLog, Project, StudyAsset
from ..schemas import ProjectCreate
from ..serializers import envelope, to_project
from ..services.projects import require_project

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def _counts(db: Session, project_id: str) -> dict[str, int]:
    def count(model) -> int:
        return db.scalar(select(func.count()).select_from(model).where(model.project_id == project_id)) or 0

    return {
        "assets": count(StudyAsset),
        "traces": count(ErrorTrace),
        "experiments": count(ExperimentLog),
    }


@router.post("")
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    project = Project(
        id=new_id("proj"),
        title=payload.title.strip(),
        course_name=payload.course_name.strip(),
        description=payload.description.strip(),
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return envelope(to_project(project, {"assets": 0, "traces": 0, "experiments": 0}), "项目已创建")


@router.get("")
def list_projects(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    projects = db.scalars(
        select(Project).order_by(Project.created_at.desc()).limit(limit).offset(offset)
    ).all()
    total = db.scalar(select(func.count()).select_from(Project)) or 0
    return envelope(
        {
            "total": total,
            "projects": [to_project(item, _counts(db, item.id)) for item in projects],
        }
    )


@router.get("/{project_id}")
def get_project(project_id: str, db: Session = Depends(get_db)):
    project = require_project(db, project_id)
    return envelope(to_project(project, _counts(db, project.id)))


@router.delete("/{project_id}")
def delete_project(project_id: str, db: Session = Depends(get_db)):
    # SQLite 默认不开外键级联，子表手动清，避免留下无主记录
    project = db.get(Project, project_id)
    if project is None:
        raise ApiError(f"项目 {project_id} 不存在", code=RESOURCE_NOT_FOUND, status_code=404)

    for model in (StudyAsset, ErrorTrace, ExperimentLog):
        db.execute(delete(model).where(model.project_id == project_id))
    db.delete(project)
    db.commit()
    shutil.rmtree(config.UPLOAD_DIR / project_id, ignore_errors=True)
    return envelope({"project_id": project_id}, "项目及关联记录已删除")
