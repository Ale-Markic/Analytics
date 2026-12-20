from __future__ import annotations

import shutil
from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "ffmpeg_available": shutil.which(settings.ffmpeg_bin) is not None,
        "ffprobe_available": shutil.which(settings.ffprobe_bin) is not None,
        "yt_dlp_available": shutil.which("yt-dlp") is not None,
        "storage_dir": str(settings.storage_dir),
    }
