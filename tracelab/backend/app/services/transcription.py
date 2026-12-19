"""手动确认录音转写。项目锁保护去重和用量，网络等待不占数据库事务。"""
import asyncio
import json
import logging
import tempfile
import uuid
from datetime import datetime, timedelta
from threading import BoundedSemaphore

from fastapi import BackgroundTasks
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_for_update
from ..errors import ApiError
from ..models import AudioTranscription as Job, Project, StudyAsset
from . import asr, recognition

log = logging.getLogger(__name__)
# 同一个后端进程的所有项目共用，等待期间不持有数据库锁，也不预扣时长。
_SEND_SLOTS = BoundedSemaphore(4)


def expired(job: Job) -> bool:
    return job.state == "running" and datetime.now() - job.updated_at > timedelta(minutes=10)


def describe(asset: StudyAsset) -> dict | None:
    if asset.asset_type != "audio_clip":
        return None
    cfg = asr.settings()
    job = asset.transcription
    state, note = ("ready" if asset.raw_content else "idle"), ""
    if job:
        state, note = ("failed", "转写中断，请核对费用后继续") if expired(job) else (job.state, job.note)
    if state in ("idle", "failed") and not cfg.enabled:
        state, note = "off", cfg.reason
    return dict(state=state, note=note, ticket=job.ticket if job else "",
                segments=json.loads(job.segments) if job else [], duration_ms=job.duration_ms if job else 0,
                cached=bool(job and state == "ready" and not job.charged_seconds))


def _end(job: Job) -> int:
    parts = json.loads(job.segments)
    return parts[-1]["end_ms"] if parts else 0


def _priority(job: Job):
    if job.state == "ready":
        return 2, 0
    if job.state == "running" and not expired(job):
        return 1, _end(job)
    return 0, _end(job)


def reserve(db: Session, asset: StudyAsset, digest: str, ticket: str, background: BackgroundTasks):
    from ..routers.ws import broadcast

    cfg = asr.settings()
    if not cfg.enabled:
        raise ApiError(cfg.reason, code=50303, status_code=503)
    old = asset.transcription
    if old and old.digest != digest:
        raise ApiError("录音文件已变化，请重新上传")
    if (not old and asset.raw_content) or (old and (old.state == "ready" or
                                                    (old.state == "running" and not expired(old)))):
        return
    if ticket != (old.ticket if old else ""):
        raise ApiError("转写状态已更新，请刷新后再试", code=40903, status_code=409)
    project = asset.project_id
    copies = db.scalars(select(Job).where(Job.project_id == project, Job.digest == digest)
                        .order_by(Job.updated_at.desc(), Job.asset_id)).all()
    src = max(copies, key=_priority, default=None)
    if src and src.state == "running" and not expired(src):
        # 任务归属和已保存进度分别选择。加入旧批次前，先保护同摘要的最远断点。
        best = max(copies, key=_end)
        if _end(best) > _end(src):
            for row in copies:
                if row.ticket == src.ticket and row.state == "running":
                    row.duration_ms, row.segments = best.duration_ms, best.segments
    background.add_task(broadcast, project, "RECOGNITION_CHANGED", {"asset_id": asset.id})
    job = old or Job(asset_id=asset.id, project_id=project, digest=digest)
    if not old:
        asset.transcription = job
        db.add(job)
        copies.append(job)
    # 即使历史副本状态不一致，重试也不能重置已完成的副本或重复发起正在进行的任务。
    if src and (not old or src.state == "ready" or (src.state == "running" and not expired(src))):
        job.ticket, job.updated_at, job.state = src.ticket, src.updated_at, src.state
        job.duration_ms, job.segments, job.note = src.duration_ms, src.segments, src.note
        if src.state == "ready":
            asset.raw_content = "\n".join(s["text"] for s in json.loads(src.segments) if s["text"])
        return
    batch = uuid.uuid4().hex
    for row in copies:
        if src:
            row.duration_ms, row.segments = src.duration_ms, src.segments
        row.ticket, row.state, row.note, row.updated_at = batch, "running", "", datetime.now()
    background.add_task(process, project, asset.id, batch)


class _ProgressAdvanced(Exception):
    """另一个副本在排队或发送期间带来了更远的断点。"""


def _checkpoint(project, asset_id, ticket, *, duration=0, seconds=0, segments=None, error="", cursor=None):
    """每次发送前扣除保守秒数，成功后单独保存片段。删除和旧批次均不能回写。"""
    with SessionLocal() as db:
        if not get_for_update(db, Project, project):
            return False
        jobs = db.scalars(select(Job).where(Job.project_id == project, Job.ticket == ticket,
                                           Job.state == "running")).all()
        owner = next((j for j in jobs if j.asset_id == asset_id), None)
        if not owner or expired(owner):
            return False
        if cursor is not None:
            saved = _end(owner)
            # 返回时若同一段已有结果，沿用已持久化的文字，不用迟到响应覆盖它。
            if saved > cursor or (segments is not None and saved == cursor):
                raise _ProgressAdvanced(json.loads(owner.segments), owner.duration_ms)
        if seconds:
            cfg = asr.settings()
            used = db.scalar(select(func.sum(Job.charged_seconds)).where(Job.project_id == project)) or 0
            if not cfg.enabled:
                raise asr.RecognitionError(cfg.reason)
            if used + seconds > cfg.minutes * 60:
                raise asr.RecognitionError("项目转写额度不足，已保留进度，请调整后端时长上限后继续")
            owner.charged_seconds += seconds
        encoded = json.dumps(segments, ensure_ascii=False) if segments is not None else None
        for job in jobs:
            job.updated_at = datetime.now()
            if duration:
                job.duration_ms = duration
            if error:
                job.state, job.note = "failed", error
            if segments is not None:
                job.segments = encoded
                if segments[-1]["end_ms"] == job.duration_ms:
                    text = "\n".join(s["text"] for s in segments if s["text"])
                    asset = db.get(StudyAsset, job.asset_id)
                    if asset and asset.project_id == project:
                        asset.raw_content = text
                        job.state = "ready"
                        job.note = "" if text else "未识别到清晰语音，请回听原音"
        db.commit()
        return True


def _resume_point(segments, previous, duration, suffix):
    # 只接受连续且来自同一时长的断点。旧版 AAC 允许去掉一个帧内的尾部填充。
    trimmed = suffix in (".m4a", ".mp4", ".3gp") and 0 < previous-duration <= 128
    if previous and duration != previous and not trimmed:
        raise asr.RecognitionError("录音时长发生变化，请重新上传")
    cursor = 0
    for part in segments:
        if part["start_ms"] != cursor or not cursor < part["end_ms"] <= previous:
            raise asr.RecognitionError("录音断点不完整，请重新上传")
        cursor = part["end_ms"]
    if cursor > duration:
        if not trimmed or segments[-1]["start_ms"] >= duration:
            raise asr.RecognitionError("录音时长发生变化，请重新上传")
        segments[-1]["end_ms"] = duration
        cursor = duration
    return cursor


def _run(project, asset_id, ticket):
    try:
        key = asr.current_key()
        with SessionLocal() as db:
            asset = db.get(StudyAsset, asset_id)
            if not asset or asset.project_id != project or not asset.transcription:
                return
            job = asset.transcription
            if job.ticket != ticket or job.state != "running":
                return
            path, segments, previous = recognition._path(asset), json.loads(job.segments), job.duration_ms
        with tempfile.TemporaryFile() as pcm:
            duration = asr.decode(path, pcm)
            while True:
                start = _resume_point(segments, previous, duration, path.suffix.lower())
                if start == duration:
                    # 旧任务已保存末段但未置为完成。只补齐本地状态，不再发起收费请求。
                    return _checkpoint(project, asset_id, ticket, duration=duration, segments=segments)
                try:
                    for begin, end, wav in asr.chunks(pcm, duration, start):
                        with _SEND_SLOTS:
                            if asr.current_key() != key:
                                raise asr.RecognitionError("密钥已更改，请重新确认")
                            if not _checkpoint(project, asset_id, ticket, duration=duration,
                                               seconds=(end-begin+999)//1000, cursor=begin):
                                return
                            text = asr.transcribe(wav, end-begin, key)
                        segments.append(dict(start_ms=begin, end_ms=end, text=text))
                        if not _checkpoint(project, asset_id, ticket, duration=duration,
                                           segments=segments, cursor=end):
                            return
                    return True
                except _ProgressAdvanced as progress:
                    segments, previous = progress.args
    except asr.RecognitionError as exc:
        note = str(exc)
    except Exception as exc:
        log.warning("录音转写失败 %s %s", asset_id, type(exc).__name__)
        note = "转写未完成，请检查录音和服务配置"
    return _checkpoint(project, asset_id, ticket, error=note)


async def process(project: str, asset_id: str, ticket: str):
    from ..routers.ws import broadcast
    if await asyncio.to_thread(_run, project, asset_id, ticket):
        await broadcast(project, "RECOGNITION_CHANGED", {"asset_id": asset_id})
