import logging
import sqlite3

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

logger = logging.getLogger("tracelab.api")

# code 沿用 API_SPEC 的约定：0 成功，其余为业务错误码
PARAM_INVALID = 40001
PROJECT_NOT_FOUND = 40401
RESOURCE_NOT_FOUND = 40402
UNSUPPORTED_MEDIA = 41501
FILE_TOO_LARGE = 41301
INTERNAL_ERROR = 50000


class ApiError(Exception):
    def __init__(self, message: str, code: int = PARAM_INVALID, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


_FIELD_HINTS = {
    "missing": "缺少必填字段",
    "string_too_short": "内容太短",
    "string_too_long": "内容过长",
    "int_parsing": "需要是整数",
    "float_parsing": "需要是数字",
    "dict_type": "需要是 JSON 对象",
    "list_type": "需要是数组",
}


def _describe_validation_error(error: dict) -> str:
    location = [str(part) for part in error.get("loc", []) if part not in ("body", "query", "path")]
    field = ".".join(location) or "请求体"
    hint = _FIELD_HINTS.get(error.get("type", ""), error.get("msg", "格式不正确"))
    return f"{field} {hint}"


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(OperationalError)
    async def _database_error(request: Request, exc: OperationalError) -> JSONResponse:
        if isinstance(exc.orig, sqlite3.Error) and (getattr(exc.orig, "sqlite_errorcode", 0) or 0) & 255 in (
            sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED
        ):
            return JSONResponse(status_code=503, headers={"Retry-After": "2"},
                                content={"code": 50301, "message": "数据库繁忙，请稍后重试", "data": None})
        return await _unhandled(request, exc)

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "data": None},
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [_describe_validation_error(item) for item in exc.errors()]
        message = "请求参数不合法：" + "；".join(dict.fromkeys(details))
        return JSONResponse(
            status_code=400,
            content={"code": PARAM_INVALID, "message": message, "data": None},
        )

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("请求处理失败", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={"code": INTERNAL_ERROR, "message": "服务内部错误，请查看后端日志", "data": None},
        )
