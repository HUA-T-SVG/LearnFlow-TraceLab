"""M6.1 AI 配置与客户端自动化测试。

运行：在 tracelab/backend 下执行
    .venv\\Scripts\\python.exe tests\\test_ai_client.py

全部模型调用使用 FakeTransport/模拟 urllib，不访问真实 API，不消耗额度。
"""

from __future__ import annotations

import io
import json
import os
import sys
import time
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

from pydantic import BaseModel, Field

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.services.ai import (  # noqa: E402
    AIAuthenticationError,
    AIClient,
    AIConfig,
    AIConfigurationError,
    AICredentialEchoError,
    AIHTTPResponse,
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
    UrllibHTTPTransport,
    ai_availability,
    generate_json,
    generate_text,
)
from app.services.ai.config import (  # noqa: E402
    DEFAULT_MAX_RETRIES,
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    DEFAULT_TIMEOUT,
    PROVIDER_PRESETS,
)

TEST_KEY = "sk-test-super-secret-key-9f3a"
TEST_MODEL = "test-model"


def env(**overrides: object) -> dict[str, str]:
    data = {
        "TRACELAB_AI_PROVIDER": "openai_compatible",
        "TRACELAB_AI_BASE_URL": "http://127.0.0.1:9999/v1",
        "TRACELAB_AI_API_KEY": TEST_KEY,
        "TRACELAB_AI_MODEL_NAME": TEST_MODEL,
        "TRACELAB_AI_TIMEOUT": "5",
        "TRACELAB_AI_MAX_RETRIES": "2",
        "TRACELAB_AI_MAX_TOKENS": "256",
        "TRACELAB_AI_TEMPERATURE": "0.3",
    }
    for key, value in overrides.items():
        data[key] = str(value)
    return data


class Prediction(BaseModel):
    acc: float = Field(ge=0, le=1)
    label: str


class ScoreSchema(BaseModel):
    score: float


class ItemScore(BaseModel):
    score: float


class NestedScores(BaseModel):
    items: list[ItemScore]


class NestedItem(BaseModel):
    score: float


class NestedBox(BaseModel):
    item: NestedItem


def chat_response(
    content: str,
    *,
    usage: dict[str, object] | None = None,
    model: str = "upstream-model",
    finish: str = "stop",
    request_id: str = "req-body-1",
    header_request_id: str | None = "req-header-1",
    extra: dict[str, object] | None = None,
) -> AIHTTPResponse:
    body: dict[str, object] = {
        "id": request_id,
        "model": model,
        "choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": finish}],
    }
    if usage is not None:
        body["usage"] = usage
    if extra:
        body.update(extra)
    headers = {"Content-Type": "application/json"}
    if header_request_id:
        headers["x-request-id"] = header_request_id
    return AIHTTPResponse(200, json.dumps(body), headers)


class FakeTransport:
    def __init__(self, outcomes: list[object]) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[dict[str, object]] = []

    def post_json(self, url, *, headers, payload, timeout):  # noqa: ANN001
        self.calls.append({
            "url": url,
            "headers": dict(headers),
            "payload": json.loads(json.dumps(payload)),
            "timeout": timeout,
        })
        if not self.outcomes:
            raise AssertionError("FakeTransport 未准备足够的模拟响应")
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


async def no_sleep(_: float) -> None:
    return None


class SleepRecorder:
    def __init__(self) -> None:
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


def make_client(outcomes: list[object], *, sleep=None, **overrides: object):
    config = AIConfig.from_env(env(**overrides))
    transport = FakeTransport(outcomes)
    recorder = sleep or SleepRecorder()
    return AIClient(config, transport=transport, sleep=recorder), transport, recorder


# --------------------------------------------------------------------------- 配置
class ConfigTests(unittest.TestCase):
    def test_empty_env_is_unavailable_without_raising(self):
        config = AIConfig.from_env({})
        availability = config.availability()
        self.assertFalse(config.available)
        self.assertFalse(config.configured)
        self.assertEqual(availability.status, "not_configured")
        self.assertFalse(availability.available)
        self.assertIn("TRACELAB_AI_API_KEY", availability.reason or "")
        self.assertTrue(any("API_KEY" in item for item in availability.missing))
        self.assertEqual(ai_availability(config).status, "not_configured")

    def test_defaults_and_openai_preset(self):
        config = AIConfig.from_env({
            "TRACELAB_AI_PROVIDER": "openai",
            "TRACELAB_AI_API_KEY": TEST_KEY,
            "TRACELAB_AI_MODEL_NAME": TEST_MODEL,
        })
        self.assertTrue(config.available)
        self.assertEqual(config.base_url, PROVIDER_PRESETS["openai"].default_base_url)
        self.assertEqual(config.api_endpoint, "https://api.openai.com/v1/chat/completions")
        self.assertEqual(config.timeout, DEFAULT_TIMEOUT)
        self.assertEqual(config.max_retries, DEFAULT_MAX_RETRIES)
        self.assertEqual(config.max_tokens, DEFAULT_MAX_TOKENS)
        self.assertEqual(config.temperature, DEFAULT_TEMPERATURE)
        self.assertEqual(config.availability().status, "ready")

    def test_all_numeric_fields_are_read(self):
        config = AIConfig.from_env(env(
            TRACELAB_AI_TIMEOUT="12.5", TRACELAB_AI_MAX_RETRIES="3",
            TRACELAB_AI_MAX_TOKENS="2048", TRACELAB_AI_TEMPERATURE="0.7",
        ))
        self.assertTrue(config.available)
        self.assertEqual(config.timeout, 12.5)
        self.assertEqual(config.max_retries, 3)
        self.assertEqual(config.max_tokens, 2048)
        self.assertEqual(config.temperature, 0.7)
        self.assertEqual(config.api_endpoint, "http://127.0.0.1:9999/v1/chat/completions")

    def test_deepseek_and_qwen_presets_and_aliases(self):
        deepseek = AIConfig.from_env({
            "TRACELAB_AI_PROVIDER": "deepseek", "TRACELAB_AI_API_KEY": TEST_KEY,
            "TRACELAB_AI_MODEL_NAME": "deepseek-chat",
        })
        self.assertTrue(deepseek.available)
        self.assertEqual(deepseek.base_url, "https://api.deepseek.com/v1")
        for alias in ("qwen", "tongyi", "dashscope"):
            qwen = AIConfig.from_env({
                "TRACELAB_AI_PROVIDER": alias, "TRACELAB_AI_API_KEY": TEST_KEY,
                "TRACELAB_AI_MODEL_NAME": "qwen-plus",
            })
            self.assertTrue(qwen.available, alias)
            self.assertEqual(qwen.provider, "qwen")
            self.assertEqual(qwen.base_url, "https://dashscope.aliyuncs.com/compatible-mode/v1")
        overridden = AIConfig.from_env({
            "TRACELAB_AI_PROVIDER": "deepseek", "TRACELAB_AI_BASE_URL": "https://proxy.example/v1",
            "TRACELAB_AI_API_KEY": TEST_KEY, "TRACELAB_AI_MODEL_NAME": "deepseek-chat",
        })
        self.assertEqual(overridden.base_url, "https://proxy.example/v1")

    def test_openai_compatible_requires_explicit_base_url(self):
        config = AIConfig.from_env({
            "TRACELAB_AI_PROVIDER": "openai_compatible",
            "TRACELAB_AI_API_KEY": TEST_KEY,
            "TRACELAB_AI_MODEL_NAME": TEST_MODEL,
        })
        self.assertFalse(config.available)
        self.assertEqual(config.availability().status, "not_configured")
        self.assertTrue(any("BASE_URL" in item for item in config.missing))

    def test_base_url_normalization_and_full_endpoint(self):
        config = AIConfig.from_env(env(TRACELAB_AI_BASE_URL="https://example.com/v1/"))
        self.assertEqual(config.base_url, "https://example.com/v1")
        self.assertEqual(config.api_endpoint, "https://example.com/v1/chat/completions")
        full = AIConfig.from_env(env(TRACELAB_AI_BASE_URL="https://example.com/v1/chat/completions"))
        self.assertEqual(full.api_endpoint, "https://example.com/v1/chat/completions")
        alias = AIConfig.from_env(env(TRACELAB_AI_PROVIDER="openai-compatible"))
        self.assertEqual(alias.provider, "openai_compatible")
        self.assertTrue(alias.available)

    def test_invalid_values_mark_config_invalid_but_do_not_raise(self):
        config = AIConfig.from_env(env(
            TRACELAB_AI_TIMEOUT="abc",
            TRACELAB_AI_MAX_RETRIES="99",
            TRACELAB_AI_MAX_TOKENS="0",
            TRACELAB_AI_TEMPERATURE="3",
        ))
        self.assertFalse(config.available)
        availability = config.availability()
        self.assertEqual(availability.status, "invalid_config")
        self.assertFalse(availability.available)
        self.assertEqual(config.timeout, DEFAULT_TIMEOUT)
        self.assertEqual(config.max_retries, DEFAULT_MAX_RETRIES)
        self.assertEqual(config.max_tokens, DEFAULT_MAX_TOKENS)
        self.assertEqual(config.temperature, DEFAULT_TEMPERATURE)
        self.assertEqual(len(config.invalid), 4)
        self.assertNotIn("abc", availability.reason or "")

    def test_unknown_provider_and_bad_url_are_invalid(self):
        provider = AIConfig.from_env(env(TRACELAB_AI_PROVIDER="not-a-provider"))
        self.assertFalse(provider.available)
        self.assertEqual(provider.availability().status, "invalid_config")
        self.assertTrue(any("PROVIDER" in item for item in provider.invalid))
        for bad_url in ("ftp://example.com/v1", "example.com/v1", "https://user:pass@example.com/v1",
                        "https://example.com/v1?key=value", "https://example.com:abc/v1",
                        "https://exa mple.com/v1"):
            config = AIConfig.from_env(env(TRACELAB_AI_BASE_URL=bad_url))
            self.assertFalse(config.available, bad_url)
            self.assertEqual(config.availability().status, "invalid_config", bad_url)
            self.assertTrue(any("BASE_URL" in item for item in config.invalid))
            self.assertNotIn("pass", " ".join(config.invalid))

    def test_api_key_never_appears_in_repr_str_summary_or_availability(self):
        config = AIConfig.from_env(env())
        self.assertTrue(config.available)
        surfaces = [
            repr(config), str(config), json.dumps(config.safe_summary(), ensure_ascii=False),
            config.availability().model_dump_json(),
            json.dumps(config.model_dump(mode="json"), ensure_ascii=False),
            repr(config.api_key), str(config.api_key),
        ]
        for surface in surfaces:
            self.assertNotIn(TEST_KEY, surface)
        self.assertTrue(config.safe_summary()["api_key_configured"])
        self.assertNotIn("base_url", config.safe_summary())
        self.assertEqual(config.get_api_key(), TEST_KEY)

    def test_environment_mapping_is_not_mutated_and_load_config_alias(self):
        source = env()
        snapshot = dict(source)
        config = AIConfig.from_env(source)
        self.assertEqual(source, snapshot)
        self.assertEqual(config.model_name, TEST_MODEL)
        from app.services.ai.config import load_config
        self.assertTrue(load_config(source).available)

    def test_missing_key_only(self):
        config = AIConfig.from_env(env(TRACELAB_AI_API_KEY=""))
        self.assertFalse(config.available)
        self.assertEqual(config.availability().status, "not_configured")
        self.assertTrue(any("API_KEY" in item for item in config.missing))

    def test_direct_constructor_still_returns_clear_unavailable_reason(self):
        config = AIConfig()
        availability = config.availability()
        self.assertFalse(availability.available)
        self.assertEqual(availability.status, "not_configured")
        self.assertTrue(availability.missing)
        self.assertIn("API_KEY", availability.reason or "")


# --------------------------------------------------------------------------- 客户端
class ClientTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._ready = True

    async def test_unconfigured_client_reports_unavailable_and_does_not_call_transport(self):
        transport = FakeTransport([])
        client = AIClient(AIConfig.from_env({}), transport=transport, sleep=no_sleep)
        self.assertEqual(client.availability().status, "not_configured")
        with self.assertRaises(AIModelUnavailableError) as ctx:
            await client.generate_text("hello")
        self.assertEqual(ctx.exception.code, "ai_not_configured")
        self.assertEqual(ctx.exception.attempts, 0)
        self.assertEqual(transport.calls, [])
        with self.assertRaises(AIModelUnavailableError):
            await client.generate_json("hello", Prediction)

    async def test_invalid_config_raises_configuration_error_without_transport(self):
        transport = FakeTransport([])
        client = AIClient(AIConfig.from_env(env(TRACELAB_AI_TIMEOUT="abc")), transport=transport, sleep=no_sleep)
        with self.assertRaises(AIConfigurationError) as ctx:
            await client.generate_text("hello")
        self.assertEqual(ctx.exception.code, "ai_config_invalid")
        self.assertEqual(transport.calls, [])
        self.assertIn("TIMEOUT", ctx.exception.message)

    async def test_text_success_metadata_and_request_payload(self):
        usage = {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18}
        client, transport, _ = make_client([chat_response("你好，世界", usage=usage, finish="stop")])
        result = await client.generate_text("解释矩阵乘法", system="你是助教")
        self.assertEqual(result.content, "你好，世界")
        self.assertEqual(result.text, "你好，世界")
        self.assertEqual(result.metadata.provider, "openai_compatible")
        self.assertEqual(result.metadata.model, "upstream-model")
        self.assertEqual(result.metadata.requested_model, TEST_MODEL)
        self.assertEqual(result.metadata.attempts, 1)
        self.assertEqual(result.metadata.prompt_tokens, 11)
        self.assertEqual(result.metadata.completion_tokens, 7)
        self.assertEqual(result.metadata.total_tokens, 18)
        self.assertEqual(result.metadata.finish_reason, "stop")
        self.assertEqual(result.metadata.request_id, "req-header-1")
        self.assertGreaterEqual(result.metadata.latency_ms, 0)
        self.assertNotIn(TEST_KEY, result.model_dump_json())

        call = transport.calls[0]
        self.assertEqual(call["url"], "http://127.0.0.1:9999/v1/chat/completions")
        self.assertEqual(call["timeout"], 5.0)
        self.assertEqual(call["headers"]["Authorization"], f"Bearer {TEST_KEY}")
        self.assertEqual(call["headers"]["Content-Type"], "application/json")
        self.assertEqual(call["payload"]["model"], TEST_MODEL)
        self.assertEqual(call["payload"]["messages"], [
            {"role": "system", "content": "你是助教"},
            {"role": "user", "content": "解释矩阵乘法"},
        ])
        self.assertNotIn("response_format", call["payload"])
        self.assertEqual(call["payload"]["temperature"], 0.3)
        self.assertEqual(call["payload"]["max_tokens"], 256)
        self.assertNotIn(TEST_KEY, json.dumps(call["payload"], ensure_ascii=False))

    async def test_message_list_overrides_and_metadata_fallbacks(self):
        client, transport, _ = make_client([
            chat_response("ok", usage=None, model="", header_request_id=None, request_id="body-id"),
        ])
        result = await client.generate_text(
            [{"role": "user", "content": "第一问"}, {"role": "assistant", "content": "回答"}, {"role": "user", "content": "第二问"}],
            temperature=0, max_tokens=16,
        )
        call = transport.calls[0]
        self.assertEqual([m["role"] for m in call["payload"]["messages"]], ["user", "assistant", "user"])
        self.assertEqual(call["payload"]["temperature"], 0.0)
        self.assertEqual(call["payload"]["max_tokens"], 16)
        self.assertEqual(result.metadata.model, TEST_MODEL)
        self.assertEqual(result.metadata.request_id, "body-id")
        self.assertIsNone(result.metadata.prompt_tokens)
        self.assertIsNone(result.metadata.completion_tokens)
        self.assertIsNone(result.metadata.total_tokens)

    async def test_json_success_validates_with_pydantic(self):
        client, transport, _ = make_client([
            chat_response('{"acc": 0.91, "label": "good"}'),
        ])
        result = await client.generate_json("返回准确率", Prediction)
        self.assertIsInstance(result.content, Prediction)
        self.assertEqual(result.content.acc, 0.91)
        self.assertEqual(result.content.label, "good")
        self.assertEqual(result.text, '{"acc": 0.91, "label": "good"}')
        self.assertEqual(transport.calls[0]["payload"]["response_format"], {"type": "json_object"})
        self.assertNotIn(TEST_KEY, result.model_dump_json())

    async def test_json_mode_can_be_disabled_or_customized(self):
        client, transport, _ = make_client([
            chat_response('{"acc": 0.5, "label": "x"}'),
            chat_response('{"acc": 0.6, "label": "y"}'),
        ])
        await client.generate_json("hi", Prediction, json_mode=False)
        self.assertNotIn("response_format", transport.calls[0]["payload"])
        custom = {"type": "json_schema", "json_schema": {"name": "Prediction"}}
        await client.generate_json("hi", Prediction, response_format=custom)
        self.assertEqual(transport.calls[1]["payload"]["response_format"], custom)

    async def test_invalid_json_output_is_not_retried(self):
        client, transport, sleep = make_client([chat_response("不是 JSON {"), chat_response("never")])
        with self.assertRaises(AIJSONFormatError) as ctx:
            await client.generate_json("hi", Prediction)
        exc = ctx.exception
        self.assertEqual(exc.code, "ai_json_format")
        self.assertEqual(exc.attempts, 1)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])
        self.assertNotIn("不是 JSON", str(exc))
        self.assertNotIn(TEST_KEY, str(exc))

    async def test_empty_json_content_is_json_format_error(self):
        client, transport, sleep = make_client([chat_response("  "), chat_response("never")])
        with self.assertRaises(AIJSONFormatError) as ctx:
            await client.generate_json("hi", Prediction)
        self.assertEqual(ctx.exception.code, "ai_json_format")
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])

    async def test_empty_text_content_is_response_format_error(self):
        client, transport, sleep = make_client([chat_response("   "), chat_response("never")])
        with self.assertRaises(AIResponseFormatError):
            await client.generate_text("hi")
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])

    async def test_output_validation_failure_is_not_retried_and_does_not_echo_input(self):
        client, transport, sleep = make_client([
            chat_response(f'{{"acc": "bad-{TEST_KEY}", "label": "x"}}'),
            chat_response('{"acc": 0.1, "label": "never"}'),
        ])
        with self.assertRaises(AIOutputValidationError) as ctx:
            await client.generate_json("hi", Prediction)
        exc = ctx.exception
        self.assertEqual(exc.code, "ai_output_validation")
        self.assertEqual(exc.attempts, 1)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])
        self.assertTrue(exc.errors)
        self.assertNotIn(TEST_KEY, json.dumps(exc.to_dict(), ensure_ascii=False))
        self.assertNotIn(TEST_KEY, str(exc))

    async def test_response_format_errors_are_classified_without_retry(self):
        bad_bodies = [
            AIHTTPResponse(200, "not json at all", {}),
            AIHTTPResponse(200, "", {}),
            AIHTTPResponse(200, json.dumps({"id": "x"}), {}),
            AIHTTPResponse(200, json.dumps({"choices": []}), {}),
            AIHTTPResponse(200, json.dumps({"choices": [{"message": {"content": None}}]}), {}),
            AIHTTPResponse(200, json.dumps(["not", "object"]), {}),
        ]
        for body in bad_bodies:
            with self.subTest(body=body.body):
                client, transport, sleep = make_client([body])
                with self.assertRaises(AIResponseFormatError):
                    await client.generate_text("hi")
                self.assertEqual(len(transport.calls), 1)
                self.assertEqual(sleep.calls, [])

    async def test_authentication_failure_is_not_retried_and_key_is_redacted(self):
        body = json.dumps({"error": {"message": f"Incorrect API key provided: {TEST_KEY}"}})
        for status in (401, 403):
            with self.subTest(status=status):
                client, transport, sleep = make_client(
                    [AIHTTPResponse(status, body, {"x-request-id": "auth-req"})],
                    TRACELAB_AI_MAX_RETRIES="4",
                )
                with self.assertLogs("app.services.ai", level="DEBUG") as logs:
                    with self.assertRaises(AIAuthenticationError) as ctx:
                        await client.generate_text("hi")
                exc = ctx.exception
                self.assertEqual(exc.code, "ai_auth_failed")
                self.assertEqual(exc.attempts, 1)
                self.assertEqual(exc.status_code, status)
                self.assertEqual(len(transport.calls), 1)
                self.assertEqual(sleep.calls, [])
                self.assertIsNone(exc.detail)
                for surface in (str(exc), repr(exc), json.dumps(exc.to_dict(), ensure_ascii=False),
                                "\n".join(logs.output)):
                    self.assertNotIn(TEST_KEY, surface)

    async def test_rate_limit_retries_and_honors_retry_after(self):
        client, transport, sleep = make_client([
            AIHTTPResponse(429, "rate limited", {"Retry-After": "1.5"}),
            chat_response("ok"),
        ])
        result = await client.generate_text("hi")
        self.assertEqual(result.content, "ok")
        self.assertEqual(result.metadata.attempts, 2)
        self.assertEqual(len(transport.calls), 2)
        self.assertEqual(sleep.calls, [1.5])

    async def test_rate_limit_exhausted_carries_retry_after(self):
        client, transport, sleep = make_client([
            AIHTTPResponse(429, "rate", {"Retry-After": "0.5"}),
            AIHTTPResponse(429, "rate", {"Retry-After": "0.5"}),
            AIHTTPResponse(429, "rate", {"Retry-After": "0.5"}),
        ])
        with self.assertRaises(AIRateLimitError) as ctx:
            await client.generate_text("hi")
        self.assertEqual(ctx.exception.attempts, 3)
        self.assertEqual(ctx.exception.retry_after, 0.5)
        self.assertEqual(len(transport.calls), 3)
        # Retry-After 只保证不小于该值；两次重试在 0.5s 基础上按退避增长。
        self.assertEqual(sleep.calls, [0.5, 1.0])

    async def test_retry_after_is_capped_for_long_waits(self):
        client, _, sleep = make_client([
            AIHTTPResponse(429, "rate", {"Retry-After": "3600"}),
            chat_response("ok"),
        ])
        await client.generate_text("hi")
        self.assertEqual(sleep.calls, [10.0])

    async def test_server_error_retry_then_success(self):
        client, transport, sleep = make_client([
            AIHTTPResponse(500, "server boom"),
            AIHTTPResponse(503, "unavailable"),
            chat_response("ok"),
        ])
        result = await client.generate_text("hi")
        self.assertEqual(result.content, "ok")
        self.assertEqual(result.metadata.attempts, 3)
        self.assertEqual(len(transport.calls), 3)
        self.assertEqual(sleep.calls, [0.5, 1.0])

    async def test_server_error_exhausted_and_key_in_body_redacted(self):
        body = f"internal error; echoed {TEST_KEY}"
        client, transport, sleep = make_client([
            AIHTTPResponse(500, body), AIHTTPResponse(502, body), AIHTTPResponse(503, body),
        ])
        with self.assertLogs("app.services.ai", level="DEBUG") as logs:
            with self.assertRaises(AIServerError) as ctx:
                await client.generate_text("hi")
        exc = ctx.exception
        self.assertEqual(exc.attempts, 3)
        self.assertEqual(exc.code, "ai_server_error")
        self.assertEqual(len(transport.calls), 3)
        self.assertEqual(sleep.calls, [0.5, 1.0])
        self.assertIsNotNone(exc.detail)
        self.assertIn("[REDACTED]", exc.detail or "")
        for surface in (str(exc), repr(exc), json.dumps(exc.to_dict(), ensure_ascii=False),
                        "\n".join(logs.output)):
            self.assertNotIn(TEST_KEY, surface)

    async def test_other_4xx_is_not_retried(self):
        for status in (400, 404, 422):
            with self.subTest(status=status):
                client, transport, sleep = make_client([AIHTTPResponse(status, f"bad {status}")])
                with self.assertRaises(AIRequestError) as ctx:
                    await client.generate_text("hi")
                self.assertEqual(ctx.exception.status_code, status)
                self.assertEqual(ctx.exception.attempts, 1)
                self.assertEqual(len(transport.calls), 1)
                self.assertEqual(sleep.calls, [])

    async def test_http_408_is_timeout_and_retryable(self):
        client, transport, sleep = make_client([
            AIHTTPResponse(408, "timeout"),
            chat_response("ok"),
        ])
        result = await client.generate_text("hi")
        self.assertEqual(result.content, "ok")
        self.assertEqual(result.metadata.attempts, 2)
        self.assertEqual(len(transport.calls), 2)
        self.assertEqual(len(sleep.calls), 1)

    async def test_network_error_and_timeout_retries(self):
        client, transport, sleep = make_client([
            ConnectionError("connect failed"), TimeoutError("read timed out"), chat_response("ok"),
        ])
        result = await client.generate_text("hi")
        self.assertEqual(result.content, "ok")
        self.assertEqual(result.metadata.attempts, 3)
        self.assertEqual(len(transport.calls), 3)
        self.assertEqual(sleep.calls, [0.5, 1.0])

    async def test_final_network_and_timeout_errors(self):
        for outcome, error_type, code in [
            (ConnectionError("down"), AINetworkError, "ai_network_error"),
            (TimeoutError("slow"), AITimeoutError, "ai_timeout"),
        ]:
            with self.subTest(outcome=outcome):
                client, transport, sleep = make_client([outcome, outcome, outcome])
                with self.assertRaises(error_type) as ctx:
                    await client.generate_text("hi")
                self.assertEqual(ctx.exception.code, code)
                self.assertEqual(ctx.exception.attempts, 3)
                self.assertEqual(len(transport.calls), 3)
                self.assertEqual(len(sleep.calls), 2)
                self.assertNotIn(TEST_KEY, str(ctx.exception))

    async def test_max_retries_zero_attempts_once(self):
        client, transport, sleep = make_client([AIHTTPResponse(500, "err")], TRACELAB_AI_MAX_RETRIES="0")
        with self.assertRaises(AIServerError) as ctx:
            await client.generate_text("hi")
        self.assertEqual(ctx.exception.attempts, 1)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])

    async def test_unexpected_transport_exception_is_wrapped_without_retry(self):
        client, transport, sleep = make_client([RuntimeError("boom")])
        with self.assertRaises(AIUnexpectedError) as ctx:
            await client.generate_text("hi")
        self.assertEqual(ctx.exception.code, "ai_unexpected")
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])

    async def test_actual_wall_clock_timeout(self):
        class SlowTransport:
            calls = 0

            def post_json(self, url, *, headers, payload, timeout):  # noqa: ANN001
                SlowTransport.calls += 1
                time.sleep(0.5)
                return chat_response("too late")

        config = AIConfig.from_env(env(TRACELAB_AI_TIMEOUT="0.1", TRACELAB_AI_MAX_RETRIES="0"))
        client = AIClient(config, transport=SlowTransport(), sleep=no_sleep)
        started = time.perf_counter()
        with self.assertRaises(AITimeoutError) as ctx:
            await client.generate_text("hi")
        elapsed = time.perf_counter() - started
        self.assertEqual(ctx.exception.code, "ai_timeout")
        self.assertEqual(SlowTransport.calls, 1)
        self.assertLess(elapsed, 0.45)

    async def test_invalid_inputs_fail_before_transport(self):
        cases = [
            ("empty string", lambda: client_call("")),
            ("empty list", lambda: client_call([])),
            ("bad role", lambda: client_call([{"role": "tool", "content": "x"}])),
            ("empty content", lambda: client_call([{"role": "user", "content": ""}])),
            ("bad message type", lambda: client_call(123)),
            ("bad temperature", lambda: client_call("hi", temperature=3)),
            ("bad max_tokens", lambda: client_call("hi", max_tokens=0)),
            ("bad format", lambda: client_call("hi", response_format="json")),
        ]
        for name, action in cases:
            with self.subTest(name=name):
                transport = FakeTransport([])
                client = AIClient(AIConfig.from_env(env()), transport=transport, sleep=no_sleep)
                async def client_call(messages, **kwargs):
                    return await client.generate_text(messages, **kwargs)
                with self.assertRaises(AIInvalidRequestError) as ctx:
                    await action()
                self.assertEqual(ctx.exception.attempts, 0)
                self.assertEqual(transport.calls, [])
        transport = FakeTransport([])
        client = AIClient(AIConfig.from_env(env()), transport=transport, sleep=no_sleep)
        with self.assertRaises(AIInvalidRequestError) as ctx:
            await client.generate_json("hi", dict)
        self.assertEqual(ctx.exception.attempts, 0)
        with self.assertRaises(AIInvalidRequestError) as ctx:
            await client.complete("hi", response_model=dict)
        self.assertEqual(ctx.exception.attempts, 0)
        self.assertEqual(transport.calls, [])

    async def test_usage_malformed_does_not_fabricate_tokens(self):
        body = chat_response("ok")
        data = json.loads(body.body)
        data["usage"] = {"prompt_tokens": "5", "completion_tokens": True, "total_tokens": -1}
        malformed = AIHTTPResponse(200, json.dumps(data), body.headers)
        client, _, _ = make_client([malformed])
        result = await client.generate_text("hi")
        self.assertIsNone(result.metadata.prompt_tokens)
        self.assertIsNone(result.metadata.completion_tokens)
        self.assertIsNone(result.metadata.total_tokens)

    async def test_complete_unified_entry_for_text_and_json(self):
        client, transport, _ = make_client([
            chat_response("plain"),
            chat_response('{"acc": 0.7, "label": "z"}'),
        ])
        text_result = await client.complete("hi")
        self.assertEqual(text_result.content, "plain")
        json_result = await client.complete("hi", response_model=Prediction)
        self.assertIsInstance(json_result.content, Prediction)
        self.assertEqual(json_result.content.label, "z")

    async def test_module_level_entries(self):
        config = AIConfig.from_env(env())
        transport = FakeTransport([
            chat_response("module text"),
            chat_response('{"acc": 0.8, "label": "m"}'),
        ])
        text_result = await generate_text("hi", config=config, transport=transport, sleep=no_sleep)
        self.assertEqual(text_result.content, "module text")
        json_result = await generate_json("hi", Prediction, config=config, transport=transport, sleep=no_sleep)
        self.assertEqual(json_result.content.label, "m")
        self.assertEqual(len(transport.calls), 2)

    async def test_logs_never_contain_key_or_payload_text(self):
        prompt_text = "SECRET-PROMPT-CONTENT-123"
        client, _, _ = make_client([
            AIHTTPResponse(500, f"server {TEST_KEY}"),
            chat_response("ok"),
        ])
        with self.assertLogs("app.services.ai", level="DEBUG") as logs:
            await client.generate_text(prompt_text)
        joined = "\n".join(logs.output)
        self.assertNotIn(TEST_KEY, joined)
        self.assertNotIn(prompt_text, joined)
        self.assertIn("status=500", joined)
        self.assertIn("status=200", joined)
        self.assertIn("latency_ms=", joined)
        self.assertIn("attempts=2", joined)


class CredentialEchoTests(unittest.IsolatedAsyncioTestCase):
    """复审问题 1：上游在正文、元数据、字段名或合法结构化值中回显 Key 时必须安全拒绝。"""

    def assert_no_secret(self, exc: Exception, secret: str = TEST_KEY) -> None:
        for surface in (str(exc), repr(exc), json.dumps(exc.to_dict(), ensure_ascii=False)):
            self.assertNotIn(secret, surface)

    async def test_duplicate_fields_rejected_before_values_can_be_overwritten(self):
        for raw, schema in (
            ('{"score":"' + TEST_KEY + '","score":0.8}', ScoreSchema),
            ('{"score":NaN,"score":0.8}', ScoreSchema),
            ('{"score":0.7,"score":0.8}', ScoreSchema),
            (r'{"items":[{"score":0.4,"\u0073core":0.8}]}', NestedScores),
            ('{"' + TEST_KEY + '":0,"' + TEST_KEY + '":1}', ScoreSchema),
        ):
            with self.subTest(schema=schema.__name__):
                client, transport, sleep = make_client([chat_response(raw)])
                with self.assertLogs("app.services.ai", level="DEBUG") as logs:
                    with self.assertRaises(AIJSONFormatError) as ctx:
                        await client.generate_json("test", schema)
                self.assert_no_secret(ctx.exception)
                self.assertNotIn(TEST_KEY, "\n".join(logs.output))
                self.assertEqual(len(transport.calls), 1)
                self.assertFalse(sleep.calls)

    async def test_duplicate_envelope_rejected_in_text_mode(self):
        body = '{"choices":[],"choices":[{"message":{"content":"ok"}}]}'
        client, _, _ = make_client([AIHTTPResponse(200, body)])
        with self.assertRaises(AIResponseFormatError):
            await client.generate_text("test")

    async def test_same_key_in_distinct_objects_is_valid(self):
        raw = '{"items":[{"score":0.2},{"score":0.8}]}'
        client, _, _ = make_client([chat_response(raw)])
        result = await client.generate_json("test", NestedScores)
        self.assertEqual([item.score for item in result.content.items], [0.2, 0.8])
        self.assertEqual(result.text, raw)

    async def test_text_content_echo_is_rejected_without_retry(self):
        client, transport, sleep = make_client([
            chat_response(f"echo {TEST_KEY}"), chat_response("never"),
        ])
        with self.assertLogs("app.services.ai", level="DEBUG") as logs:
            with self.assertRaises(AICredentialEchoError) as ctx:
                await client.generate_text("hi")
        exc = ctx.exception
        self.assertEqual(exc.code, "ai_credential_echo")
        self.assertFalse(exc.retryable)
        self.assertEqual(exc.attempts, 1)
        self.assertEqual(exc.status_code, 200)
        self.assertIsNone(exc.detail)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])
        self.assert_no_secret(exc)
        self.assertNotIn(TEST_KEY, "\n".join(logs.output))

    async def test_metadata_model_id_header_finish_and_extra_echo_are_rejected(self):
        responses = [
            ("model", chat_response("ok", model=TEST_KEY)),
            ("body id", chat_response("ok", request_id=TEST_KEY)),
            ("x-request-id header", chat_response("ok", header_request_id=TEST_KEY)),
            ("finish_reason", chat_response("ok", finish=TEST_KEY)),
            ("top-level extra", chat_response("ok", extra={"system_fingerprint": TEST_KEY})),
        ]
        for name, response in responses:
            with self.subTest(name=name):
                client, transport, sleep = make_client([response, chat_response("never")])
                with self.assertLogs("app.services.ai", level="DEBUG") as logs:
                    with self.assertRaises(AICredentialEchoError) as ctx:
                        await client.generate_text("hi")
                self.assertEqual(ctx.exception.status_code, 200)
                self.assertEqual(len(transport.calls), 1)
                self.assertEqual(sleep.calls, [])
                self.assert_no_secret(ctx.exception)
                self.assertNotIn(TEST_KEY, "\n".join(logs.output))

    async def test_structured_extra_field_name_echo_is_rejected_before_validation(self):
        content = json.dumps({"score": 0.5, TEST_KEY: 0})
        client, transport, sleep = make_client([chat_response(content), chat_response('{"score": 0.1}')])
        with self.assertLogs("app.services.ai", level="DEBUG") as logs:
            with self.assertRaises(AICredentialEchoError) as ctx:
                await client.generate_json("hi", ScoreSchema)
        self.assertEqual(ctx.exception.code, "ai_credential_echo")
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])
        self.assert_no_secret(ctx.exception)
        self.assertNotIn(TEST_KEY, "\n".join(logs.output))

    async def test_unknown_extra_field_value_echo_is_rejected(self):
        content = json.dumps({"score": 0.5, "note": f"echo {TEST_KEY}"})
        client, transport, sleep = make_client([chat_response(content)])
        with self.assertRaises(AICredentialEchoError) as ctx:
            await client.generate_json("hi", ScoreSchema)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])
        self.assert_no_secret(ctx.exception)

    async def test_valid_structured_value_echo_is_rejected_after_validation(self):
        content = json.dumps({"acc": 0.9, "label": f"echo {TEST_KEY}"})
        client, transport, sleep = make_client([chat_response(content)])
        with self.assertLogs("app.services.ai", level="DEBUG") as logs:
            with self.assertRaises(AICredentialEchoError) as ctx:
                await client.generate_json("hi", Prediction)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])
        self.assert_no_secret(ctx.exception)
        self.assertNotIn(TEST_KEY, "\n".join(logs.output))

    async def test_nested_ignored_extra_value_echo_is_rejected_after_validation(self):
        content = json.dumps({"item": {"score": 0.9, "note": f"echo {TEST_KEY}"}})
        client, transport, sleep = make_client([chat_response(content)])
        with self.assertRaises(AICredentialEchoError) as ctx:
            await client.generate_json("hi", NestedBox)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])
        self.assert_no_secret(ctx.exception)

    async def test_url_encoded_key_echo_is_rejected(self):
        special_key = "sk-test/with+special=key"
        encoded = quote(special_key, safe="")
        config = AIConfig.from_env(env(TRACELAB_AI_API_KEY=special_key))
        transport = FakeTransport([chat_response(f"echo {encoded}")])
        client = AIClient(config, transport=transport, sleep=SleepRecorder())
        with self.assertRaises(AICredentialEchoError) as ctx:
            await client.generate_text("hi")
        self.assert_no_secret(ctx.exception, special_key)
        self.assertEqual(len(transport.calls), 1)

    async def test_known_invalid_field_value_keeps_validation_error_without_echo(self):
        # 既有兼容行为：已知字段的非法值回显走结构校验；校验详情只保留 loc/type/msg，不携带输入。
        content = json.dumps({"acc": f"bad-{TEST_KEY}", "label": "x"})
        client, transport, sleep = make_client([chat_response(content)])
        with self.assertRaises(AIOutputValidationError) as ctx:
            await client.generate_json("hi", Prediction)
        exc = ctx.exception
        self.assertEqual(exc.attempts, 1)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])
        self.assert_no_secret(exc)
        for item in exc.errors:
            self.assertNotIn("input", item)
            self.assertEqual(set(item), {"loc", "type", "msg"})


class NonFiniteOutputTests(unittest.IsolatedAsyncioTestCase):
    """复审问题 5：结构化输出中的 NaN、±Infinity、指数溢出与嵌套非有限值必须被拒绝。"""

    async def assert_rejected(self, content: str, schema, expected_locs: list[str]) -> None:
        client, transport, sleep = make_client([chat_response(content), chat_response('{"score": 0.1}')])
        with self.assertLogs("app.services.ai", level="DEBUG") as logs:
            with self.assertRaises(AIOutputValidationError) as ctx:
                await client.generate_json("hi", schema)
        exc = ctx.exception
        self.assertEqual(exc.code, "ai_output_validation")
        self.assertEqual(exc.attempts, 1)
        self.assertEqual(exc.status_code, 200)
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(sleep.calls, [])
        self.assertTrue(exc.errors)
        self.assertEqual([item["loc"] for item in exc.errors], expected_locs)
        for item in exc.errors:
            self.assertEqual(set(item), {"loc", "type", "msg"})
            self.assertNotIn("input", item)
        self.assertNotIn(content, str(exc))
        self.assertNotIn(content, json.dumps(exc.to_dict(), ensure_ascii=False))
        self.assertNotIn(TEST_KEY, str(exc))
        self.assertNotIn(content, "\n".join(logs.output))

    async def test_nan_infinity_and_overflow_are_rejected(self):
        for content in (
            '{"score": NaN}',
            '{"score": Infinity}',
            '{"score": -Infinity}',
            '{"score": 1e400}',
            '{"score": -1e400}',
        ):
            with self.subTest(content=content):
                await self.assert_rejected(content, ScoreSchema, ["score"])

    async def test_nested_nonfinite_is_rejected_with_path(self):
        await self.assert_rejected(
            '{"items": [{"score": 0.9}, {"score": NaN}]}', NestedScores, ["items.1.score"],
        )

    async def test_string_coerced_nonfinite_is_rejected_after_validation(self):
        for content in (
            '{"score": "NaN"}',
            '{"score": "Infinity"}',
            '{"score": "-inf"}',
            '{"score": "1e400"}',
        ):
            with self.subTest(content=content):
                await self.assert_rejected(content, ScoreSchema, ["score"])

    async def test_nonfinite_in_extra_field_is_rejected(self):
        await self.assert_rejected('{"score": 0.5, "extra": NaN}', ScoreSchema, ["extra"])

    async def test_huge_integer_overflow_is_rejected(self):
        content = '{"score": ' + "9" * 400 + "}"
        await self.assert_rejected(content, ScoreSchema, ["score"])

    async def test_finite_nested_values_pass(self):
        client, transport, _ = make_client([
            chat_response('{"items": [{"score": 0.9}, {"score": 1.0}]}'),
        ])
        result = await client.generate_json("hi", NestedScores)
        self.assertEqual(result.content.items[0].score, 0.9)
        self.assertEqual(result.content.items[1].score, 1.0)
        self.assertEqual(len(transport.calls), 1)

    async def test_text_mode_nan_like_text_is_not_structured_validation(self):
        client, _, _ = make_client([chat_response("NaN")])
        result = await client.generate_text("hi")
        self.assertEqual(result.content, "NaN")


# --------------------------------------------------------------------------- urllib 传输
class _FakeUrlResponse:
    def __init__(self, status=200, body=b'{"ok": true}', headers=None):
        self.status = status
        self._body = body
        self.headers = headers or {"Content-Type": "application/json", "X-Request-Id": "rid-1"}

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class UrllibTransportTests(unittest.TestCase):
    def test_success_request_shape_and_response(self):
        transport = UrllibHTTPTransport()
        fake = _FakeUrlResponse()
        with patch("urllib.request.urlopen", return_value=fake) as mocked:
            response = transport.post_json(
                "http://127.0.0.1:9999/v1/chat/completions",
                headers={"Authorization": f"Bearer {TEST_KEY}", "Content-Type": "application/json"},
                payload={"model": TEST_MODEL, "messages": [{"role": "user", "content": "hi"}]},
                timeout=3.5,
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("x-request-id"), "rid-1")
        request = mocked.call_args.args[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:9999/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), f"Bearer {TEST_KEY}")
        self.assertEqual(mocked.call_args.kwargs["timeout"], 3.5)
        self.assertEqual(json.loads(request.data.decode("utf-8"))["model"], TEST_MODEL)

    def test_http_error_is_returned_as_response_for_classification(self):
        transport = UrllibHTTPTransport()
        error = urllib.error.HTTPError(
            "http://127.0.0.1:9999/v1/chat/completions", 429, "Too Many Requests",
            {"Retry-After": "2"}, io.BytesIO(b"rate"),
        )
        with patch("urllib.request.urlopen", side_effect=error):
            response = transport.post_json(
                "http://127.0.0.1:9999/v1/chat/completions",
                headers={"Authorization": f"Bearer {TEST_KEY}"}, payload={}, timeout=1,
            )
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.body, b"rate")
        self.assertEqual(response.headers.get("retry-after"), "2")

    def test_network_and_timeout_are_mapped_without_secret_or_url(self):
        transport = UrllibHTTPTransport()
        for reason, expected in ((TimeoutError("timed out"), TimeoutError), (ConnectionRefusedError("refused"), ConnectionError)):
            with self.subTest(reason=reason):
                with patch("urllib.request.urlopen", side_effect=urllib.error.URLError(reason)):
                    with self.assertRaises(expected) as ctx:
                        transport.post_json(
                            "http://127.0.0.1:9999/v1/chat/completions",
                            headers={"Authorization": f"Bearer {TEST_KEY}"}, payload={}, timeout=1,
                        )
                self.assertNotIn(TEST_KEY, str(ctx.exception))
                self.assertNotIn("http://", str(ctx.exception))


# --------------------------------------------------------------------------- M1-M5 兼容
class M1M5CompatibilityTests(unittest.TestCase):
    def test_fastapi_routes_still_include_m1_to_m5_and_no_ai_routes(self):
        from app.main import app

        def walk(routes):
            for route in routes:
                path = getattr(route, "path", None)
                if path:
                    yield path
                included = getattr(route, "original_router", None)
                if included is not None:
                    yield from walk(included.routes)

        paths = set(app.openapi()["paths"])
        all_paths = set(walk(app.routes))
        expected = {
            "/api/v1/health",
            "/api/v1/projects",
            "/api/v1/projects/{project_id}",
            "/api/v1/assets/upload",
            "/api/v1/projects/{project_id}/assets",
            "/api/v1/traces/capture",
            "/api/v1/projects/{project_id}/traces",
            "/api/v1/traces/{trace_id}",
            "/api/v1/traces/{trace_id}/resolve",
            "/api/v1/experiments/log",
            "/api/v1/projects/{project_id}/experiments",
            "/api/v1/projects/{project_id}/workbench",
            "/api/v1/projects/{project_id}/records/{record_id}/evidence/{asset_id}",
            "/api/v1/projects/{project_id}/report",
        }
        self.assertTrue(expected.issubset(paths), sorted(expected - paths))
        self.assertIn("/ws/{project_id}", all_paths)
        self.assertFalse(any("ai" in path.lower() and path.startswith("/api/") for path in paths), paths)
        self.assertEqual(app.title, "TraceLab API")

    def test_database_tables_include_image_recognition_receipts(self):
        from app.database import Base
        from app import models  # noqa: F401

        self.assertEqual(set(Base.metadata.tables), {
            "image_recognitions", "audio_transcriptions",
            "projects", "study_assets", "pending_upload_cleanup", "upload_receipts",
            "error_traces", "experiment_logs", "evidence_marks", "review_challenges", "telemetry_logs",
        })

    def test_existing_modules_and_ai_package_import_cleanly_without_env(self):
        with patch.dict(os.environ, {}, clear=False):
            for key in list(os.environ):
                if key.startswith("TRACELAB_AI_"):
                    os.environ.pop(key, None)
            from app import config, database, errors, schemas, serializers  # noqa: F401
            from app.routers import assets, experiments, projects, traces, workbench, ws  # noqa: F401
            from app.services import cleanup, report_gen, uploads  # noqa: F401
            from app.services.ai import AIConfig as ImportedAIConfig
            self.assertEqual(ImportedAIConfig.from_env({}).availability().status, "not_configured")


if __name__ == "__main__":
    unittest.main(verbosity=2)
