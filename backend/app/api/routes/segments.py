from __future__ import annotations

import json
from pathlib import Path
import sys

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.enums import ConfidenceLevel, TeamSide
from app.db.models import Match, MatchEvent, VideoSegment
from app.db.session import get_db
from app.schemas.match import JobProgressOut
from app.schemas.segment import (
    MockJsonOut,
    OpenFolderOut,
    SegmentImportRequest,
    SegmentImportResultOut,
    SegmentOut,
    SegmentPromptOut,
)
from app.services.analysis.json_importer import JsonImportError
from app.services.analysis.manual_gemini_bridge import ManualGeminiBridgeProvider
from app.services.analysis.mock_data import generate_mock_segment_payload
from app.services.ingestion.clip_generator import generate_clips_for_segment_job
from app.services.ingestion.folder_opener import (
    StoragePathSecurityError,
    open_folder_selecting_file,
)
from app.services.ingestion.job_tracker import job_tracker

router = APIRouter(tags=["segments"])
analysis_provider = ManualGeminiBridgeProvider()


def _session_factory_from_db(db: Session) -> sessionmaker[Session]:
    return sessionmaker(autocommit=False, autoflush=False, bind=db.get_bind(), class_=Session)


def _serialize_segment(segment: VideoSegment, db: Session) -> SegmentOut:
    path = Path(segment.file_path)
    exists = path.exists() and path.is_file()
    size_mb = round(path.stat().st_size / (1024 * 1024), 2) if exists else None
    events = db.query(MatchEvent).filter(MatchEvent.segment_id == segment.id).all()
    low_conf = sum(
        1 for e in events if e.confidence == ConfidenceLevel.LOW.value and not e.verified_by_human
    )
    clips_ready = sum(1 for e in events if e.clip_path and Path(e.clip_path).exists())
    clip_job_state = job_tracker.get_latest_for_segment(segment.id)

    return SegmentOut(
        id=segment.id,
        match_id=segment.match_id,
        segment_number=segment.segment_number,
        label=segment.label,
        start_offset_seconds=segment.start_offset_seconds,
        end_offset_seconds=segment.end_offset_seconds,
        duration_seconds=max(0.0, round(segment.end_offset_seconds - segment.start_offset_seconds, 2)),
        file_path=segment.file_path,
        file_exists=exists,
        file_size_mb=size_mb,
        status=segment.status,
        segment_summary=segment.segment_summary,
        event_count=len(events),
        low_confidence_count=low_conf,
        clips_ready_count=clips_ready,
        clip_job=JobProgressOut(**clip_job_state.to_dict()) if clip_job_state else None,
        created_at=segment.created_at,
    )


def _get_segment_and_match(segment_id: int, db: Session) -> tuple[VideoSegment, Match]:
    segment = db.get(VideoSegment, segment_id)
    if not segment:
        raise HTTPException(status_code=404, detail="Segmento no encontrado.")
    match = db.get(Match, segment.match_id)
    if not match:
        raise HTTPException(status_code=404, detail="Partido asociado no encontrado.")
    return segment, match


@router.get("/matches/{match_id}/segments", response_model=list[SegmentOut])
def list_match_segments(match_id: int, db: Session = Depends(get_db)) -> list[SegmentOut]:
    match = db.get(Match, match_id)
    if not match:
        raise HTTPException(status_code=404, detail="Partido no encontrado.")
    segments = (
        db.query(VideoSegment)
        .filter(VideoSegment.match_id == match_id)
        .order_by(VideoSegment.segment_number.asc())
        .all()
    )
    return [_serialize_segment(seg, db) for seg in segments]


@router.get("/segments/{segment_id}/prompt", response_model=SegmentPromptOut)
def get_segment_prompt(segment_id: int, db: Session = Depends(get_db)) -> SegmentPromptOut:
    segment, match = _get_segment_and_match(segment_id, db)
    prompt = analysis_provider.build_prompt(match, segment)
    return SegmentPromptOut(
        segment_id=segment.id,
        match_id=match.id,
        segment_label=segment.label,
        file_path=segment.file_path,
        prompt=prompt,
    )


@router.post("/segments/{segment_id}/open-folder", response_model=OpenFolderOut)
def open_segment_folder(segment_id: int, db: Session = Depends(get_db)) -> OpenFolderOut:
    segment, _ = _get_segment_and_match(segment_id, db)
    try:
        opened = open_folder_selecting_file(segment.file_path, settings.storage_dir)
    except StoragePathSecurityError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"No se pudo abrir el explorador de archivos: {exc}"
        ) from exc

    return OpenFolderOut(ok=True, opened_path=str(opened), platform=sys.platform)


@router.get("/segments/{segment_id}/mock-json", response_model=MockJsonOut)
def get_segment_mock_json(segment_id: int, db: Session = Depends(get_db)) -> MockJsonOut:
    segment, match = _get_segment_and_match(segment_id, db)
    teams = {t.side: t.name for t in match.teams}
    duration = max(60.0, segment.end_offset_seconds - segment.start_offset_seconds)
    payload = generate_mock_segment_payload(
        segment_duration_seconds=duration,
        home_name=teams.get(TeamSide.HOME.value, "Local"),
        away_name=teams.get(TeamSide.AWAY.value, "Visitante"),
    )
    return MockJsonOut(
        segment_id=segment.id,
        raw_json=json.dumps(payload, indent=2, ensure_ascii=False),
    )


def _execute_import(
    segment: VideoSegment,
    match: Match,
    raw_json: str,
    replace_existing: bool,
    background_tasks: BackgroundTasks,
    db: Session,
) -> SegmentImportResultOut:
    try:
        result = analysis_provider.import_segment_analysis(
            db=db,
            match=match,
            segment=segment,
            raw_payload=raw_json,
            replace_existing=replace_existing,
        )
    except JsonImportError as exc:
        raise HTTPException(
            status_code=422,
            detail={"message": str(exc), "errors": exc.details},
        ) from exc

    event_ids = [ev.id for ev in result.created_events]
    clip_job_id: str | None = None
    if event_ids:
        job = job_tracker.create_job(
            kind="clips",
            match_id=match.id,
            segment_id=segment.id,
            total_items=len(event_ids),
            message=f"En cola para recortar {len(event_ids)} clips...",
        )
        clip_job_id = job.job_id
        background_tasks.add_task(
            generate_clips_for_segment_job,
            match_id=match.id,
            segment_id=segment.id,
            event_ids=event_ids,
            job_id=job.job_id,
            session_factory=_session_factory_from_db(db),
        )

    return SegmentImportResultOut(
        segment_id=segment.id,
        match_id=match.id,
        segment_summary=result.segment_summary,
        imported_count=len(event_ids),
        low_confidence_count=result.low_confidence_count,
        clip_job_id=clip_job_id,
        message=(
            f"Se importaron {len(event_ids)} eventos "
            f"({result.low_confidence_count} marcados para validación rápida)."
        ),
    )


@router.post("/segments/{segment_id}/import", response_model=SegmentImportResultOut)
def import_segment_json(
    segment_id: int,
    payload: SegmentImportRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> SegmentImportResultOut:
    segment, match = _get_segment_and_match(segment_id, db)
    return _execute_import(
        segment=segment,
        match=match,
        raw_json=payload.raw_json,
        replace_existing=payload.replace_existing,
        background_tasks=background_tasks,
        db=db,
    )


@router.post("/segments/{segment_id}/import-mock", response_model=SegmentImportResultOut)
def import_segment_mock(
    segment_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> SegmentImportResultOut:
    segment, match = _get_segment_and_match(segment_id, db)
    teams = {t.side: t.name for t in match.teams}
    duration = max(60.0, segment.end_offset_seconds - segment.start_offset_seconds)
    mock_payload = generate_mock_segment_payload(
        segment_duration_seconds=duration,
        home_name=teams.get(TeamSide.HOME.value, "Local"),
        away_name=teams.get(TeamSide.AWAY.value, "Visitante"),
    )
    raw_json = json.dumps(mock_payload, ensure_ascii=False)
    return _execute_import(
        segment=segment,
        match=match,
        raw_json=raw_json,
        replace_existing=True,
        background_tasks=background_tasks,
        db=db,
    )


@router.get("/segments/{segment_id}/clips-progress", response_model=JobProgressOut | None)
def get_segment_clips_progress(
    segment_id: int, db: Session = Depends(get_db)
) -> JobProgressOut | None:
    segment = db.get(VideoSegment, segment_id)
    if not segment:
        raise HTTPException(status_code=404, detail="Segmento no encontrado.")
    state = job_tracker.get_latest_for_segment(segment_id)
    if not state:
        return None
    return JobProgressOut(**state.to_dict())
