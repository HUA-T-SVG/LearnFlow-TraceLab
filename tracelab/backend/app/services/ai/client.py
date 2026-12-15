"""M6.1 OpenAI 兼容的异步文本/结构化 JSON 调用客户端。

实现取舍：
- 不新增第三方 HTTP 依赖：使用标准库 ``urllib.request`` 发请求，再通过
  ``asyncio.to_thread`` + ``asyncio.wait_for`` 暴露异步入口。对于当前
  “独立服务层、少量调用”的定位足够，也避免为单个模块增加生产依赖。
- 重试只覆盖瞬时错误（超时、网络、408、429、5xx）；认证失败、其他 4xx、
  模型返回的 JSON 解析失败与 Pydantic 结构校验失败都不重试，避免浪费额度。
- 传输层可注入（``transport``），自动化测试全部使用模拟响应，不访问真实 API。
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import socket
import time
import urllib.error
import urllib.request
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
from typing import Any, Protocol, TypeVar
from urllib.parse import quote, quote_plus

from pydantic import BaseModel, ValidationError

from .config import AIConfig
from .exceptions import (
    AIAuthenticationError,
    AIConfigurationError,
    AICredentialEchoError,
    AIError,
    AIInvalidRequestError,
    AIJSONFormatError,
    AIModelUnavailableError,
    AINetworkError,
    AIOutputValidationError,
    AIRateLimitError,
    AIRequestError,
    AIResponseFormatError,
    AIServerError,
    AITimeoutError,
    AIUnexpectedError,
)
from .schemas import AIAvailability, AIMetadata, AIResponse, ChatMessage

logger = logging.getLogger("app.services.ai")

T = TypeVar("T", bound=BaseModel)

_BASE_BACKOFF_SECONDS = 0.5
_MAX_BACKOFF_SECONDS = 8.0
_MAX_RETRY_AFTER_SECONDS = 10.0
_MAX_ERROR_DETAIL_CHARS = 300
_MAX_ERROR_BODY_BYTES = 32768
_MAX_TOKEN_LIMIT = 32768
_MAX_REQUEST_ID_CHARS = 128
_MAX_MODEL_NAME_CHARS = 200
_REDACTED = "[REDACTED]"
_MAX_NONFINITE_ERRORS = 10
_MAX_TREE_DEPTH = 30


@dataclass(frozen=True)
class AIHTTPResponse:
    """传输层返回的中立 HTTP 响应，测试可构造它来模拟上游。"""

    status_code: int
    body: bytes | str = b""
    headers: Mapping[str, str] = field(default_factory=dict)


class AIHTTPTransport(Protocol):
    """可替换的同步 HTTP 传输接口；客户端在线程中调用它。"""

    def post_json(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
        timeout: float,
    ) -> AIHTTPResponse: ...


class UrllibHTTPTransport:
    """基于标准库的 OpenAI 兼容 Chat Completions HTTP 传输。"""

    def post_json(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
        timeout: float,
    ) -> AIHTTPResponse:
        try:
            data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError):
            # 不在异常里回显 payload，避免提示词/参数进入错误链。
            raise ValueError("AI 请求体无法编码为 JSON") from None

        request = urllib.request.Request(url, data=data, headers=dict(headers), method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                body = response.read()
                return AIHTTPResponse(
                    status_code=int(response.status),
                    body=body,
                    headers={str(k).lower(): str(v) for k, v in response.headers.items()},
                )
        except urllib.error.HTTPError as exc:
            try:
                body = exc.read(_MAX_ERROR_BODY_BYTES)
            except OSError:
                body = b""
            finally:
                exc.close()
            return AIHTTPResponse(
                status_code=int(exc.code),
                body=body,
                headers={str(k).lower(): str(v) for k, v in (exc.headers or {}).items()},
            )
        except (TimeoutError, socket.timeout):
            raise TimeoutError("AI 请求超时") from None
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise TimeoutError("AI 请求超时") from None
            raise ConnectionError("无法连接 AI 服务") from None
        except OSError:
            raise ConnectionError("无法连接 AI 服务") from None


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """每层对象在转成字典前检查，避免字段被覆盖后原文仍带有未经校验的内容。"""
    result = {}
    for name, value in pairs:
        if name in result:
            # 不在错误信息中附带来自上游的字段名或值。
            raise ValueError("重复的 JSON 字段")
        result[name] = value
    return result


def _clip(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _redact(text: str, secret: str | None) -> str:
    if not text:
        return ""
    result = text
    if secret:
        variants = {secret, quote(secret, safe=""), quote_plus(secret)}
        try:
            variants.add(json.dumps(secret, ensure_ascii=False)[1:-1])
            variants.add(json.dumps(secret)[1:-1])
        except (TypeError, ValueError):
            pass
        for variant in variants:
            if variant:
                result = result.replace(variant, _REDACTED)
    # 有些上游会回显认证头；即便密钥不在当前配置里也按 Bearer 形式再做一层兜底。
    result = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+", r"\1" + _REDACTED, result)
    return result


def _extract_provider_detail(body: bytes | str, secret: str | None) -> str | None:
    if isinstance(body, bytes):
        text = body.decode("utf-8", errors="replace")
    else:
        text = str(body)
    if not text.strip():
        return None
    safe = _redact(text, secret)
    # 只保留上游错误消息的短片段，不把完整响应（可能含请求内容）写入异常。
    return _clip(safe, _MAX_ERROR_DETAIL_CHARS)


def _header(headers: Mapping[str, str], name: str) -> str | None:
    if not headers:
        return None
    wanted = name.lower()
    for key, value in headers.items():
        if str(key).lower() == wanted:
            return str(value)
    return None


def _parse_retry_after(headers: Mapping[str, str]) -> float | None:
    raw = _header(headers, "retry-after")
    if not raw:
        return None
    try:
        seconds = float(raw.strip())
        if math.isfinite(seconds) and seconds >= 0:
            return seconds
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(raw)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        delta = (when - datetime.now(timezone.utc)).total_seconds()
        return max(0.0, delta)
    except (TypeError, ValueError, OverflowError):
        return None


def _token_count(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _usage(data: Mapping[str, Any]) -> tuple[int | None, int | None, int | None]:
    usage = data.get("usage")
    if not isinstance(usage, Mapping):
        return None, None, None
    return (
        _token_count(usage.get("prompt_tokens")),
        _token_count(usage.get("completion_tokens")),
        _token_count(usage.get("total_tokens")),
    )


def _validation_details(exc: ValidationError) -> list[dict[str, str]]:
    """只保留 loc/type/msg，不携带输入值，避免模型输出或敏感数据进入错误/日志。"""
    return _validation_details_redacted(exc, None)


def _validation_details_redacted(exc: ValidationError, secret: str | None) -> list[dict[str, str]]:
    """同 ``_validation_details``，但额外对 loc/type/msg 做凭据脱敏。"""
    details: list[dict[str, str]] = []
    for item in exc.errors()[:10]:
        location = _redact(".".join(str(part) for part in item.get("loc", ())) or "root", secret)
        details.append({
            "loc": location[:120],
            "type": _redact(str(item.get("type", "")), secret)[:80],
            "msg": _redact(str(item.get("msg", "")), secret)[:160],
        })
    return details


def _secret_variants(secret: str | None) -> tuple[str, ...]:
    if not secret:
        return ()
    variants = {secret, quote(secret, safe=""), quote_plus(secret)}
    try:
        variants.add(json.dumps(secret, ensure_ascii=False)[1:-1])
        variants.add(json.dumps(secret)[1:-1])
    except (TypeError, ValueError):
        pass
    return tuple(item for item in variants if item)


def _contains_secret(value: Any, secret: str | None, depth: int = 0) -> bool:
    """递归判断任意 JSON 值/文本是否含凭据（含 URL 编码与 JSON 转义形式）。"""
    variants = _secret_variants(secret)
    if not variants or value is None or depth > _MAX_TREE_DEPTH:
        return False
    if isinstance(value, str):
        return any(item in value for item in variants)
    if isinstance(value, Mapping):
        return any(
            _contains_secret(str(key), secret, depth + 1)
            or _contains_secret(item, secret, depth + 1)
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple, set)):
        return any(_contains_secret(item, secret, depth + 1) for item in value)
    if isinstance(value, (int, float, bool)):
        text = str(value)
        return any(item in text for item in variants)
    return False


def _is_content_path(path: tuple[str, ...]) -> bool:
    """OpenAI 兼容响应中的模型正文路径；正文单独按文本/结构规则处理。"""
    return len(path) == 4 and path[0] == "choices" and path[2] == "message" and path[3] == "content"


def _contains_secret_in_metadata(value: Any, secret: str | None,
                                 path: tuple[str, ...] = (), depth: int = 0) -> bool:
    """扫描响应信封与 Headers，跳过 choices[].message.content 正文位置。"""
    if not secret or value is None or depth > _MAX_TREE_DEPTH:
        return False
    if isinstance(value, str):
        return _contains_secret(value, secret)
    if isinstance(value, Mapping):
        for key, item in value.items():
            if _contains_secret(str(key), secret):
                return True
            child = path + (str(key),)
            if _is_content_path(child):
                continue
            if _contains_secret_in_metadata(item, secret, child, depth + 1):
                return True
        return False
    if isinstance(value, (list, tuple, set)):
        for index, item in enumerate(value):
            child = path + (str(index),)
            if _is_content_path(child):
                continue
            if _contains_secret_in_metadata(item, secret, child, depth + 1):
                return True
        return False
    if isinstance(value, (int, float, bool)):
        return _contains_secret(str(value), secret)
    return False


def _contains_secret_in_keys(value: Any, secret: str | None, depth: int = 0) -> bool:
    """扫描结构化结果的所有字段名（含嵌套），用于在校验前拦截回显。"""
    if not secret or depth > _MAX_TREE_DEPTH:
        return False
    if isinstance(value, Mapping):
        for key, item in value.items():
            if _contains_secret(str(key), secret):
                return True
            if _contains_secret_in_keys(item, secret, depth + 1):
                return True
    elif isinstance(value, (list, tuple)):
        return any(_contains_secret_in_keys(item, secret, depth + 1) for item in value)
    return False


def _schema_field_names(schema: type[BaseModel]) -> set[str]:
    names: set[str] = set()
    for name, field in schema.model_fields.items():
        names.add(name)
        alias = getattr(field, "alias", None)
        if isinstance(alias, str):
            names.add(alias)
        validation_alias = getattr(field, "validation_alias", None)
        if isinstance(validation_alias, str):
            names.add(validation_alias)
    return names


def _contains_secret_in_unknown_fields(
    parsed: Any, schema: type[BaseModel], secret: str | None,
) -> bool:
    """额外字段（schema 未声明）的值若回显凭据，直接拒绝响应。"""
    if not secret or not isinstance(parsed, Mapping):
        return False
    known = _schema_field_names(schema)
    for key, item in parsed.items():
        if str(key) in known:
            continue
        if _contains_secret(str(key), secret) or _contains_secret(item, secret):
            return True
    return False


def _contains_secret_in_validated(value: Any, secret: str | None, depth: int = 0) -> bool:
    """扫描 Pydantic 校验后的模型、容器与标量，防止有效结构把凭据带入结果。"""
    if not secret or value is None or depth > _MAX_TREE_DEPTH:
        return False
    if isinstance(value, str):
        return _contains_secret(value, secret)
    if isinstance(value, Mapping):
        return any(
            _contains_secret(str(key), secret) or _contains_secret_in_validated(item, secret, depth + 1)
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple, set)):
        return any(_contains_secret_in_validated(item, secret, depth + 1) for item in value)
    if isinstance(value, BaseModel):
        for name in type(value).model_fields:
            if _contains_secret(str(name), secret):
                return True
            if _contains_secret_in_validated(getattr(value, name, None), secret, depth + 1):
                return True
        extra = getattr(value, "model_extra", None)
        if extra and _contains_secret_in_validated(extra, secret, depth + 1):
            return True
        return False
    if isinstance(value, (int, float, bool)):
        return _contains_secret(str(value), secret)
    return False


def _safe_loc(path: tuple[str, ...], secret: str | None) -> str:
    location = ".".join(str(part) for part in path) or "root"
    return _redact(location, secret)[:120]


def _nonfinite_errors(value: Any, *, secret: str | None = None,
                      path: tuple[str, ...] = (), depth: int = 0) -> list[dict[str, str]]:
    """找出 JSON/模型结构中的 NaN、±Infinity 与指数溢出等非有限数值。"""
    if depth > _MAX_TREE_DEPTH:
        return []
    errors: list[dict[str, str]] = []

    def add(location_path: tuple[str, ...]) -> None:
        errors.append({
            "loc": _safe_loc(location_path, secret),
            "type": "finite_number",
            "msg": "Input should be a finite number",
        })

    if isinstance(value, float):
        if not math.isfinite(value):
            add(path)
        return errors
    if isinstance(value, Decimal):
        if not value.is_finite():
            add(path)
        return errors
    if isinstance(value, Mapping):
        for key, item in value.items():
            errors.extend(_nonfinite_errors(
                item, secret=secret, path=path + (str(key),), depth=depth + 1,
            ))
            if len(errors) >= _MAX_NONFINITE_ERRORS:
                break
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            errors.extend(_nonfinite_errors(
                item, secret=secret, path=path + (str(index),), depth=depth + 1,
            ))
            if len(errors) >= _MAX_NONFINITE_ERRORS:
                break
    elif isinstance(value, BaseModel):
        for name in type(value).model_fields:
            errors.extend(_nonfinite_errors(
                getattr(value, name, None), secret=secret, path=path + (str(name),), depth=depth + 1,
            ))
            if len(errors) >= _MAX_NONFINITE_ERRORS:
                break
        extra = getattr(value, "model_extra", None)
        if extra and len(errors) < _MAX_NONFINITE_ERRORS:
            errors.extend(_nonfinite_errors(
                extra, secret=secret, path=path, depth=depth + 1,
            ))
    return errors[:_MAX_NONFINITE_ERRORS]


def _nonfinite_message(errors: list[dict[str, str]]) -> str:
    locations = "、".join(item["loc"] for item in errors[:5])
    message = "模型输出包含非有限数值（NaN/Infinity 或指数溢出）"
    return message + (f"：{locations}" if locations else "")


class AIClient:
    """统一的异步模型调用入口。

    - ``generate_text``：返回 ``AIResponse[str]``；
    - ``generate_json``：要求模型输出 JSON，并用 Pydantic 校验为指定模型；
    - ``complete``：统一底层入口，可指定 ``response_model``；
    - ``availability``：未配置/配置错误时给出明确状态，调用时报可分类异常。
    """

    def __init__(
        self,
        config: AIConfig | None = None,
        *,
        transport: AIHTTPTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] | None = None,
    ) -> None:
        self.config = config or AIConfig.from_env()
        self._transport: AIHTTPTransport = transport or UrllibHTTPTransport()
        self._sleep: Callable[[float], Awaitable[None]] = sleep or asyncio.sleep

    def availability(self) -> AIAvailability:
        return self.config.availability()

    def _ensure_available(self) -> None:
        if self.config.available:
            return
        availability = self.config.availability()
        reason = availability.reason or "AI 模型未配置"
        kwargs = {"provider": self.config.provider, "model": self.config.model_name or None,
                  "attempts": 0, "latency_ms": 0.0}
        if self.config.invalid:
            raise AIConfigurationError(reason, **kwargs)
        raise AIModelUnavailableError(reason, **kwargs)

    # ------------------------------------------------------------------ 输入整理
    def _normalize_messages(
        self,
        messages: str | Sequence[ChatMessage | Mapping[str, Any]],
        system: str | None,
    ) -> list[ChatMessage]:
        try:
            if isinstance(messages, str):
                items = [ChatMessage(role="user", content=messages)]
            elif isinstance(messages, Sequence) and not isinstance(messages, (bytes, bytearray)):
                if not messages:
                    raise AIInvalidRequestError("messages 不能为空")
                items = [
                    item if isinstance(item, ChatMessage) else ChatMessage.model_validate(item)
                    for item in messages
                ]
            else:
                raise AIInvalidRequestError("messages 必须是字符串或消息序列")
            if system is not None:
                if not isinstance(system, str):
                    raise AIInvalidRequestError("system 必须是字符串")
                if system:
                    items.insert(0, ChatMessage(role="system", content=system))
        except ValidationError:
            raise AIInvalidRequestError("messages 需要包含合法的 role 与 content") from None
        if not items:
            raise AIInvalidRequestError("messages 不能为空")
        return items

    @staticmethod
    def _temperature(value: float | None, default: float) -> float:
        if value is None:
            return default
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise AIInvalidRequestError("temperature 需要是数字")
        if not math.isfinite(float(value)) or float(value) < 0 or float(value) > 2:
            raise AIInvalidRequestError("temperature 需要在 0 到 2 之间")
        return float(value)

    @staticmethod
    def _max_tokens(value: int | None, default: int) -> int:
        if value is None:
            return default
        if isinstance(value, bool) or not isinstance(value, int) or value < 1 or value > _MAX_TOKEN_LIMIT:
            raise AIInvalidRequestError(f"max_tokens 需要在 1 到 {_MAX_TOKEN_LIMIT} 之间")
        return value

    @staticmethod
    def _response_format(value: Mapping[str, Any] | None) -> dict[str, Any] | None:
        if value is None:
            return None
        if not isinstance(value, Mapping):
            raise AIInvalidRequestError("response_format 需要是 JSON 对象")
        return dict(value)

    # -------------------------------------------------------------- 请求与响应
    async def _post_once(
        self, url: str, headers: Mapping[str, str], payload: Mapping[str, Any],
    ) -> AIHTTPResponse:
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(
                    self._transport.post_json,
                    url,
                    headers=headers,
                    payload=payload,
                    timeout=self.config.timeout,
                ),
                timeout=self.config.timeout,
            )
        except AIError:
            raise
        except (TimeoutError, socket.timeout):
            raise AITimeoutError("AI 服务请求超时", provider=self.config.provider,
                                 model=self.config.model_name) from None
        except OSError:
            raise AINetworkError("无法连接 AI 服务", provider=self.config.provider,
                                 model=self.config.model_name) from None
        except Exception:
            raise AIUnexpectedError("AI 请求发送失败", provider=self.config.provider,
                                    model=self.config.model_name) from None

    def _classify_http_error(self, response: AIHTTPResponse, secret: str | None) -> AIError:
        status = int(response.status_code)
        provider, model = self.config.provider, self.config.model_name
        common: dict[str, Any] = {"status_code": status, "provider": provider, "model": model}
        if status in (401, 403):
            # 认证失败不回传上游正文，避免某些网关在报错里回显密钥。
            return AIAuthenticationError(
                "AI 服务认证失败，请检查 TRACELAB_AI_API_KEY 与模型权限", **common
            )
        detail = _extract_provider_detail(response.body, secret)
        if status == 429:
            return AIRateLimitError(
                "AI 服务请求过于频繁（HTTP 429），请稍后重试",
                retry_after=_parse_retry_after(response.headers), detail=detail, **common
            )
        if status == 408:
            return AITimeoutError("AI 服务请求超时（HTTP 408）", detail=detail, **common)
        if 500 <= status <= 599:
            return AIServerError(f"AI 服务暂时不可用（HTTP {status}）", detail=detail, **common)
        if 400 <= status < 500:
            return AIRequestError(f"AI 请求被上游拒绝（HTTP {status}）", detail=detail, **common)
        return AIResponseFormatError(f"AI 服务返回了未预期的 HTTP 状态码 {status}", **common)

    def _parse_envelope(
        self, response: AIHTTPResponse, secret: str | None,
    ) -> tuple[dict[str, Any], str]:
        try:
            status = int(response.status_code)
        except (TypeError, ValueError):
            raise AIResponseFormatError("AI 服务返回了无效的 HTTP 状态码",
                                        provider=self.config.provider,
                                        model=self.config.model_name) from None
        if not 200 <= status < 300:
            raise self._classify_http_error(response, secret)

        body = response.body
        try:
            text = body.decode("utf-8") if isinstance(body, (bytes, bytearray)) else str(body)
        except UnicodeDecodeError:
            raise AIResponseFormatError("AI 服务响应不是 UTF-8 文本", status_code=status,
                                        provider=self.config.provider,
                                        model=self.config.model_name) from None
        if not text.strip():
            raise AIResponseFormatError("AI 服务返回了空响应", status_code=status,
                                        provider=self.config.provider, model=self.config.model_name)
        try:
            data = json.loads(text, object_pairs_hook=_unique_object)
        except (ValueError, RecursionError):
            raise AIResponseFormatError("AI 服务响应不是合法 JSON", status_code=status,
                                        provider=self.config.provider,
                                        model=self.config.model_name) from None
        if not isinstance(data, dict):
            raise AIResponseFormatError("AI 服务响应不是 JSON 对象", status_code=status,
                                        provider=self.config.provider, model=self.config.model_name)

        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], Mapping):
            raise AIResponseFormatError("AI 服务响应缺少 choices", status_code=status,
                                        provider=self.config.provider, model=self.config.model_name)
        message = choices[0].get("message")
        if not isinstance(message, Mapping):
            raise AIResponseFormatError("AI 服务响应缺少 choices[0].message", status_code=status,
                                        provider=self.config.provider, model=self.config.model_name)
        content = message.get("content")
        if not isinstance(content, str):
            raise AIResponseFormatError("AI 服务响应缺少文本内容", status_code=status,
                                        provider=self.config.provider, model=self.config.model_name)
        return data, content

    def _build_metadata(
        self,
        data: Mapping[str, Any],
        response: AIHTTPResponse,
        attempts: int,
        latency_ms: float,
    ) -> AIMetadata:
        response_model = data.get("model")
        model = response_model.strip() if isinstance(response_model, str) and response_model.strip() else self.config.model_name
        choices = data.get("choices") or []
        finish_reason = None
        if choices and isinstance(choices[0], Mapping):
            raw_reason = choices[0].get("finish_reason")
            if isinstance(raw_reason, str) and raw_reason:
                finish_reason = raw_reason[:80]
        prompt_tokens, completion_tokens, total_tokens = _usage(data)
        request_id = _header(response.headers, "x-request-id")
        if not request_id and isinstance(data.get("id"), str):
            request_id = data["id"]
        if request_id:
            request_id = _clip(str(request_id), _MAX_REQUEST_ID_CHARS)
        return AIMetadata(
            provider=self.config.provider,
            model=model[:_MAX_MODEL_NAME_CHARS],
            requested_model=self.config.model_name,
            latency_ms=latency_ms,
            attempts=attempts,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            finish_reason=finish_reason,
            request_id=request_id or None,
        )

    @staticmethod
    def _elapsed_ms(started: float) -> float:
        return round(max(0.0, (time.perf_counter() - started) * 1000), 2)

    def _retry_delay(self, exc: AIError, attempt: int) -> float:
        delay = min(_MAX_BACKOFF_SECONDS, _BASE_BACKOFF_SECONDS * (2 ** (attempt - 1)))
        if isinstance(exc, AIRateLimitError) and exc.retry_after is not None:
            delay = max(delay, min(exc.retry_after, _MAX_RETRY_AFTER_SECONDS))
        return delay

    def _credential_echo_error(self, response: AIHTTPResponse) -> AICredentialEchoError:
        return AICredentialEchoError(
            "AI 服务响应中检测到凭据回显，已拒绝该响应",
            status_code=int(response.status_code),
            provider=self.config.provider,
            model=self.config.model_name,
        )

    async def _invoke(
        self,
        payload: Mapping[str, Any],
        *,
        response_model: type[BaseModel] | None,
    ) -> AIResponse[Any]:
        self._ensure_available()
        secret = self.config.get_api_key()
        if not secret:
            self._ensure_available()
            raise AIModelUnavailableError("AI 模型未配置缺少 TRACELAB_AI_API_KEY",
                                          provider=self.config.provider, attempts=0)
        url = self.config.api_endpoint
        headers = {
            "Authorization": f"Bearer {secret}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        started = time.perf_counter()
        max_attempts = 1 + self.config.max_retries
        last_error: AIError | None = None

        for attempt in range(1, max_attempts + 1):
            try:
                response = await self._post_once(url, headers, payload)
                data, content = self._parse_envelope(response, secret)
                # 返回对象/元数据/字段名中出现凭据时拒绝整条响应；不把原值写入异常或日志。
                if (
                    _contains_secret(dict(response.headers or {}), secret)
                    or _contains_secret_in_metadata(data, secret)
                ):
                    raise self._credential_echo_error(response)
                elapsed = self._elapsed_ms(started)
                metadata = self._build_metadata(data, response, attempt, elapsed)

                if response_model is None:
                    if not content.strip():
                        raise AIResponseFormatError(
                            "AI 服务返回了空文本内容", status_code=response.status_code,
                            provider=self.config.provider, model=metadata.model,
                            attempts=attempt, latency_ms=elapsed,
                        )
                    if _contains_secret(content, secret):
                        raise self._credential_echo_error(response)
                    logger.debug(
                        "AI 调用成功 provider=%s model=%s attempts=%s status=%s latency_ms=%.2f",
                        self.config.provider, self.config.model_name, attempt,
                        response.status_code, elapsed,
                    )
                    return AIResponse[str](content=content, text=content, metadata=metadata)

                try:
                    parsed = json.loads(content, object_pairs_hook=_unique_object)
                except (ValueError, RecursionError) as exc:
                    message = "模型返回内容不是合法 JSON"
                    if isinstance(exc, json.JSONDecodeError):
                        message += f"（第 {exc.lineno} 行第 {exc.colno} 列）"
                    raise AIJSONFormatError(
                        message, status_code=response.status_code, provider=self.config.provider,
                        model=metadata.model, attempts=attempt, latency_ms=elapsed,
                    ) from None
                # 字段名回显：不能等到 Pydantic 报错（loc 会把字段名带进异常文本/属性）。
                if _contains_secret_in_keys(parsed, secret):
                    raise self._credential_echo_error(response)
                # schema 未声明的额外字段值回显也直接拒绝；已知字段的非法值仍走结构校验，
                # 这样校验错误不会回显输入，同时保留既有校验语义。
                if _contains_secret_in_unknown_fields(parsed, response_model, secret):
                    raise self._credential_echo_error(response)
                # 数值校验：NaN/Infinity 以及 1e400 等指数溢出在 Pydantic 之前拦截。
                nonfinite = _nonfinite_errors(parsed, secret=secret)
                if nonfinite:
                    raise AIOutputValidationError(
                        _nonfinite_message(nonfinite), errors=nonfinite,
                        status_code=response.status_code, provider=self.config.provider,
                        model=metadata.model, attempts=attempt, latency_ms=elapsed,
                    )
                try:
                    validated = response_model.model_validate(parsed)
                except ValidationError as exc:
                    details = _validation_details_redacted(exc, secret)
                    summary = "；".join(f"{item['loc']}: {item['msg']}" for item in details[:5])
                    raise AIOutputValidationError(
                        "模型输出未通过结构校验" + (f"：{summary}" if summary else ""),
                        errors=details, status_code=response.status_code,
                        provider=self.config.provider, model=metadata.model,
                        attempts=attempt, latency_ms=elapsed,
                    ) from None
                # 字符串 "NaN"/"1e400" 等经 Pydantic 强制转换后可能变成非有限 float，校验后再查一次。
                nonfinite = _nonfinite_errors(validated, secret=secret)
                if nonfinite:
                    raise AIOutputValidationError(
                        _nonfinite_message(nonfinite), errors=nonfinite,
                        status_code=response.status_code, provider=self.config.provider,
                        model=metadata.model, attempts=attempt, latency_ms=elapsed,
                    )
                # 校验成功后，原始结构中任何位置（含被额外字段忽略策略丢弃的嵌套值）
                # 若回显凭据，也拒绝整条响应，不能带着凭据进入 AIResponse。
                if (_contains_secret(content, secret) or _contains_secret(parsed, secret)
                        or _contains_secret_in_validated(validated, secret)):
                    raise self._credential_echo_error(response)
                logger.debug(
                    "AI 调用成功 provider=%s model=%s attempts=%s status=%s latency_ms=%.2f",
                    self.config.provider, self.config.model_name, attempt,
                    response.status_code, elapsed,
                )
                return AIResponse[Any](content=validated, text=content, metadata=metadata)
            except AIError as exc:
                last_error = exc
                elapsed = self._elapsed_ms(started)
                exc.attempts = attempt
                exc.latency_ms = elapsed
                exc.provider = exc.provider or self.config.provider
                exc.model = exc.model or self.config.model_name

                if not exc.retryable or attempt >= max_attempts:
                    logger.error(
                        "AI 调用失败 provider=%s model=%s attempts=%s status=%s code=%s latency_ms=%.2f",
                        self.config.provider, self.config.model_name, attempt,
                        exc.status_code if exc.status_code is not None else "-",
                        exc.code, elapsed,
                    )
                    raise
                delay = self._retry_delay(exc, attempt)
                logger.warning(
                    "AI 请求失败，准备重试 provider=%s model=%s attempt=%s/%s status=%s code=%s "
                    "latency_ms=%.2f delay=%.2fs",
                    self.config.provider, self.config.model_name, attempt, max_attempts,
                    exc.status_code if exc.status_code is not None else "-",
                    exc.code, elapsed, delay,
                )
                await self._sleep(delay)

        # 理论不可达：循环在最后一次失败时已 raise；保留兜底且绝不伪造成功响应。
        if last_error is not None:
            raise last_error
        raise AIUnexpectedError("AI 调用未产生结果", provider=self.config.provider,
                                model=self.config.model_name)

    # ---------------------------------------------------------------- 公开入口
    async def complete(
        self,
        messages: str | Sequence[ChatMessage | Mapping[str, Any]],
        *,
        response_model: type[BaseModel] | None = None,
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: Mapping[str, Any] | None = None,
    ) -> AIResponse[Any]:
        """统一底层入口：response_model 为空时返回文本，否则解析 JSON 并校验。"""
        self._ensure_available()
        if response_model is not None and not (
            isinstance(response_model, type) and issubclass(response_model, BaseModel)
        ):
            raise AIInvalidRequestError("response_model 必须是 Pydantic BaseModel 子类")
        normalized = self._normalize_messages(messages, system)
        payload: dict[str, Any] = {
            "model": self.config.model_name,
            "messages": [message.model_dump() for message in normalized],
            "temperature": self._temperature(temperature, self.config.temperature),
            "max_tokens": self._max_tokens(max_tokens, self.config.max_tokens),
        }
        fmt = self._response_format(response_format)
        if fmt is not None:
            payload["response_format"] = fmt
        return await self._invoke(payload, response_model=response_model)

    async def generate_text(
        self,
        messages: str | Sequence[ChatMessage | Mapping[str, Any]],
        *,
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: Mapping[str, Any] | None = None,
    ) -> AIResponse[str]:
        """普通文本调用。"""
        result = await self.complete(
            messages, response_model=None, system=system, temperature=temperature,
            max_tokens=max_tokens, response_format=response_format,
        )
        return AIResponse[str](content=str(result.content), text=result.text, metadata=result.metadata)

    async def generate_json(
        self,
        messages: str | Sequence[ChatMessage | Mapping[str, Any]],
        schema: type[T],
        *,
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        response_format: Mapping[str, Any] | None = None,
        json_mode: bool = True,
    ) -> AIResponse[T]:
        """结构化 JSON 调用：默认附带 ``response_format={"type": "json_object"}``。

        若供应商不支持 JSON mode，可传 ``json_mode=False`` 或自定义 ``response_format``；
        返回内容仍会严格按 ``schema`` 校验。
        """
        if not (isinstance(schema, type) and issubclass(schema, BaseModel)):
            raise AIInvalidRequestError("schema 必须是 Pydantic BaseModel 子类")
        fmt: Mapping[str, Any] | None
        if response_format is not None:
            fmt = response_format
        elif json_mode:
            fmt = {"type": "json_object"}
        else:
            fmt = None
        result = await self.complete(
            messages, response_model=schema, system=system, temperature=temperature,
            max_tokens=max_tokens, response_format=fmt,
        )
        return AIResponse[T](content=result.content, text=result.text, metadata=result.metadata)


async def generate_text(
    messages: str | Sequence[ChatMessage | Mapping[str, Any]],
    *,
    system: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    response_format: Mapping[str, Any] | None = None,
    config: AIConfig | None = None,
    transport: AIHTTPTransport | None = None,
    sleep: Callable[[float], Awaitable[None]] | None = None,
) -> AIResponse[str]:
    """模块级文本入口；每次按当前环境变量创建客户端（不缓存配置）。"""
    client = AIClient(config=config, transport=transport, sleep=sleep)
    return await client.generate_text(
        messages, system=system, temperature=temperature, max_tokens=max_tokens,
        response_format=response_format,
    )


async def generate_json(
    messages: str | Sequence[ChatMessage | Mapping[str, Any]],
    schema: type[T],
    *,
    system: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    response_format: Mapping[str, Any] | None = None,
    json_mode: bool = True,
    config: AIConfig | None = None,
    transport: AIHTTPTransport | None = None,
    sleep: Callable[[float], Awaitable[None]] | None = None,
) -> AIResponse[T]:
    """模块级结构化入口；每次按当前环境变量创建客户端（不缓存配置）。"""
    client = AIClient(config=config, transport=transport, sleep=sleep)
    return await client.generate_json(
        messages, schema, system=system, temperature=temperature, max_tokens=max_tokens,
        response_format=response_format, json_mode=json_mode,
    )


def ai_availability(config: AIConfig | None = None) -> AIAvailability:
    """返回当前环境/给定配置的模型可用性状态。"""
    return (config or AIConfig.from_env()).availability()


__all__ = [
    "AIHTTPResponse",
    "AIHTTPTransport",
    "UrllibHTTPTransport",
    "AIClient",
    "generate_text",
    "generate_json",
    "ai_availability",
]
