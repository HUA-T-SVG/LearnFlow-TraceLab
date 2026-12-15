"""M6.1 AI 服务层对外的数据结构。

这里只定义数据结构，不读取环境变量、不发起网络请求，导入时不会产生副作用。
"""

from __future__ import annotations

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

# 结构化输出校验失败时使用的泛型参数上界由调用方保证；运行时不强绑 Pydantic 模型。
T = TypeVar("T")

AIStatus = Literal["ready", "not_configured", "invalid_config"]


class ChatMessage(BaseModel):
    """一条 Chat Completions 消息。"""

    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)


class AIMetadata(BaseModel):
    """一次模型调用的可观测元数据，不包含 API Key、提示词或原始响应体。"""

    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str
    requested_model: str
    latency_ms: float = Field(ge=0)
    attempts: int = Field(ge=1)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)
    finish_reason: str | None = None
    request_id: str | None = None


class AIResponse(BaseModel, Generic[T]):
    """统一响应：普通文本的 content 为 str，结构化 JSON 的 content 为 Pydantic 模型实例。"""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    content: T
    text: str
    metadata: AIMetadata


class AIAvailability(BaseModel):
    """模型可用性状态。未配置/配置无效时返回明确原因，而不是抛出启动期异常。"""

    model_config = ConfigDict(extra="forbid")

    available: bool
    status: AIStatus
    reason: str | None = None
    provider: str
    model: str | None = None
    missing: list[str] = Field(default_factory=list)
    invalid: list[str] = Field(default_factory=list)


__all__ = ["AIStatus", "ChatMessage", "AIMetadata", "AIResponse", "AIAvailability"]
