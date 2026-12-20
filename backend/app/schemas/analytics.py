from __future__ import annotations

from pydantic import BaseModel


class HeatmapCellOut(BaseModel):
    zone: int
    row: int
    col: int
    label: str
    shots: int
    goals: int
    saves: int
    posts: int
    misses: int
    goal_pct: float
    save_pct: float


class GoalkeeperHeatmapOut(BaseModel):
    cells: list[HeatmapCellOut]
    total_shots: int
    total_goals: int
    total_saves: int
    total_posts: int
    total_misses: int
    unassigned_zone_shots: int
    overall_goal_pct: float
    overall_save_pct: float


class PlayFrequencyItemOut(BaseModel):
    play_type: str
    label: str
    total_events: int
    shots: int
    goals: int
    saves: int
    turnovers: int
    efficiency_pct: float
    share_pct: float


class PlayFrequencyTeamBreakdownOut(BaseModel):
    team_id: int | None
    team_name: str
    team_side: str | None
    jersey_color: str | None
    total_events: int
    shots: int
    goals: int
    efficiency_pct: float
    plays: list[PlayFrequencyItemOut]


class PlayFrequencyOut(BaseModel):
    total_events: int
    ranking: list[PlayFrequencyItemOut]
    by_team: list[PlayFrequencyTeamBreakdownOut]


class ShotEfficiencyItemOut(BaseModel):
    shot_origin: str
    label: str
    shots: int
    goals: int
    saves: int
    posts: int
    misses: int
    efficiency_pct: float


class ShotEfficiencyOut(BaseModel):
    total_shots: int
    total_goals: int
    overall_efficiency_pct: float
    by_origin: list[ShotEfficiencyItemOut]


class DashboardSummaryOut(BaseModel):
    total_events: int
    total_shots: int
    total_goals: int
    total_saves: int
    shot_efficiency_pct: float
    verified_events: int
    low_confidence_events: int


class TacticalDashboardOut(BaseModel):
    match_id: int
    summary: DashboardSummaryOut
    goalkeeper_heatmap: GoalkeeperHeatmapOut
    play_frequency: PlayFrequencyOut
    shot_efficiency: ShotEfficiencyOut
