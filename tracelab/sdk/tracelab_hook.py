"""TraceLab 实验捕获钩子（M2）。

初始化一次即可同时接管普通脚本与 Jupyter：

    import tracelab_hook
    tracelab_hook.init(project_id="proj_xxx", server_url="http://127.0.0.1:8000")

上报内容只有异常类型、消息、脱敏后的代码片段和局部变量的形状/类型，
不读取张量数值、表格内容或完整个人路径。后端不可用时只影响上报，
原始异常照常打印，学生的代码不被中断。
"""

from __future__ import annotations

import functools
import inspect
import json
import linecache
import math
import os
import re
import sys
import threading
import time
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_SERVER_URL = "http://127.0.0.1:8000"
MAX_MESSAGE_CHARS = 2000
MAX_SNIPPET_CHARS = 8000
MAX_LOCAL_VARS = 12

# IPython 会往用户命名空间里预置一批名字，若不过滤会先占满 12 个摘要名额
_IPYTHON_INTERNALS = {
    "_", "_ih", "_oh", "_dh", "In", "Out", "get_ipython", "exit", "quit", "open", "display", "_exit_code",
}
_IPYTHON_HISTORY = re.compile(r"_(?:i+|o+|i\d+|o\d+|\d+)$")

_SDK_DIR = Path(__file__).resolve().parent
_lock = threading.Lock()


@dataclass
class _Settings:
    project_id: str = ""
    server_url: str = DEFAULT_SERVER_URL
    device_source: str = "pc"
    timeout: float = 2.0
    context_lines: int = 5
    dry_run: bool = False
    verbose: bool = False


@dataclass
class _Hooks:
    installed: bool = False
    previous_excepthook: Any = None
    ipython_shell: Any = None
    reporting: bool = field(default=False)


_settings = _Settings()
_hooks = _Hooks()


def init(
    project_id: str,
    server_url: str | None = None,
    *,
    device_source: str = "pc",
    timeout: float = 2.0,
    dry_run: bool | None = None,
    verbose: bool | None = None,
) -> None:
    """挂上异常钩子。重复调用只更新配置，不会叠加钩子。"""
    if not project_id:
        raise ValueError("init 需要 project_id，例如 tracelab_hook.init(project_id='proj_01')")

    with _lock:
        _settings.project_id = project_id
        _settings.server_url = (server_url or os.getenv("TRACELAB_SERVER_URL") or DEFAULT_SERVER_URL).rstrip("/")
        _settings.device_source = device_source
        _settings.timeout = float(timeout)
        _settings.dry_run = _env_flag("TRACELAB_DRY_RUN") if dry_run is None else dry_run
        _settings.verbose = _env_flag("TRACELAB_SDK_VERBOSE") if verbose is None else verbose

        if _hooks.installed:
            return
        _hooks.previous_excepthook = sys.excepthook
        sys.excepthook = _handle_uncaught
        _hooks.ipython_shell = _attach_ipython()
        _hooks.installed = True


def shutdown() -> None:
    """恢复原钩子，测试或长驻进程里切换项目时用。"""
    with _lock:
        if _hooks.previous_excepthook is not None:
            sys.excepthook = _hooks.previous_excepthook
        shell = _hooks.ipython_shell
        if shell is not None:
            try:
                shell.set_custom_exc((), None)
            except Exception:
                if _settings.verbose:
                    print("[tracelab] 恢复 IPython 异常钩子失败", file=sys.stderr)
        _hooks.installed = False
        _hooks.previous_excepthook = None
        _hooks.ipython_shell = None


def build_payload(exc_type: type[BaseException], exc_value: BaseException, tb: Any) -> dict[str, Any]:
    """把异常现场压成契约里的四个字段，方便单测直接调用。"""
    frame = _pick_user_frame(tb)
    code_snippet = ""
    locals_summary: dict[str, str] = {}
    if frame is not None:
        code_snippet = _code_context(frame.f_code.co_filename, frame.f_lineno, _settings.context_lines)
        preferred = _names_on_line(frame.f_code.co_filename, frame.f_lineno)
        locals_summary = _summarize_locals(frame, preferred)

    return {
        "project_id": _settings.project_id,
        "error_type": exc_type.__name__,
        "error_message": str(exc_value)[:MAX_MESSAGE_CHARS],
        "code_snippet": code_snippet[:MAX_SNIPPET_CHARS],
        "tensor_summary": locals_summary,
    }


def log_experiment(
    run_name: str,
    hyperparams: dict[str, Any] | None = None,
    metrics: dict[str, Any] | None = None,
    *,
    hypothesis_note: str = "",
    project_id: str | None = None,
) -> bool:
    """手动记一次调参，返回是否送达。"""
    payload = {
        "project_id": project_id or _settings.project_id,
        "run_name": run_name,
        "hyperparams": _json_safe(hyperparams or {}),
        "metrics": _json_safe(metrics or {}),
        "hypothesis_note": hypothesis_note,
        "linked_asset_ids": [],
    }
    return _post("/api/v1/experiments/log", payload)


def track_exp(
    run_name: str | None = None,
    hyperparams: dict[str, Any] | None = None,
    hypothesis_note: str = "",
):
    """装饰一次实验：参数记成超参，返回值是 dict 时记成指标。"""

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            call_params: dict[str, Any] = dict(hyperparams or {})
            try:
                bound = inspect.signature(func).bind_partial(*args, **kwargs)
                bound.apply_defaults()
                for name, value in bound.arguments.items():
                    if name in ("self", "cls"):
                        continue
                    logged = _scalar_or_none(value)
                    if logged is not None:
                        call_params.setdefault(name, logged)
            except (TypeError, ValueError):
                pass

            result = func(*args, **kwargs)
            metrics = result if isinstance(result, dict) else {}
            log_experiment(
                run_name or f"{func.__name__}_{time.strftime('%m%d_%H%M%S')}",
                call_params,
                metrics,
                hypothesis_note=hypothesis_note,
            )
            return result

        return wrapper

    return decorator


def _handle_uncaught(exc_type, exc_value, tb) -> None:
    # 先把原始 traceback 交给上一层钩子打印，保证界面与终端里的报错不变
    previous = _hooks.previous_excepthook
    if previous is not None and previous is not _handle_uncaught:
        previous(exc_type, exc_value, tb)

    if exc_type is KeyboardInterrupt:
        return
    _report(exc_type, exc_value, tb)


def _attach_ipython():
    try:
        from IPython import get_ipython
    except ImportError:
        return None

    shell = get_ipython()
    if shell is None:
        return None

    def handler(shell, exc_type, exc_value, tb, tb_offset=None):
        try:
            shell.showtraceback((exc_type, exc_value, tb), tb_offset=tb_offset)
        finally:
            _report(exc_type, exc_value, tb)
        return None

    shell.set_custom_exc((BaseException,), handler)
    return shell


def _report(exc_type, exc_value, tb) -> None:
    if not _settings.project_id or _hooks.reporting:
        return
    _hooks.reporting = True
    try:
        payload = build_payload(exc_type, exc_value, tb)
        _post("/api/v1/traces/capture", payload)
    except Exception as exc:  # 钩子内部失败只能吞掉，否则会覆盖学生真正关心的异常
        if _settings.verbose:
            print(f"[tracelab] 上报异常失败：{exc.__class__.__name__}: {exc}", file=sys.stderr)
    finally:
        _hooks.reporting = False


def _post(path: str, payload: dict[str, Any]) -> bool:
    if _settings.dry_run:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return True

    try:
        import requests
    except ImportError:
        if _settings.verbose:
            print("[tracelab] 未安装 requests，跳过上报（pip install requests）", file=sys.stderr)
        return False

    url = f"{_settings.server_url}{path}"
    try:
        response = requests.post(url, json=payload, timeout=_settings.timeout)
        if response.status_code >= 400 and _settings.verbose:
            print(f"[tracelab] 上报被拒绝 {response.status_code}: {response.text[:200]}", file=sys.stderr)
        return response.ok
    except requests.exceptions.InvalidJSONError:
        print("[tracelab] 数据无法编码为 JSON，本次未上报，请检查指标格式", file=sys.stderr)
        return False
    except Exception as exc:  # 后端没起、断网、超时都走这里，绝不能抛出去
        if _settings.verbose:
            print(f"[tracelab] 连不上 {url}，原始异常不受影响（{exc.__class__.__name__}）", file=sys.stderr)
        return False


def _pick_user_frame(tb):
    latest = None
    while tb is not None:
        filename = tb.tb_frame.f_code.co_filename
        if _is_user_code(filename):
            latest = tb.tb_frame
        tb = tb.tb_next
    return latest


def _is_user_code(filename: str) -> bool:
    if not filename:
        return False
    if filename.startswith("<"):  # Jupyter 单元、exec 代码块
        return True
    path = Path(filename)
    try:
        # 只排除钩子自身，示例脚本 demo_bug.py 也放在 sdk/ 下，同样需要被捕获
        if path.resolve() == Path(__file__).resolve():
            return False
    except OSError:
        return False
    parts = set(path.parts)
    if {"site-packages", "dist-packages"} & parts:
        return False
    for prefix in (sys.prefix, sys.base_prefix):
        try:
            if path.resolve().is_relative_to(Path(prefix) / "Lib"):
                return False
        except (OSError, ValueError):
            continue
    return True


def _code_context(filename: str, lineno: int, context_lines: int) -> str:
    lines = linecache.getlines(filename)
    if not lines:
        return f"(无法读取 {_display_path(filename)} 第 {lineno} 行源码)"

    start = max(1, lineno - context_lines)
    end = min(len(lines), lineno + context_lines)
    rendered = []
    for number in range(start, end + 1):
        mark = ">>" if number == lineno else "  "
        suffix = "  # <-- Error" if number == lineno else ""
        rendered.append(f"{mark} {number:>4}: {lines[number - 1].rstrip()}{suffix}")
    return "\n".join(rendered)


def _summarize_locals(frame, preferred: list[str] | None = None) -> dict[str, str]:
    preferred = preferred or []
    candidates = {
        name: value
        for name, value in frame.f_locals.items()
        if _is_loggable_name(name)
    }

    # 报错行里出现过的变量优先，避免被同帧里无关的变量挤掉
    ordered = [name for name in preferred if name in candidates]
    chosen = set(ordered)
    ordered.extend(name for name in candidates if name not in chosen)

    summary: dict[str, str] = {}
    for name in ordered:
        described = _describe_value(candidates[name])
        if described:
            summary[name] = described
        if len(summary) >= MAX_LOCAL_VARS:
            break
    return summary


def _is_loggable_name(name: str) -> bool:
    if name.startswith("__") or name in ("self", "cls"):
        return False
    if name in _IPYTHON_INTERNALS:
        return False
    return not _IPYTHON_HISTORY.fullmatch(name)


def _names_on_line(filename: str, lineno: int) -> list[str]:
    lines = linecache.getlines(filename)
    if not lines or lineno < 1 or lineno > len(lines):
        return []

    names: list[str] = []
    for token in re.findall(r"[A-Za-z_]\w*", lines[lineno - 1]):
        if token not in names:
            names.append(token)
    return names


def _describe_value(value: Any) -> str | None:
    if isinstance(value, (types.ModuleType, types.FunctionType)):
        return None

    module = type(value).__module__.split(".")[0]
    shape = getattr(value, "shape", None)

    if module == "torch" and shape is not None:
        return f"Tensor(shape={_shape_text(shape)}, dtype={getattr(value, 'dtype', '?')})"

    if module == "numpy" and shape is not None:
        return f"ndarray(shape={_shape_text(shape)}, dtype={getattr(value, 'dtype', '?')})"

    if module == "pandas" and shape is not None:
        columns = getattr(value, "columns", None)
        if columns is not None:
            names = [str(item) for item in list(columns)[:20]]
            more = f" +{len(columns) - 20} 列" if len(columns) > 20 else ""
            return f"DataFrame(shape={_shape_text(shape)}, columns={names}{more})"
        return f"Series(len={len(value)}, dtype={getattr(value, 'dtype', '?')})"

    if isinstance(value, (list, tuple, set, dict)):
        return f"{type(value).__name__}(len={len(value)})"

    # 标量只记类型，不记值，避免把学号和分数带出去
    return type(value).__name__


def _shape_text(shape) -> str:
    try:
        return "[" + ", ".join(str(item) for item in shape) + "]"
    except TypeError:
        return str(shape)


def _display_path(filename: str) -> str:
    if filename.startswith("<") or not filename:
        return filename
    path = Path(filename)
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except (OSError, ValueError):
        pass
    try:
        return "~/" + path.resolve().relative_to(Path.home()).as_posix()
    except (OSError, ValueError):
        return path.name


def _scalar_or_none(value: Any) -> Any:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str) and len(value) <= 80:
        return value
    return None


def _json_safe(value: Any) -> Any:
    try:
        json.dumps(value, allow_nan=False)
        return value
    except ValueError:
        # 训练发散时保留其他指标和实验记录，不把缺失值当作零。
        def clean(item):
            if isinstance(item, float) and not math.isfinite(item):
                return None
            if isinstance(item, dict):
                return {key: clean(v) for key, v in item.items()}
            if isinstance(item, (list, tuple)):
                return [clean(v) for v in item]
            return item

        try:
            normalized = clean(value)
            json.dumps(normalized, allow_nan=False)
        except (TypeError, ValueError, RecursionError):
            return {key: str(item)[:120] for key, item in dict(value).items()}
        print("[tracelab] 实验参数或指标含 NaN/Infinity，已用 null 表示，其他字段保留", file=sys.stderr)
        return normalized
    except TypeError:
        return {key: str(item)[:120] for key, item in dict(value).items()}


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in ("1", "true", "yes", "on")


def configure(**kwargs: Any) -> None:
    """已初始化后热改服务器地址或项目，不改动钩子。"""
    if "project_id" in kwargs:
        _settings.project_id = kwargs["project_id"]
    if "server_url" in kwargs:
        _settings.server_url = str(kwargs["server_url"]).rstrip("/")
