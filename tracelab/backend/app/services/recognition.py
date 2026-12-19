"""短事务登记任务，提交后识别。使用批次号隔离过期结果，绝不自动重试收费请求。"""
import asyncio
import hashlib
import json
import logging
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import BackgroundTasks
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import config
from ..database import SessionLocal, get_for_update
from ..errors import ApiError
from ..models import ImageRecognition as Job, Project, StudyAsset
from . import vision

log = logging.getLogger(__name__)
IMAGES = {"blackboard_photo"}
INTERRUPTED = "未收到识别结果，服务商可能已计费，请核对后再重试"


def _path(asset: StudyAsset) -> Path:
    path = (config.DATA_DIR / asset.file_path).resolve()
    if not path.is_relative_to(config.UPLOAD_DIR.resolve()) or path.stem != asset.id:
        raise ApiError("素材路径不可用")
    return path


def fingerprint(asset: StudyAsset) -> str:
    try:
        with _path(asset).open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError:
        raise ApiError("原始素材不可用，请重新上传") from None


def _expired(job: Job) -> bool:
    return job.state == "running" and datetime.now() - job.started_at > timedelta(minutes=10)


def describe(asset: StudyAsset) -> dict | None:
    if asset.asset_type not in IMAGES:
        return None
    cfg = vision.settings()
    job = asset.recognition
    state, note = "idle", ""
    if job:
        state, note = ("failed", INTERRUPTED) if _expired(job) else (job.state, job.note)
    elif asset.raw_content:
        state = "ready"
    if state in ("idle", "failed") and cfg.reason:
        state, note = "off", cfg.reason
    if asset.file_path.lower().endswith((".heic", ".heif")) and state != "ready":
        state, note = "off", "请转换为 JPG、PNG 或 WebP 后识别"
    return {
        "state": state, "note": note, "mode": job.mode if job and state in ("running","ready") else cfg.mode,
        "ticket": job.ticket if job else "", "regions": json.loads(job.regions) if job else [],
        "review_text": job.review_text if job else "",
        "pages": job.pages if job else 0, "tokens": job.tokens if job else None,
        "cached": bool(job and job.state == "ready" and not job.pages),
    }


def reserve(db: Session, asset: StudyAsset, digest: str, background: BackgroundTasks,
            *, ticket: str = "", automatic: bool = False) -> None:
    """调用方已锁定项目。按项目和图片字节复用同一批次，重复点击不重发。"""
    cfg = vision.settings()
    if automatic and (not cfg.auto or asset.asset_type not in IMAGES or
                      asset.file_path.lower().endswith((".heic", ".heif"))):
        return
    if cfg.reason:
        raise ApiError(cfg.reason, code=50302, status_code=503)
    if asset.asset_type not in IMAGES or asset.file_path.lower().endswith((".heic", ".heif")):
        raise ApiError("仅可识别 JPG、PNG 或 WebP 图片")
    old = asset.recognition
    if asset.raw_content or (old and (old.state == "ready" or (old.state == "running" and not _expired(old)))):
        return
    if (old.ticket if old else "") != ticket:
        raise ApiError("识别状态已更新，请刷新后再试", code=40903, status_code=409)
    project = asset.project_id
    similar = db.scalars(select(Job).where(Job.project_id == project, Job.digest == digest,
                                           Job.asset_id != asset.id).order_by(Job.started_at.desc())).all()
    job = old or Job(asset_id=asset.id, project_id=project, attempts=0)
    job.digest = digest
    job.mode = cfg.mode
    job.started_at = datetime.now()
    job.ticket = uuid.uuid4().hex
    job.state, job.note = "running", ""
    asset.recognition = job
    db.add(job)
    for source in similar:
        if source.state == "failed" or _expired(source):
            continue
        job.mode, job.ticket, job.started_at = source.mode, source.ticket, source.started_at
        if source.state == "ready":
            original = db.get(StudyAsset, source.asset_id)
            if not original or original.project_id != project:
                continue
            asset.raw_content, asset.uncertain_boxes = original.raw_content, original.uncertain_boxes
            job.state, job.note, job.regions = "ready", source.note, source.regions
            job.review_text = source.review_text
        return
    if similar and not old:
        # 即使更换上传标识，相同图片的超时/失败也需要明确确认重试。
        job.state, job.note = "failed", "相同图片已有未完成的识别，请核对费用后再重试"
        return
    used = db.scalar(select(func.sum(Job.attempts)).where(Job.project_id == project)) or 0
    if used >= cfg.limit:
        job.state, job.note = "failed", "本项目识别次数已达上限，请检查后端配置"
        return
    job.attempts += 1
    background.add_task(process, project, asset.id, job.ticket)


def _run(project: str, asset_id: str, ticket: str):
    with SessionLocal() as db:
        asset = db.get(StudyAsset, asset_id)
        if not asset or asset.project_id != project or not asset.recognition:
            return
        job = asset.recognition
        if job.ticket != ticket or job.state != "running":
            return
        path, mode = _path(asset), job.mode
    def active():
        with SessionLocal() as db:
            current = db.get(Job, asset_id)
            return bool(current and current.project_id == project and current.ticket == ticket
                        and current.state == "running" and not _expired(current))

    # 不持有数据库连接、事务或项目锁等待远端。
    result = None
    try:
        result = vision.recognize(path, mode, active)
        note = result.note
    except vision.RecognitionError as exc:
        note = str(exc)
    except Exception as exc:
        log.warning("识别任务失败 %s %s", asset_id, type(exc).__name__)
        note = "识别未完成，请检查服务配置和图片后再试"
    with SessionLocal() as db:
        if not get_for_update(db, Project, project):
            return
        rows = db.scalars(select(StudyAsset).join(Job).where(
            StudyAsset.project_id == project, Job.project_id == project, Job.ticket == ticket,
            Job.state == "running"
        )).all()
        for row in rows:
            rec = row.recognition
            rec.state, rec.note = "failed" if result is None else "ready", note
            if result:
                row.raw_content = result.text
                row.uncertain_boxes = json.dumps(result.uncertain, ensure_ascii=False)
                rec.regions = json.dumps(result.regions, ensure_ascii=False)
                rec.review_text = result.review_text
                if row.id == asset_id:
                    rec.pages, rec.tokens = 1, result.tokens
        db.commit()
        return bool(rows)


async def process(project: str, asset_id: str, ticket: str):
    from ..routers.ws import broadcast
    if await asyncio.to_thread(_run, project, asset_id, ticket):
        await broadcast(project, "RECOGNITION_CHANGED", {"asset_id": asset_id})
