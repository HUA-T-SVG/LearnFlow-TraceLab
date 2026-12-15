"""M6.1 AI 模型配置读取。

环境变量统一使用 ``TRACELAB_AI_`` 前缀。本模块只做纯读取与校验：
- 不在导入期读取或校验环境变量，避免 FastAPI 启动因 AI 配置缺失/错误而失败；
- 不在异常、repr 或日志中暴露 API Key；
- 未配置或配置错误时由 ``availability()`` 返回明确的不可用状态。
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from .schemas import AIAvailability

ENV_PREFIX = "TRACELAB_AI_"

DEFAULT_PROVIDER = "openai_compatible"
DEFAULT_TIMEOUT = 20.0
DEFAULT_MAX_RETRIES = 2
DEFAULT_MAX_TOKENS = 1024
DEFAULT_TEMPERATURE = 0.2

MAX_TIMEOUT = 300.0
MAX_RETRIES = 5
MAX_TOKENS_LIMIT = 32768
MAX_TEMPERATURE = 2.0


@dataclass(frozen=True)
class ProviderPreset:
    """OpenAI 兼容供应商预设：只提供默认地址，模型名仍由使用方显式配置。"""

    provider: str
    label: str
    default_base_url: str | None


PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    "openai": ProviderPreset("openai", "OpenAI", "https://api.openai.com/v1"),
    "deepseek": ProviderPreset("deepseek", "DeepSeek", "https://api.deepseek.com/v1"),
    "qwen": ProviderPreset("qwen", "通义千问", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
    "openai_compatible": ProviderPreset("openai_compatible", "OpenAI 兼容服务", None),
}
SUPPORTED_PROVIDERS = tuple(PROVIDER_PRESETS)

_PROVIDER_ALIASES = {
    "openai": "openai",
    "deepseek": "deepseek",
    "deepseek_ai": "deepseek",
    "qwen": "qwen",
    "tongyi": "qwen",
    "tongyiqianwen": "qwen",
    "dashscope": "qwen",
    "openai_compatible": "openai_compatible",
    "compatible": "openai_compatible",
    "custom": "openai_compatible",
}


def _raw(env: Mapping[str, str], name: str) -> str:
    value = env.get(ENV_PREFIX + name)
    return "" if value is None else str(value).strip()


def _canonical_provider(raw: str) -> str | None:
    key = raw.strip().lower().replace("-", "_")
    return _PROVIDER_ALIASES.get(key)


def _normalize_base_url(raw: str) -> tuple[str, str | None]:
    """校验并规范 base URL。拒绝 URL 内嵌账号/查询参数，避免凭据进入日志或错误信息。"""
    if any(char.isspace() for char in raw):
        return "", "不能包含空格或换行"
    try:
        parts = urlsplit(raw)
    except ValueError:
        return "", "需要是合法的 http(s) 地址"
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return "", "需要是合法的 http(s) 地址"
    try:
        _ = parts.port
    except ValueError:
        return "", "端口需要是 1~65535 的数字"
    if parts.username or parts.password:
        return "", "不要把账号或密钥写在 URL 中，请改用 TRACELAB_AI_API_KEY"
    if parts.query or parts.fragment:
        return "", "不支持查询参数或片段，请只填写服务根地址（通常以 /v1 结尾）"
    return raw.rstrip("/"), None


def _parse_float(raw: str, default: float, name: str, *, minimum: float, maximum: float,
                 exclusive_min: bool = False) -> tuple[float, str | None]:
    if not raw:
        return default, None
    try:
        value = float(raw)
    except ValueError:
        return default, f"TRACELAB_AI_{name} 需要是数字"
    too_small = value <= minimum if exclusive_min else value < minimum
    if not math.isfinite(value) or too_small or value > maximum:
        if exclusive_min:
            return default, f"TRACELAB_AI_{name} 需要大于 {minimum:g} 且不超过 {maximum:g}"
        return default, f"TRACELAB_AI_{name} 需要在 {minimum:g} 到 {maximum:g} 之间"
    return value, None


def _parse_int(raw: str, default: int, name: str, *, minimum: int, maximum: int) -> tuple[int, str | None]:
    if not raw:
        return default, None
    try:
        value = int(raw)
    except ValueError:
        return default, f"TRACELAB_AI_{name} 需要是整数"
    if value < minimum or value > maximum:
        return default, f"TRACELAB_AI_{name} 需要在 {minimum} 到 {maximum} 之间"
    return value, None


class AIConfig(BaseModel):
    """一次 AI 调用的完整配置。通过 ``AIConfig.from_env()`` 创建。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    provider: str = DEFAULT_PROVIDER
    api_key: SecretStr | None = Field(default=None, repr=False)
    base_url: str = ""
    model_name: str = ""
    timeout: float = Field(default=DEFAULT_TIMEOUT, gt=0, le=MAX_TIMEOUT)
    # 注意：max_retries 是额外重试次数，总尝试次数 = 1 + max_retries。
    max_retries: int = Field(default=DEFAULT_MAX_RETRIES, ge=0, le=MAX_RETRIES)
    max_tokens: int = Field(default=DEFAULT_MAX_TOKENS, ge=1, le=MAX_TOKENS_LIMIT)
    temperature: float = Field(default=DEFAULT_TEMPERATURE, ge=0, le=MAX_TEMPERATURE)
    missing: tuple[str, ...] = ()
    invalid: tuple[str, ...] = ()

    @property
    def configured(self) -> bool:
        """是否具备发起调用的最小配置。"""
        return self.available

    @property
    def available(self) -> bool:
        return (
            not self.missing
            and not self.invalid
            and self.api_key is not None
            and bool(self.base_url)
            and bool(self.model_name)
        )

    @property
    def issues(self) -> tuple[str, ...]:
        return self.invalid + self.missing

    @property
    def api_endpoint(self) -> str:
        if not self.base_url:
            return ""
        base = self.base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return base + "/chat/completions"

    def get_api_key(self) -> str | None:
        """仅供 HTTP 客户端组装 Authorization 头使用；调用方不得记录返回值。"""
        return self.api_key.get_secret_value() if self.api_key is not None else None

    def availability(self) -> AIAvailability:
        if self.available:
            return AIAvailability(available=True, status="ready", provider=self.provider,
                                  model=self.model_name or None)
        missing = list(self.missing)
        invalid = list(self.invalid)
        if not missing and not invalid:
            # 兼容直接实例化 AIConfig() 的调用方：仍给出明确的缺失原因。
            if self.api_key is None:
                missing.append("TRACELAB_AI_API_KEY 未配置")
            if not self.base_url:
                missing.append("TRACELAB_AI_BASE_URL 未配置")
            if not self.model_name:
                missing.append("TRACELAB_AI_MODEL_NAME 未配置")
        status = "invalid_config" if invalid else "not_configured"
        if invalid:
            reason = "AI 配置无效：" + "；".join(invalid + missing)
        else:
            reason = "AI 模型未配置：" + "；".join(missing)
        return AIAvailability(
            available=False,
            status=status,
            reason=reason,
            provider=self.provider,
            model=self.model_name or None,
            missing=missing,
            invalid=invalid,
        )

    def safe_summary(self) -> dict[str, object]:
        """可安全写入日志/接口的摘要：不含 API Key，也不含可能带凭据的 base URL。"""
        return {
            "provider": self.provider,
            "model_name": self.model_name,
            "available": self.available,
            "timeout": self.timeout,
            "max_retries": self.max_retries,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "api_key_configured": self.api_key is not None,
            "missing": list(self.missing),
            "invalid": list(self.invalid),
        }

    def __repr__(self) -> str:
        return (
            f"AIConfig(provider={self.provider!r}, model_name={self.model_name!r}, "
            f"available={self.available}, timeout={self.timeout!r}, max_retries={self.max_retries!r}, "
            f"max_tokens={self.max_tokens!r}, temperature={self.temperature!r})"
        )

    __str__ = __repr__

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "AIConfig":
        """从环境变量（或传入映射）构建配置；任何缺失/非法值都记录为原因而不抛异常。"""
        source = os.environ if env is None else env
        missing: list[str] = []
        invalid: list[str] = []

        raw_key = _raw(source, "API_KEY")
        raw_provider = _raw(source, "PROVIDER") or DEFAULT_PROVIDER
        canonical = _canonical_provider(raw_provider)
        if canonical is None:
            invalid.append(
                "TRACELAB_AI_PROVIDER 不受支持（可选：" + "/".join(SUPPORTED_PROVIDERS) + "）"
            )
            provider = "unknown"
        else:
            provider = canonical

        raw_base = _raw(source, "BASE_URL")
        preset_base = PROVIDER_PRESETS[canonical].default_base_url if canonical else None
        base_source = raw_base or preset_base or ""
        if not base_source:
            hint = "（openai_compatible 需要显式地址，或指定 openai/deepseek/qwen 预设）"
            missing.append("TRACELAB_AI_BASE_URL 未配置" + hint)
            base_url = ""
        else:
            base_url, base_error = _normalize_base_url(base_source)
            if base_error:
                invalid.append(f"TRACELAB_AI_BASE_URL 无效：{base_error}")
                base_url = ""

        raw_model = _raw(source, "MODEL_NAME")
        if not raw_model:
            missing.append("TRACELAB_AI_MODEL_NAME 未配置")
        if not raw_key:
            missing.append("TRACELAB_AI_API_KEY 未配置")

        timeout, timeout_error = _parse_float(
            _raw(source, "TIMEOUT"), DEFAULT_TIMEOUT, "TIMEOUT",
            minimum=0.0, maximum=MAX_TIMEOUT, exclusive_min=True,
        )
        if timeout_error:
            invalid.append(timeout_error)
        max_retries, retries_error = _parse_int(
            _raw(source, "MAX_RETRIES"), DEFAULT_MAX_RETRIES, "MAX_RETRIES",
            minimum=0, maximum=MAX_RETRIES,
        )
        if retries_error:
            invalid.append(retries_error)
        max_tokens, tokens_error = _parse_int(
            _raw(source, "MAX_TOKENS"), DEFAULT_MAX_TOKENS, "MAX_TOKENS",
            minimum=1, maximum=MAX_TOKENS_LIMIT,
        )
        if tokens_error:
            invalid.append(tokens_error)
        temperature, temperature_error = _parse_float(
            _raw(source, "TEMPERATURE"), DEFAULT_TEMPERATURE, "TEMPERATURE",
            minimum=0.0, maximum=MAX_TEMPERATURE,
        )
        if temperature_error:
            invalid.append(temperature_error)

        return cls(
            provider=provider,
            api_key=SecretStr(raw_key) if raw_key else None,
            base_url=base_url,
            model_name=raw_model,
            timeout=timeout,
            max_retries=max_retries,
            max_tokens=max_tokens,
            temperature=temperature,
            missing=tuple(missing),
            invalid=tuple(invalid),
        )


def load_config(env: Mapping[str, str] | None = None) -> AIConfig:
    """``AIConfig.from_env`` 的函数式别名，便于上层按需加载。"""
    return AIConfig.from_env(env)


__all__ = [
    "ENV_PREFIX",
    "DEFAULT_PROVIDER",
    "DEFAULT_TIMEOUT",
    "DEFAULT_MAX_RETRIES",
    "DEFAULT_MAX_TOKENS",
    "DEFAULT_TEMPERATURE",
    "PROVIDER_PRESETS",
    "SUPPORTED_PROVIDERS",
    "ProviderPreset",
    "AIConfig",
    "load_config",
]
