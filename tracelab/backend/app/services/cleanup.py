"""只清理由删除事务明确登记的项目目录。"""
import asyncio
import logging
import re
import shutil
from threading import Lock

from sqlalchemy import select

from .. import config
from ..database import SessionLocal
from ..models import PendingUploadCleanup, Project

logger = logging.getLogger(__name__)
_cleanup_lock = Lock()


def cleanup_project(project_id: str) -> bool:
    with _cleanup_lock, SessionLocal() as db:
        task = db.get(PendingUploadCleanup, project_id)
        if task is None:
            return True
        folder = config.UPLOAD_DIR / project_id
        if (not re.fullmatch(r"proj_[a-zA-Z0-9_-]+", project_id)
                or folder.resolve().parent != config.UPLOAD_DIR.resolve()
                or folder.is_symlink() or db.get(Project, project_id) is not None):
            logger.error("跳过无法确认归属的清理任务 %s", project_id)
            return False
        if folder.exists():
            shutil.rmtree(folder)
        db.delete(task)
        db.commit()
        return True


def try_cleanup(project_id: str) -> bool:
    try:
        return cleanup_project(project_id)
    except PermissionError as exc:
        logger.warning("项目 %s 的文件被占用或无权限，将自动重试（系统错误 %s）",
                       project_id, getattr(exc, "winerror", None) or exc.errno)
        return False
    except Exception:
        logger.warning("项目 %s 文件暂未清理，将自动重试", project_id, exc_info=True)
        return False


def retry_pending() -> None:
    with SessionLocal() as db:
        ids = db.scalars(select(PendingUploadCleanup.project_id)).all()
    for project_id in ids:
        try_cleanup(project_id)


async def cleanup_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(retry_pending)
        except Exception:
            logger.exception("无法读取待清理任务")
        await asyncio.sleep(15)
