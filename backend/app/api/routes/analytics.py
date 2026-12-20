from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.enums import ConfidenceLevel
from app.db.models import Match, MatchEvent, Team
from app.db.session import get_db
from app.schemas.analytics import (
    DashboardSummaryOut,
    GoalkeeperHeatmapOut,
    PlayFrequencyOut,
    ShotEfficiencyOut,
    TacticalDashboardOut,
)
from app.services.analytics.goalkeeper_heatmap import calculate_goalkeeper_heatmap
from app.services.analytics.play_frequency import calculate_play_frequency
from app.services.analytics.shot_efficiency import calculate_shot_efficiency

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _query_filtered_events(
    db: Session,
    match_id: int,
    team_id: int | None = None,
    play_type: str | None = None,
    shot_origin: str | None = None,
    outcome: str | None = None,
    verified_only: bool = False,
) -> tuple[Match, list[MatchEvent], dict[int, Team]]:
    match = db.get(Match, match_id)
    if not match:
        raise HTTPException(status_code=404, detail="Partido no encontrado.")

    query = db.query(MatchEvent).filter(MatchEvent.match_id == match_id)
    if team_id is not None:
        query = query.filter(MatchEvent.team_id == team_id)
    if play_type is not None:
        query = query.filter(MatchEvent.play_type == play_type)
    if shot_origin is not None:
        query = query.filter(MatchEvent.shot_origin == shot_origin)
    if outcome is not None:
        query = query.filter(MatchEvent.outcome == outcome)
    if verified_only:
        query = query.filter(MatchEvent.verified_by_human.is_(True))

    events = query.order_by(MatchEvent.timestamp_start.asc()).all()
    teams_by_id = {t.id: t for t in match.teams}
    return match, events, teams_by_id


@router.get("/matches/{match_id}/goalkeeper-heatmap", response_model=GoalkeeperHeatmapOut)
def get_goalkeeper_heatmap(
    match_id: int,
    team_id: int | None = Query(default=None),
    play_type: str | None = Query(default=None),
    shot_origin: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    verified_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> GoalkeeperHeatmapOut:
    _, events, _ = _query_filtered_events(
        db, match_id, team_id, play_type, shot_origin, outcome, verified_only
    )
    return GoalkeeperHeatmapOut(**calculate_goalkeeper_heatmap(events))


@router.get("/matches/{match_id}/play-frequency", response_model=PlayFrequencyOut)
def get_play_frequency(
    match_id: int,
    team_id: int | None = Query(default=None),
    play_type: str | None = Query(default=None),
    shot_origin: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    verified_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> PlayFrequencyOut:
    _, events, teams_by_id = _query_filtered_events(
        db, match_id, team_id, play_type, shot_origin, outcome, verified_only
    )
    return PlayFrequencyOut(**calculate_play_frequency(events, teams_by_id))


@router.get("/matches/{match_id}/shot-efficiency", response_model=ShotEfficiencyOut)
def get_shot_efficiency(
    match_id: int,
    team_id: int | None = Query(default=None),
    play_type: str | None = Query(default=None),
    shot_origin: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    verified_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> ShotEfficiencyOut:
    _, events, _ = _query_filtered_events(
        db, match_id, team_id, play_type, shot_origin, outcome, verified_only
    )
    return ShotEfficiencyOut(**calculate_shot_efficiency(events))


@router.get("/matches/{match_id}/dashboard", response_model=TacticalDashboardOut)
def get_tactical_dashboard(
    match_id: int,
    team_id: int | None = Query(default=None),
    play_type: str | None = Query(default=None),
    shot_origin: str | None = Query(default=None),
    outcome: str | None = Query(default=None),
    verified_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> TacticalDashboardOut:
    _, events, teams_by_id = _query_filtered_events(
        db, match_id, team_id, play_type, shot_origin, outcome, verified_only
    )
    heatmap = calculate_goalkeeper_heatmap(events)
    play_freq = calculate_play_frequency(events, teams_by_id)
    shot_eff = calculate_shot_efficiency(events)

    verified_count = sum(1 for e in events if e.verified_by_human)
    low_conf_count = sum(
        1 for e in events if e.confidence == ConfidenceLevel.LOW.value and not e.verified_by_human
    )

    summary = DashboardSummaryOut(
        total_events=len(events),
        total_shots=heatmap["total_shots"],
        total_goals=heatmap["total_goals"],
        total_saves=heatmap["total_saves"],
        shot_efficiency_pct=heatmap["overall_goal_pct"],
        verified_events=verified_count,
        low_confidence_events=low_conf_count,
    )

    return TacticalDashboardOut(
        match_id=match_id,
        summary=summary,
        goalkeeper_heatmap=GoalkeeperHeatmapOut(**heatmap),
        play_frequency=PlayFrequencyOut(**play_freq),
        shot_efficiency=ShotEfficiencyOut(**shot_eff),
    )
