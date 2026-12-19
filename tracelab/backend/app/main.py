import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import text

from . import config
from .database import init_db, SessionLocal
from .errors import register_error_handlers
from .models import StudyAsset
from .services import asr
from .services.cleanup import cleanup_loop
from .routers import assets, experiments, projects, traces, workbench, ws
from .serializers import envelope

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

API_VERSION = "0.1.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    worker = asyncio.create_task(cleanup_loop())
    try:
        yield
    finally:
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker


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

for router in (projects.router, assets.router, traces.router, experiments.router, workbench.router, ws.router):
    app.include_router(router)

@app.api_route("/static/uploads/{project_id}/{filename}", methods=["GET", "HEAD"], include_in_schema=False)
def uploaded_file(project_id: str, filename: str, playback: str | None = None):
    # 被占用的文件可能尚未物理删除，只有仍在库中的素材可以下载。
    with SessionLocal() as db:
        asset = db.get(StudyAsset, Path(filename).stem)
        if not asset or asset.project_id != project_id or asset.file_path != f"uploads/{project_id}/{filename}":
            raise HTTPException(status_code=404)
        path = (config.DATA_DIR / asset.file_path).resolve()
        audio = asset.asset_type == "audio_clip"
    if not path.is_relative_to(config.UPLOAD_DIR.resolve()) or not path.is_file():
        raise HTTPException(status_code=404)
    if playback is not None:
        if playback != "wav" or not audio or path.suffix.lower() != ".aac":
            raise HTTPException(status_code=404)
        try:
            path = asr.playback_wav(path)
        except asr.RecognitionError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        except FileNotFoundError:
            raise HTTPException(status_code=404) from None
        except OSError:
            raise HTTPException(status_code=503, detail="无法生成回听副本，请检查存储空间") from None
        # 解码期间可能已删除项目。缓存文件本身不作为可访问凭证。
        with SessionLocal() as db:
            current = db.get(StudyAsset, Path(filename).stem)
            if not current or current.project_id != project_id or current.file_path != asset.file_path:
                raise HTTPException(status_code=404)
        return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "private, no-store"})
    return FileResponse(path)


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
