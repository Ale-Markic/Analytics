from __future__ import annotations

import logging
from pathlib import Path
import subprocess

from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.models import Match, MatchEvent
from app.services.ingestion.job_tracker import job_tracker

logger = logging.getLogger(__name__)


def compute_clip_window(
    start_sec: float,
    end_sec: float,
    video_duration: float | None = None,
    target_duration: float = 5.0,
) -> tuple[float, float]:
    """Compute a high-quality ~5 second clip window (clip_start, clip_duration)."""
    raw_span = max(0.0, end_sec - start_sec)
    if raw_span >= target_duration:
        clip_start = max(0.0, start_sec - 1.0)
        clip_duration = min(raw_span + 2.0, 12.0)
    else:
        center = start_sec + (raw_span / 2.0)
        clip_start = max(0.0, center - (target_duration / 2.0))
        clip_duration = target_duration

    if video_duration is not None and video_duration > 0:
        if clip_start >= video_duration:
            clip_start = max(0.0, video_duration - target_duration)
        remaining = max(0.5, video_duration - clip_start)
        clip_duration = min(clip_duration, remaining)

    return round(clip_start, 3), round(max(0.5, clip_duration), 3)


def cut_single_clip(
    original_video: Path,
    clip_output: Path,
    clip_start: float,
    clip_duration: float,
) -> Path:
    """Cut a single high-quality MP4 clip with FFmpeg from original_video."""
    clip_output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        settings.ffmpeg_bin,
        "-y",
        "-ss",
        f"{clip_start:.3f}",
        "-i",
        str(original_video),
        "-t",
        f"{clip_duration:.3f}",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-movflags",
        "+faststart",
        str(clip_output),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if result.returncode != 0 or not clip_output.exists():
        raise RuntimeError(f"FFmpeg falló al recortar clip: {result.stderr[-400:]}")
    return clip_output.resolve()


def generate_clips_for_segment_job(
    match_id: int,
    segment_id: int,
    event_ids: list[int],
    job_id: str,
    session_factory: sessionmaker[Session],
) -> None:
    """Background job: cut ~5s high-quality clips for each imported event."""
    db = session_factory()
    total = len(event_ids)
    try:
        match = db.get(Match, match_id)
        if not match:
            job_tracker.update(job_id, status="failed", stage="error", error="Partido no encontrado.")
            return

        if total == 0:
            job_tracker.update(
                job_id,
                status="completed",
                stage="done",
                progress=100.0,
                completed_items=0,
                total_items=0,
                message="Sin eventos para recortar.",
            )
            return

        original_path = Path(match.original_video_path) if match.original_video_path else None
        if not original_path or not original_path.exists():
            job_tracker.update(
                job_id,
                status="completed",
                stage="done",
                progress=100.0,
                completed_items=0,
                total_items=total,
                message=(
                    "Eventos importados sin video original en disco: "
                    "se omitió el recorte automático de clips."
                ),
            )
            return

        clips_dir = settings.clips_dir / f"match_{match_id}"
        clips_dir.mkdir(parents=True, exist_ok=True)

        job_tracker.update(
            job_id,
            status="running",
            stage="clipping",
            progress=2.0,
            completed_items=0,
            total_items=total,
            message=f"Recortando {total} clips en alta calidad...",
        )

        completed = 0
        failed = 0
        for idx, event_id in enumerate(event_ids, start=1):
            event = db.get(MatchEvent, event_id)
            if not event:
                continue

            clip_start, clip_dur = compute_clip_window(
                start_sec=event.timestamp_start,
                end_sec=event.timestamp_end,
                video_duration=match.duration_seconds,
                target_duration=settings.clip_target_duration_seconds,
            )
            clip_output = clips_dir / f"event_{event.id}.mp4"
            try:
                resolved_clip = cut_single_clip(original_path, clip_output, clip_start, clip_dur)
                event.clip_path = str(resolved_clip)
                db.commit()
                completed += 1
            except Exception as exc:
                failed += 1
                logger.warning("Failed cutting clip for event %s: %s", event.id, exc)

            pct = (idx / total) * 100.0
            job_tracker.update(
                job_id,
                status="running",
                stage="clipping",
                progress=pct,
                completed_items=completed,
                total_items=total,
                message=f"Recortados {completed}/{total} clips...",
            )

        summary_msg = f"Recorte finalizado: {completed}/{total} clips listos."
        if failed:
            summary_msg = f"{summary_msg} ({failed} con error)."

        job_tracker.update(
            job_id,
            status="completed",
            stage="done",
            progress=100.0,
            completed_items=completed,
            total_items=total,
            message=summary_msg,
        )
    except Exception as exc:
        logger.exception("Clip generation job %s failed: %s", job_id, exc)
        job_tracker.update(
            job_id,
            status="failed",
            stage="error",
            message=f"Error al recortar clips: {exc}",
            error=str(exc),
        )
    finally:
        db.close()
