from __future__ import annotations

import logging
from pathlib import Path
import shutil

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.enums import (
    ConfidenceLevel,
    MatchSource,
    MatchStatus,
    SegmentMode,
    SegmentStatus,
    TeamSide,
)
from app.db.models import Match, MatchEvent, Team, VideoSegment
from app.db.session import get_db
from app.schemas.match import (
    JobProgressOut,
    MatchCreateResponse,
    MatchOut,
    MatchUrlCreate,
    TeamOut,
)
from app.services.ingestion.downloader import detect_url_source
from app.services.ingestion.folder_opener import StoragePathSecurityError, validate_storage_path
from app.services.ingestion.job_tracker import job_tracker
from app.services.ingestion.video_processor import process_match_ingestion_job

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/matches", tags=["matches"])


def _serialize_match(match: Match, db: Session) -> MatchOut:
    segments = (
        db.query(VideoSegment)
        .filter(VideoSegment.match_id == match.id)
        .all()
    )
    imported_segments = sum(1 for s in segments if s.status == SegmentStatus.IMPORTED.value)
    event_count = db.query(MatchEvent).filter(MatchEvent.match_id == match.id).count()
    low_conf = (
        db.query(MatchEvent)
        .filter(
            MatchEvent.match_id == match.id,
            MatchEvent.confidence == ConfidenceLevel.LOW.value,
            MatchEvent.verified_by_human.is_(False),
        )
        .count()
    )
    active_job_state = job_tracker.get_latest_for_match(match.id)
    return MatchOut(
        id=match.id,
        title=match.title,
        source=match.source,
        source_url=match.source_url,
        original_video_path=match.original_video_path,
        duration_seconds=match.duration_seconds,
        segment_mode=match.segment_mode,
        status=match.status,
        status_message=match.status_message,
        match_date=match.match_date,
        created_at=match.created_at,
        teams=[TeamOut.model_validate(t) for t in match.teams],
        segment_count=len(segments),
        imported_segment_count=imported_segments,
        event_count=event_count,
        low_confidence_count=low_conf,
        active_job=JobProgressOut(**active_job_state.to_dict()) if active_job_state else None,
    )


def _session_factory_from_db(db: Session) -> sessionmaker[Session]:
    return sessionmaker(autocommit=False, autoflush=False, bind=db.get_bind(), class_=Session)


@router.get("", response_model=list[MatchOut])
def list_matches(db: Session = Depends(get_db)) -> list[MatchOut]:
    matches = db.query(Match).order_by(Match.created_at.desc()).all()
    return [_serialize_match(m, db) for m in matches]


@router.get("/{match_id}", response_model=MatchOut)
def get_match(match_id: int, db: Session = Depends(get_db)) -> MatchOut:
    match = db.get(Match, match_id)
    if not match:
        raise HTTPException(status_code=404, detail="Partido no encontrado.")
    return _serialize_match(match, db)


@router.get("/{match_id}/progress", response_model=JobProgressOut | None)
def get_match_progress(match_id: int, db: Session = Depends(get_db)) -> JobProgressOut | None:
    match = db.get(Match, match_id)
    if not match:
        raise HTTPException(status_code=404, detail="Partido no encontrado.")
    state = job_tracker.get_latest_for_match(match_id)
    if not state:
        return None
    return JobProgressOut(**state.to_dict())


@router.post("/from-url", response_model=MatchCreateResponse, status_code=201)
def create_match_from_url(
    payload: MatchUrlCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> MatchCreateResponse:
    source = payload.source or detect_url_source(payload.url)
    if source == MatchSource.UPLOAD:
        source = detect_url_source(payload.url)

    match = Match(
        title=payload.title.strip(),
        source=source.value,
        source_url=payload.url.strip(),
        segment_mode=payload.segment_mode.value,
        status=MatchStatus.PENDING.value,
        status_message="En cola para descarga y segmentación...",
    )
    db.add(match)
    db.flush()

    db.add_all(
        [
            Team(
                match_id=match.id,
                name=payload.home_team_name.strip(),
                jersey_color=payload.home_jersey_color.strip(),
                side=TeamSide.HOME.value,
            ),
            Team(
                match_id=match.id,
                name=payload.away_team_name.strip(),
                jersey_color=payload.away_jersey_color.strip(),
                side=TeamSide.AWAY.value,
            ),
        ]
    )
    db.commit()
    db.refresh(match)

    job = job_tracker.create_job(
        kind="ingestion",
        match_id=match.id,
        message="Preparando descarga del video...",
    )

    background_tasks.add_task(
        process_match_ingestion_job,
        match_id=match.id,
        source=source,
        url=payload.url.strip(),
        uploaded_path=None,
        segment_mode=payload.segment_mode,
        job_id=job.job_id,
        session_factory=_session_factory_from_db(db),
    )

    return MatchCreateResponse(match=_serialize_match(match, db), job_id=job.job_id)


@router.post("/upload", response_model=MatchCreateResponse, status_code=201)
async def upload_match_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    home_team_name: str = Form(...),
    home_jersey_color: str = Form(...),
    away_team_name: str = Form(...),
    away_jersey_color: str = Form(...),
    segment_mode: SegmentMode = Form(SegmentMode.HALVES),
    db: Session = Depends(get_db),
) -> MatchCreateResponse:
    filename = file.filename or "partido.mp4"
    ext = Path(filename).suffix.lower() or ".mp4"
    if ext not in {".mp4", ".mov", ".mkv", ".webm", ".m4v"}:
        raise HTTPException(
            status_code=400,
            detail="Formato no soportado. Subí un archivo .mp4 (o .mov/.mkv/.webm).",
        )

    match = Match(
        title=title.strip(),
        source=MatchSource.UPLOAD.value,
        segment_mode=segment_mode.value,
        status=MatchStatus.PENDING.value,
        status_message="Guardando video subido...",
    )
    db.add(match)
    db.flush()

    db.add_all(
        [
            Team(
                match_id=match.id,
                name=home_team_name.strip(),
                jersey_color=home_jersey_color.strip(),
                side=TeamSide.HOME.value,
            ),
            Team(
                match_id=match.id,
                name=away_team_name.strip(),
                jersey_color=away_jersey_color.strip(),
                side=TeamSide.AWAY.value,
            ),
        ]
    )
    db.commit()
    db.refresh(match)

    settings.ensure_storage_dirs()
    dest_path = settings.originals_dir / f"match_{match.id}_original{ext}"

    try:
        with dest_path.open("wb") as out_f:
            while chunk := await file.read(1024 * 1024):
                out_f.write(chunk)
    finally:
        await file.close()

    match.original_video_path = str(dest_path.resolve())
    match.status_message = "Archivo guardado. Iniciando segmentación liviana..."
    db.commit()

    job = job_tracker.create_job(
        kind="ingestion",
        match_id=match.id,
        message="Video recibido. Preparando segmentos livianos...",
    )

    background_tasks.add_task(
        process_match_ingestion_job,
        match_id=match.id,
        source=MatchSource.UPLOAD,
        url=None,
        uploaded_path=dest_path,
        segment_mode=segment_mode,
        job_id=job.job_id,
        session_factory=_session_factory_from_db(db),
    )

    return MatchCreateResponse(match=_serialize_match(match, db), job_id=job.job_id)


@router.delete("/{match_id}", status_code=200)
def delete_match(match_id: int, db: Session = Depends(get_db)) -> dict:
    match = db.get(Match, match_id)
    if not match:
        raise HTTPException(status_code=404, detail="Partido no encontrado.")

    original_path = match.original_video_path
    db.delete(match)
    db.commit()

    # Best-effort cleanup strictly inside /storage
    if original_path:
        try:
            validated = validate_storage_path(original_path, settings.storage_dir, must_exist=False)
            if validated.exists() and validated.is_file():
                validated.unlink(missing_ok=True)
        except StoragePathSecurityError:
            logger.warning("Skipped deleting file outside storage: %s", original_path)

    for folder in (
        settings.segments_dir / f"match_{match_id}",
        settings.clips_dir / f"match_{match_id}",
    ):
        try:
            validated_dir = validate_storage_path(folder, settings.storage_dir, must_exist=False)
            if validated_dir.exists() and validated_dir.is_dir():
                shutil.rmtree(validated_dir, ignore_errors=True)
        except StoragePathSecurityError:
            pass

    return {"ok": True, "deleted_match_id": match_id}
