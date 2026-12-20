from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.enums import ConfidenceLevel
from app.db.models import MatchEvent, Team
from app.db.session import get_db
from app.schemas.event import EventOut, EventUpdateRequest
from app.services.analysis.prompt_builder import format_seconds_mmss
from app.services.ingestion.folder_opener import StoragePathSecurityError, validate_storage_path

router = APIRouter(prefix="/events", tags=["events"])


def _serialize_event(ev: MatchEvent, teams_map: dict[int, Team]) -> EventOut:
    team = teams_map.get(ev.team_id) if ev.team_id is not None else None
    has_clip = bool(ev.clip_path and Path(ev.clip_path).exists())
    return EventOut(
        id=ev.id,
        match_id=ev.match_id,
        segment_id=ev.segment_id,
        team_id=ev.team_id,
        team_name=team.name if team else None,
        team_side=team.side if team else None,
        team_color=team.jersey_color if team else None,
        player_id=ev.player_id,
        player_number=ev.player_number,
        timestamp_start=ev.timestamp_start,
        timestamp_end=ev.timestamp_end,
        timestamp_mmss=format_seconds_mmss(ev.timestamp_start),
        clip_path=ev.clip_path,
        clip_url=f"/api/events/{ev.id}/clip" if has_clip else None,
        has_clip=has_clip,
        phase=ev.phase,
        event_category=ev.event_category,
        play_type=ev.play_type,
        shot_origin=ev.shot_origin,
        goal_zone=ev.goal_zone,
        outcome=ev.outcome,
        confidence=ev.confidence,
        verified_by_human=ev.verified_by_human,
        ai_notes=ev.ai_notes,
        extra_data=ev.extra_data,
        created_at=ev.created_at,
    )


@router.get("", response_model=list[EventOut])
def list_events(
    match_id: int | None = Query(default=None),
    segment_id: int | None = Query(default=None),
    team_id: int | None = Query(default=None),
    play_type: str | None = Query(default=None),
    shot_origin: str | None = Query(default=None),
    goal_zone: int | None = Query(default=None, ge=1, le=9),
    outcome: str | None = Query(default=None),
    confidence: str | None = Query(default=None),
    only_low_confidence: bool = Query(default=False),
    verified_by_human: bool | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[EventOut]:
    query = db.query(MatchEvent)
    if match_id is not None:
        query = query.filter(MatchEvent.match_id == match_id)
    if segment_id is not None:
        query = query.filter(MatchEvent.segment_id == segment_id)
    if team_id is not None:
        query = query.filter(MatchEvent.team_id == team_id)
    if play_type is not None:
        query = query.filter(MatchEvent.play_type == play_type)
    if shot_origin is not None:
        query = query.filter(MatchEvent.shot_origin == shot_origin)
    if goal_zone is not None:
        query = query.filter(MatchEvent.goal_zone == goal_zone)
    if outcome is not None:
        query = query.filter(MatchEvent.outcome == outcome)
    if confidence is not None:
        query = query.filter(MatchEvent.confidence == confidence)
    if only_low_confidence:
        query = query.filter(MatchEvent.confidence == ConfidenceLevel.LOW.value)
    if verified_by_human is not None:
        query = query.filter(MatchEvent.verified_by_human.is_(verified_by_human))

    events = query.order_by(MatchEvent.timestamp_start.asc(), MatchEvent.id.asc()).all()
    team_ids = {ev.team_id for ev in events if ev.team_id is not None}
    teams = db.query(Team).filter(Team.id.in_(team_ids)).all() if team_ids else []
    teams_map = {t.id: t for t in teams}
    return [_serialize_event(ev, teams_map) for ev in events]


@router.patch("/{event_id}", response_model=EventOut)
def update_event(
    event_id: int,
    payload: EventUpdateRequest,
    db: Session = Depends(get_db),
) -> EventOut:
    ev = db.get(MatchEvent, event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Evento no encontrado.")

    if payload.team_id is not None:
        ev.team_id = payload.team_id
    if payload.player_number is not None:
        ev.player_number = payload.player_number
    if payload.phase is not None:
        ev.phase = payload.phase.value
    if payload.event_category is not None:
        ev.event_category = payload.event_category.value
    if payload.play_type is not None:
        ev.play_type = payload.play_type.value
    if payload.shot_origin is not None:
        ev.shot_origin = payload.shot_origin.value

    if payload.clear_goal_zone:
        ev.goal_zone = None
    elif payload.goal_zone is not None:
        ev.goal_zone = payload.goal_zone

    if payload.clear_outcome:
        ev.outcome = None
    elif payload.outcome is not None:
        ev.outcome = payload.outcome.value

    if payload.confidence is not None:
        ev.confidence = payload.confidence.value
    if payload.verified_by_human is not None:
        ev.verified_by_human = payload.verified_by_human
    if payload.ai_notes is not None:
        ev.ai_notes = payload.ai_notes

    db.commit()
    db.refresh(ev)

    teams_map = {}
    if ev.team_id is not None:
        team = db.get(Team, ev.team_id)
        if team:
            teams_map[team.id] = team

    return _serialize_event(ev, teams_map)


@router.delete("/{event_id}", status_code=200)
def delete_event(event_id: int, db: Session = Depends(get_db)) -> dict:
    ev = db.get(MatchEvent, event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Evento no encontrado.")
    clip_path = ev.clip_path
    db.delete(ev)
    db.commit()

    if clip_path:
        try:
            validated = validate_storage_path(clip_path, settings.storage_dir, must_exist=False)
            if validated.exists() and validated.is_file():
                validated.unlink(missing_ok=True)
        except StoragePathSecurityError:
            pass

    return {"ok": True, "deleted_event_id": event_id}


@router.get("/{event_id}/clip")
def stream_event_clip(event_id: int, db: Session = Depends(get_db)) -> FileResponse:
    ev = db.get(MatchEvent, event_id)
    if not ev or not ev.clip_path:
        raise HTTPException(status_code=404, detail="Clip no disponible para este evento.")
    try:
        resolved = validate_storage_path(ev.clip_path, settings.storage_dir, must_exist=True)
    except StoragePathSecurityError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="El archivo del clip no existe en disco.") from exc

    return FileResponse(path=resolved, media_type="video/mp4", filename=resolved.name)
