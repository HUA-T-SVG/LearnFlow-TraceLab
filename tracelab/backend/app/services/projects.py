from sqlalchemy.orm import Session

from ..errors import PROJECT_NOT_FOUND, ApiError
from ..models import Project


def require_project(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise ApiError(f"项目 {project_id} 不存在，请先创建项目", code=PROJECT_NOT_FOUND, status_code=404)
    return project
