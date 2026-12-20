from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from app.core.enums import MatchSource

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[float, str], None]


def detect_url_source(url: str) -> MatchSource:
    """Detect whether a URL belongs to Google Drive or YouTube."""
    host = (urlparse(url).netloc or "").lower()
    if "drive.google.com" in host or "docs.google.com" in host:
        return MatchSource.DRIVE
    return MatchSource.YOUTUBE


def download_video_from_url(
    url: str,
    source: MatchSource,
    output_dir: Path,
    base_name: str,
    progress_cb: ProgressCallback | None = None,
) -> Path:
    """Download video in good quality from YouTube or Google Drive into output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    target_mp4 = output_dir / f"{base_name}.mp4"

    if source == MatchSource.DRIVE:
        return _download_from_google_drive(url, target_mp4, progress_cb)
    return _download_with_yt_dlp(url, output_dir, base_name, progress_cb)


def _download_from_google_drive(
    url: str,
    target_mp4: Path,
    progress_cb: ProgressCallback | None = None,
) -> Path:
    if progress_cb:
        progress_cb(8.0, "Descargando video desde Google Drive...")

    try:
        import gdown  # type: ignore

        downloaded = gdown.download(url=url, output=str(target_mp4), quiet=True, fuzzy=True)
        if downloaded and Path(downloaded).exists() and Path(downloaded).stat().st_size > 0:
            if progress_cb:
                progress_cb(100.0, "Descarga desde Google Drive completada.")
            return Path(downloaded).resolve()
    except Exception as exc:
        logger.warning("gdown failed for %s (%s); falling back to yt-dlp", url, exc)

    if progress_cb:
        progress_cb(15.0, "Reintentando descarga de Drive con yt-dlp...")
    return _download_with_yt_dlp(url, target_mp4.parent, target_mp4.stem, progress_cb)


def _download_with_yt_dlp(
    url: str,
    output_dir: Path,
    base_name: str,
    progress_cb: ProgressCallback | None = None,
) -> Path:
    import yt_dlp  # type: ignore

    final_path: Path | None = None

    def hook(data: dict) -> None:
        nonlocal final_path
        status = data.get("status")
        if status == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            downloaded = data.get("downloaded_bytes") or 0
            pct = (downloaded / total * 100.0) if total else 20.0
            speed = data.get("_speed_str") or ""
            eta = data.get("_eta_str") or ""
            msg = f"Descargando video ({pct:.0f}%)"
            if speed or eta:
                msg = f"{msg} · {speed.strip()} {f'ETA {eta.strip()}' if eta else ''}".strip()
            if progress_cb:
                progress_cb(min(98.0, pct), msg)
        elif status == "finished":
            filename = data.get("filename")
            if filename:
                final_path = Path(filename)
            if progress_cb:
                progress_cb(99.0, "Finalizando y uniendo pistas de audio/video...")

    outtmpl = str(output_dir / f"{base_name}.%(ext)s")
    ydl_opts = {
        "format": (
            "bestvideo[ext=mp4][height<=1080]+bestaudio[ext=m4a]/"
            "best[ext=mp4][height<=1080]/best[ext=mp4]/best"
        ),
        "merge_output_format": "mp4",
        "outtmpl": outtmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [hook],
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if info and "requested_downloads" in info and info["requested_downloads"]:
            fp = info["requested_downloads"][0].get("filepath")
            if fp:
                final_path = Path(fp)

    expected_mp4 = output_dir / f"{base_name}.mp4"
    if expected_mp4.exists():
        if progress_cb:
            progress_cb(100.0, "Descarga completada.")
        return expected_mp4.resolve()

    if final_path and final_path.exists():
        if progress_cb:
            progress_cb(100.0, "Descarga completada.")
        return final_path.resolve()

    candidates = sorted(output_dir.glob(f"{base_name}.*"), key=lambda p: p.stat().st_mtime, reverse=True)
    if candidates:
        if progress_cb:
            progress_cb(100.0, "Descarga completada.")
        return candidates[0].resolve()

    raise RuntimeError("yt-dlp finalizó sin generar un archivo de video válido.")
