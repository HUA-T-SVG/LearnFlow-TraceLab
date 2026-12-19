from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# 表结构照 API_SPEC 第二节。JSON 类字段用 Text 存字符串，
# 既兼容 SQLite，也避免旧版本数据里混入非法 JSON 时整行读不出来。


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    course_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)


class StudyAsset(Base):
    __tablename__ = "study_assets"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(48), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    device_source: Mapped[str] = mapped_column(String(16), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(32), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    raw_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    corrected_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    uncertain_boxes: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    recognition: Mapped["ImageRecognition | None"] = relationship(lazy="selectin", uselist=False)
    transcription: Mapped["AudioTranscription | None"] = relationship(lazy="selectin", uselist=False)
    audio_timestamp_sec: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)


class ImageRecognition(Base):
    """按素材保留识别回执。旧库启动时只新增表，原素材与人工标记保持不变。"""
    __tablename__ = "image_recognitions"

    asset_id: Mapped[str] = mapped_column(String(48), ForeignKey("study_assets.id", ondelete="CASCADE"), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(48), index=True)
    digest: Mapped[str] = mapped_column(String(64), index=True)
    ticket: Mapped[str] = mapped_column(String(32), index=True)
    state: Mapped[str] = mapped_column(String(16))
    mode: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str] = mapped_column(Text, default="")
    regions: Mapped[str] = mapped_column(Text, default="[]")
    review_text: Mapped[str] = mapped_column(Text, default="")
    pages: Mapped[int] = mapped_column(Integer, default=0)
    tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AudioTranscription(Base):
    """一条录音的转写进度。同项目相同内容共享批次，按实际发送方累计额度。"""
    __tablename__ = "audio_transcriptions"

    asset_id: Mapped[str] = mapped_column(String(48), ForeignKey("study_assets.id", ondelete="CASCADE"), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(48), index=True)
    digest: Mapped[str] = mapped_column(String(64), index=True)
    ticket: Mapped[str] = mapped_column(String(32), index=True)
    state: Mapped[str] = mapped_column(String(16))
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    note: Mapped[str] = mapped_column(Text, default="")
    segments: Mapped[str] = mapped_column(Text, default="[]")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    charged_seconds: Mapped[int] = mapped_column(Integer, default=0)


class PendingUploadCleanup(Base):
    """与项目删除一起提交，文件被占用或服务重启时仍可继续清理。"""
    __tablename__ = "pending_upload_cleanup"

    project_id: Mapped[str] = mapped_column(String(48), primary_key=True)


class UploadReceipt(Base):
    """跨重启的上传回执，独立建表以兼容已有的 study_assets。"""
    __tablename__ = "upload_receipts"

    project_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    operation_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    asset_id: Mapped[str] = mapped_column(String(48), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)


class ErrorTrace(Base):
    __tablename__ = "error_traces"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(48), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    error_type: Mapped[str] = mapped_column(String(120), nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    code_snippet: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tensor_summary: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    matched_concept: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    hint_l1: Mapped[str] = mapped_column(Text, nullable=False, default="")
    hint_l2: Mapped[str] = mapped_column(Text, nullable=False, default="")
    hint_l3: Mapped[str] = mapped_column(Text, nullable=False, default="")
    unlocked_level: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)


class ExperimentLog(Base):
    __tablename__ = "experiment_logs"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(48), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    run_name: Mapped[str] = mapped_column(String(160), nullable=False)
    hyperparams: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    metrics: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    hypothesis_note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    linked_asset_ids: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)


class EvidenceMark(Base):
    """同一份素材在不同记录中可以有不同的定位点。"""
    __tablename__ = "evidence_marks"

    project_id: Mapped[str] = mapped_column(String(48), ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    record_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    asset_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    position: Mapped[str] = mapped_column(Text, nullable=False)


class ReviewChallenge(Base):
    """M7 的埋雷题表，先建好让后续模块不用改库。"""

    __tablename__ = "review_challenges"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(48), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_trace_id: Mapped[str] = mapped_column(String(48), nullable=False, default="")
    flawed_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    planted_flaw_truth: Mapped[str] = mapped_column(Text, nullable=False, default="")
    student_annotation_path: Mapped[str] = mapped_column(Text, nullable=False, default="")
    student_voice_explain: Mapped[str] = mapped_column(Text, nullable=False, default="")
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    feedback: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)


class TelemetryLog(Base):
    """M8 的流量与耗时埋点表。"""

    __tablename__ = "telemetry_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    endpoint: Mapped[str] = mapped_column(String(200), nullable=False)
    method: Mapped[str] = mapped_column(String(12), nullable=False)
    request_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    response_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    llm_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)
