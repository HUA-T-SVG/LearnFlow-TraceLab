import hashlib
import tempfile
from pathlib import Path

from fastapi import UploadFile

from .. import config
from ..errors import FILE_TOO_LARGE, UNSUPPORTED_MEDIA, ApiError

# 素材类型决定允许的媒体类别，前端只会用前两种，后两种留给 M7
ASSET_KINDS = {
    "blackboard_photo": "image",
    "handwriting": "image",
    "slide_page": "image",
    "audio_clip": "audio",
}
DEVICE_SOURCES = {"phone", "tablet", "pc"}

_MIME_SUFFIX = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
    "image/heif": ".heif",
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
    "audio/aac": ".aac",
    "audio/3gpp": ".3gp",
    "audio/amr": ".amr",
}

_IMAGE_SUFFIX = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
_AUDIO_SUFFIX = {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".aac", ".3gp", ".amr", ".mp4"}


def check_asset_meta(asset_type: str, device_source: str) -> None:
    if device_source not in DEVICE_SOURCES:
        raise ApiError(
            f"device_source 只能是 {'/'.join(sorted(DEVICE_SOURCES))}，收到 {device_source}"
        )
    if asset_type not in ASSET_KINDS:
        raise ApiError(f"asset_type 只能是 {'/'.join(sorted(ASSET_KINDS))}，收到 {asset_type}")


def _suffix_for(upload: UploadFile, expected_kind: str) -> str:
    filename = upload.filename or ""
    by_name = Path(filename).suffix.lower()
    by_mime = _MIME_SUFFIX.get((upload.content_type or "").lower(), "")

    suffix = by_name if by_name else by_mime
    if not suffix:
        raise ApiError("无法识别文件类型，请上传带扩展名的图片或音频", code=UNSUPPORTED_MEDIA, status_code=415)

    allowed = _IMAGE_SUFFIX if expected_kind == "image" else _AUDIO_SUFFIX
    if suffix not in allowed:
        raise ApiError(
            f"{expected_kind == 'image' and '图片' or '音频'}类型不接受 {suffix} 文件",
            code=UNSUPPORTED_MEDIA,
            status_code=415,
        )
    # 浏览器偶尔给 application/octet-stream，这时以扩展名为准
    if upload.content_type and upload.content_type != "application/octet-stream":
        mime_kind = "image" if upload.content_type.startswith("image/") else (
            "audio" if upload.content_type.startswith("audio/") else "other"
        )
        if mime_kind not in (expected_kind, "other"):
            raise ApiError(
                f"文件内容类型 {upload.content_type} 与素材类型不匹配",
                code=UNSUPPORTED_MEDIA,
                status_code=415,
            )
    return suffix


def stage_upload(upload: UploadFile, expected_kind: str) -> tuple[Path, str, "hashlib._Hash"]:
    suffix = _suffix_for(upload, expected_kind)
    digest = hashlib.sha256()
    staged = tempfile.NamedTemporaryFile(dir=config.DATA_DIR, prefix="upload-", suffix=".tmp", delete=False)
    dest = Path(staged.name)
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    written = 0

    try:
        with staged as out:
            while chunk := upload.file.read(1024 * 1024):
                written += len(chunk)
                if written > limit:
                    raise ApiError(
                        f"文件超过 {config.MAX_UPLOAD_MB} MB 上限，请压缩后再传",
                        code=FILE_TOO_LARGE,
                        status_code=413,
                    )
                digest.update(chunk)
                out.write(chunk)
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    finally:
        upload.file.close()

    if written == 0:
        dest.unlink(missing_ok=True)
        raise ApiError("上传的文件是空的，请重新选择")

    return dest, suffix, digest
