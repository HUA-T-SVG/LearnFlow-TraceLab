import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from . import config
from .database import init_db, SessionLocal
from .errors import register_error_handlers
from .routers import assets, experiments, projects, traces
from .serializers import envelope

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

API_VERSION = "0.1.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="TraceLab API",
    version=API_VERSION,
    description="知序 × TraceLab 的实验采集后端：项目、素材、异常与实验日志（M1）。",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

register_error_handlers(app)

for router in (projects.router, assets.router, traces.router, experiments.router):
    app.include_router(router)

# 仅公开上传的素材，数据库和数据目录中的其他文件必须留在静态服务之外。
config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static/uploads", StaticFiles(directory=str(config.UPLOAD_DIR)), name="uploads")


@app.get("/", include_in_schema=False)
def index():
    return {"name": "TraceLab API", "version": API_VERSION, "docs": "/docs", "api": "/api/v1"}


@app.get("/api/v1/health", tags=["meta"])
def health():
    db_state = "ok"
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception as exc:  # 健康检查要把原因带给调用方，不能只说失败
        db_state = f"error: {exc.__class__.__name__}"

    return envelope(
        {
            "status": "ok" if db_state == "ok" else "degraded",
            "db": db_state,
            "version": API_VERSION,
            "max_upload_mb": config.MAX_UPLOAD_MB,
        }
    )
