"""M6.1 AI 服务层异常。

设计约定：
- 所有对调用方可见的失败都用这里的类型表达，便于上层区分认证、限流、
  网络、服务端、响应格式、JSON 解析和结构校验问题。
- 错误消息与 ``to_dict`` 不包含 API Key；上游错误正文会先脱敏、截断，
  且认证失败不回传上游正文。
- ``retryable`` 由异常类型决定，调用方不需要猜测是否值得重试。
"""

from __future__ import annotations

from typing import Any


class AIError(Exception):
    """AI 服务层基础异常。"""

    default_code = "ai_error"
    default_retryable = False

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        retryable: bool | None = None,
        status_code: int | None = None,
        provider: str | None = None,
        model: str | None = None,
        attempts: int = 1,
        latency_ms: float = 0.0,
        detail: str | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.retryable = self.default_retryable if retryable is None else retryable
        self.status_code = status_code
        self.provider = provider
        self.model = model
        self.attempts = attempts
        self.latency_ms = latency_ms
        self.detail = detail
        self.retry_after = retry_after

    def to_dict(self) -> dict[str, Any]:
        """返回可安全记录/返回给上层的错误信息（不含密钥）。"""
        return {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
            "status_code": self.status_code,
            "provider": self.provider,
            "model": self.model,
            "attempts": self.attempts,
            "latency_ms": self.latency_ms,
            "retry_after": self.retry_after,
            "detail": self.detail,
        }

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(code={self.code!r}, retryable={self.retryable}, "
            f"attempts={self.attempts}, status_code={self.status_code})"
        )


class AIConfigurationError(AIError):
    """环境变量存在但格式/取值无效。"""

    default_code = "ai_config_invalid"

    def __init__(self, message: str, *, attempts: int = 0, **kwargs: Any) -> None:
        super().__init__(message, attempts=attempts, **kwargs)


class AIModelUnavailableError(AIError):
    """未提供 API Key、模型名或必要地址，模型处于不可用状态。"""

    default_code = "ai_not_configured"

    def __init__(self, message: str, *, attempts: int = 0, **kwargs: Any) -> None:
        super().__init__(message, attempts=attempts, **kwargs)


class AIInvalidRequestError(AIError):
    """调用方传入的消息、参数或响应模型本身不合法。"""

    default_code = "ai_invalid_request"

    def __init__(self, message: str, *, attempts: int = 0, **kwargs: Any) -> None:
        super().__init__(message, attempts=attempts, **kwargs)


class AIAuthenticationError(AIError):
    """HTTP 401/403：认证或权限失败，不可恢复，不重试。"""

    default_code = "ai_auth_failed"


class AIRateLimitError(AIError):
    """HTTP 429：被限流，可有限重试。"""

    default_code = "ai_rate_limited"
    default_retryable = True


class AINetworkError(AIError):
    """DNS、连接、TLS 等传输层失败，可有限重试。"""

    default_code = "ai_network_error"
    default_retryable = True


class AITimeoutError(AIError):
    """连接、读取或整体等待超时，可有限重试。"""

    default_code = "ai_timeout"
    default_retryable = True


class AIServerError(AIError):
    """HTTP 5xx：上游服务端异常，可有限重试。"""

    default_code = "ai_server_error"
    default_retryable = True


class AIRequestError(AIError):
    """其他 4xx：请求被上游拒绝，重试通常无意义。"""

    default_code = "ai_request_error"


class AIResponseFormatError(AIError):
    """HTTP 成功但响应不是 OpenAI 兼容的 JSON 报文结构。"""

    default_code = "ai_response_format"


class AICredentialEchoError(AIResponseFormatError):
    """上游响应在正文、元数据或字段名中回显了凭据；已拒绝，不可重试。"""

    default_code = "ai_credential_echo"


class AIJSONFormatError(AIError):
    """模型返回的文本不是合法 JSON（结构化输出解析失败）。"""

    default_code = "ai_json_format"


class AIOutputValidationError(AIError):
    """模型返回了合法 JSON，但未通过 Pydantic 结构校验。"""

    default_code = "ai_output_validation"

    def __init__(self, message: str, *, errors: list[dict[str, Any]] | None = None, **kwargs: Any) -> None:
        # 只保留字段路径、错误类型和提示，不携带校验失败的原始输入，避免回显敏感数据。
        self.errors = errors or []
        super().__init__(message, **kwargs)

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data["errors"] = self.errors
        return data


class AIUnexpectedError(AIError):
    """未归类的传输/客户端异常；保守视为不可重试。"""

    default_code = "ai_unexpected"


__all__ = [
    "AIError",
    "AIConfigurationError",
    "AIModelUnavailableError",
    "AIInvalidRequestError",
    "AIAuthenticationError",
    "AIRateLimitError",
    "AINetworkError",
    "AITimeoutError",
    "AIServerError",
    "AIRequestError",
    "AIResponseFormatError",
    "AICredentialEchoError",
    "AIJSONFormatError",
    "AIOutputValidationError",
    "AIUnexpectedError",
]
