from __future__ import annotations

import logging
import math
from pathlib import Path
import subprocess
from typing import Callable

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.enums import MatchSource, MatchStatus, SegmentMode, SegmentStatus
from app.db.models import Match, VideoSegment
from app.services.ingestion.downloader import download_video_from_url
from app.services.ingestion.job_tracker import job_tracker

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[float, str], None]


def format_mmss(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    minutes, secs = divmod(total, 60)
    return f"{minutes:02d}:{secs:02d}"


def probe_video_duration(video_path: Path) -> float:
    """Extract total video duration in seconds using ffprobe."""
    cmd = [
        settings.ffprobe_bin,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0 or not result.stdout.strip():
        raise RuntimeError(
            f"ffprobe no pudo leer la duración del video: {result.stderr.strip() or 'salida vacía'}"
        )
    duration = float(result.stdout.strip())
    if duration <= 0:
        raise RuntimeError("La duración del video es inválida (<= 0s).")
    return duration


def compute_segment_ranges(
    duration_seconds: float,
    mode: SegmentMode,
) -> list[tuple[int, str, float, float]]:
    """Compute (segment_number, label, start_sec, end_sec) for the configured mode."""
    if duration_seconds <= 0:
        raise ValueError("duration_seconds debe ser mayor a 0.")

    if mode == SegmentMode.HALVES:
        if duration_seconds < 10.0:
            return [(1, "1.er Tiempo", 0.0, round(duration_seconds, 2))]
        mid = round(duration_seconds / 2.0, 2)
        return [
            (1, "1.er Tiempo", 0.0, mid),
            (2, "2.do Tiempo", mid, round(duration_seconds, 2)),
        ]

    block_seconds = 900.0 if mode == SegmentMode.MIN_15 else 1800.0
    total_blocks = max(1, math.ceil(duration_seconds / block_seconds))
    ranges: list[tuple[int, str, float, float]] = []
    for idx in range(total_blocks):
        start = round(idx * block_seconds, 2)
        end = round(min((idx + 1) * block_seconds, duration_seconds), 2)
        if end - start < 1.0 and ranges:
            # Merge tiny trailing tail (<1s) into previous block
            prev_num, _, prev_start, _ = ranges[-1]
            ranges[-1] = (
                prev_num,
                f"Bloque {prev_num} ({format_mmss(prev_start)} - {format_mmss(end)})",
                prev_start,
                end,
            )
            break
        num = idx + 1
        label = f"Bloque {num} ({format_mmss(start)} - {format_mmss(end)})"
        ranges.append((num, label, start, end))
    return ranges


def generate_lightweight_segments(
    original_path: Path,
    match_id: int,
    mode: SegmentMode,
    duration_seconds: float,
    output_base_dir: Path | None = None,
    progress_cb: ProgressCallback | None = None,
) -> list[dict]:
    """Generate lightweight Gemini-ready MP4 segments while keeping original_path untouched."""
    base_dir = output_base_dir or settings.segments_dir
    match_seg_dir = base_dir / f"match_{match_id}"
    match_seg_dir.mkdir(parents=True, exist_ok=True)

    ranges = compute_segment_ranges(duration_seconds, mode)
    total = len(ranges)
    generated: list[dict] = []

    for idx, (seg_num, label, start_sec, end_sec) in enumerate(ranges):
        seg_duration = max(0.5, end_sec - start_sec)
        seg_path = match_seg_dir / f"segment_{seg_num:02d}.mp4"
        if progress_cb:
            pct = (idx / total) * 100.0
            progress_cb(pct, f"Generando segmento liviano {seg_num}/{total}: {label}...")

        cmd = [
            settings.ffmpeg_bin,
            "-y",
            "-ss",
            f"{start_sec:.3f}",
            "-i",
            str(original_path),
            "-t",
            f"{seg_duration:.3f}",
            "-vf",
            "scale='min(854,iw)':-2",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "28",
            "-r",
            "15",
            "-c:a",
            "aac",
            "-b:a",
            "64k",
            "-movflags",
            "+faststart",
            str(seg_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if result.returncode != 0 or not seg_path.exists():
            raise RuntimeError(
                f"FFmpeg falló al generar el segmento {seg_num}: {result.stderr[-500:]}"
            )

        generated.append(
            {
                "segment_number": seg_num,
                "label": label,
                "start_offset_seconds": start_sec,
                "end_offset_seconds": end_sec,
                "file_path": str(seg_path.resolve()),
            }
        )
        if progress_cb:
            pct = ((idx + 1) / total) * 100.0
            progress_cb(pct, f"Segmento {seg_num}/{total} listo ({label}).")

    return generated


def process_match_ingestion_job(
    match_id: int,
    source: MatchSource,
    url: str | None,
    uploaded_path: Path | None,
    segment_mode: SegmentMode,
    job_id: str,
    session_factory: sessionmaker[Session],
) -> None:
    """Background task: download (if URL), probe duration, generate lightweight segments, update DB."""
    db = session_factory()
    try:
        match = db.get(Match, match_id)
        if not match:
            job_tracker.update(job_id, status="failed", stage="error", error="Partido no encontrado.")
            return

        settings.ensure_storage_dirs()

        if source in (MatchSource.YOUTUBE, MatchSource.DRIVE):
            if not url:
                raise ValueError("Falta la URL de descarga del partido.")
            match.status = MatchStatus.DOWNLOADING.value
            match.status_message = "Descargando video original..."
            db.commit()
            job_tracker.update(
                job_id,
                status="running",
                stage="downloading",
                progress=5.0,
                message="Iniciando descarga del video original...",
            )

            def on_download(pct: float, msg: str) -> None:
                # Download spans 5% -> 55%
                mapped = 5.0 + (pct / 100.0) * 50.0
                job_tracker.update(job_id, status="running", stage="downloading", progress=mapped, message=msg)

            original_path = download_video_from_url(
                url=url,
                source=source,
                output_dir=settings.originals_dir,
                base_name=f"match_{match_id}_original",
                progress_cb=on_download,
            )
            match.original_video_path = str(original_path.resolve())
            db.commit()
        else:
            if not uploaded_path or not uploaded_path.exists():
                raise FileNotFoundError("No se encontró el archivo .mp4 subido.")
            original_path = uploaded_path.resolve()
            match.original_video_path = str(original_path)
            db.commit()
            job_tracker.update(
                job_id,
                status="running",
                stage="probing",
                progress=20.0,
                message="Video subido. Analizando metadatos con ffprobe...",
            )

        job_tracker.update(
            job_id,
            status="running",
            stage="probing",
            progress=58.0,
            message="Leyendo duración del video original...",
        )
        duration = probe_video_duration(original_path)
        match.duration_seconds = duration
        match.status = MatchStatus.SEGMENTING.value
        match.status_message = "Generando segmentos livianos para Gemini..."
        db.commit()

        def on_segment(pct: float, msg: str) -> None:
            # Segmentation spans 60% -> 98%
            mapped = 60.0 + (pct / 100.0) * 38.0
            job_tracker.update(job_id, status="running", stage="segmenting", progress=mapped, message=msg)

        segments_data = generate_lightweight_segments(
            original_path=original_path,
            match_id=match_id,
            mode=segment_mode,
            duration_seconds=duration,
            progress_cb=on_segment,
        )

        # Replace any prior segments cleanly
        for existing in list(match.segments):
            db.delete(existing)
        db.flush()

        for seg in segments_data:
            db.add(
                VideoSegment(
                    match_id=match_id,
                    segment_number=seg["segment_number"],
                    label=seg["label"],
                    start_offset_seconds=seg["start_offset_seconds"],
                    end_offset_seconds=seg["end_offset_seconds"],
                    file_path=seg["file_path"],
                    status=SegmentStatus.PENDING_ANALYSIS.value,
                )
            )

        match.status = MatchStatus.READY.value
        match.status_message = f"Listo para analizar ({len(segments_data)} segmentos generados)."
        db.commit()

        job_tracker.update(
            job_id,
            status="completed",
            stage="done",
            progress=100.0,
            completed_items=len(segments_data),
            total_items=len(segments_data),
            message=match.status_message,
        )
    except Exception as exc:
        logger.exception("Error processing match %s ingestion: %s", match_id, exc)
        match = db.get(Match, match_id)
        if match:
            match.status = MatchStatus.ERROR.value
            match.status_message = str(exc)[:500]
            db.commit()
        job_tracker.update(
            job_id,
            status="failed",
            stage="error",
            message=f"Error en procesamiento: {exc}",
            error=str(exc),
        )
    finally:
        db.close()
