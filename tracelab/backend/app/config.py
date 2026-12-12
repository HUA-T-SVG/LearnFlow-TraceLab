import os
from pathlib import Path

# backend/ 根目录，data、uploads 默认都落在它下面，整目录可以直接打包迁移
BACKEND_DIR = Path(__file__).resolve().parent.parent


def _path_from_env(name: str, fallback: Path) -> Path:
    raw = os.getenv(name, "").strip()
    return Path(raw).expanduser().resolve() if raw else fallback


DATA_DIR = _path_from_env("TRACELAB_DATA_DIR", BACKEND_DIR / "data")
UPLOAD_DIR = DATA_DIR / "uploads"
DB_FILE = _path_from_env("TRACELAB_DB_PATH", DATA_DIR / "tracelab.db")

# 允许整条连接串覆盖，换 PostgreSQL 时只改环境变量
DATABASE_URL = os.getenv("TRACELAB_DATABASE_URL", "").strip() or f"sqlite:///{DB_FILE.as_posix()}"

MAX_UPLOAD_MB = int(os.getenv("TRACELAB_MAX_UPLOAD_MB", "25"))

# 知序开发服务器默认 5173，preview 用 4173
_DEFAULT_ORIGINS = "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173,http://localhost:4173"
CORS_ORIGINS = [
    item.strip()
    for item in os.getenv("TRACELAB_CORS_ORIGINS", _DEFAULT_ORIGINS).split(",")
    if item.strip()
]
