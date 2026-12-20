from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field

from app.core.enums import (
    ConfidenceLevel,
    EventCategory,
    EventOutcome,
    GamePhase,
    PlayType,
    ShotOrigin,
)


class EventOut(BaseModel):
    id: int
    match_id: int
    segment_id: int
    team_id: int | None = None
    team_name: str | None = None
    team_side: str | None = None
    team_color: str | None = None
    player_id: int | None = None
    player_number: int | None = None
    timestamp_start: float
    timestamp_end: float
    timestamp_mmss: str
    clip_path: str | None = None
    clip_url: str | None = None
    has_clip: bool = False
    phase: str
    event_category: str
    play_type: str | None = None
    shot_origin: str | None = None
    goal_zone: int | None = None
    outcome: str | None = None
    confidence: str
    verified_by_human: bool
    ai_notes: str | None = None
    extra_data: dict[str, Any] | None = None
    created_at: datetime


class EventUpdateRequest(BaseModel):
    team_id: int | None = None
    player_number: int | None = Field(default=None, ge=0, le=99)
    phase: GamePhase | None = None
    event_category: EventCategory | None = None
    play_type: PlayType | None = None
    shot_origin: ShotOrigin | None = None
    goal_zone: int | None = Field(default=None, ge=1, le=9)
    clear_goal_zone: bool = False
    outcome: EventOutcome | None = None
    clear_outcome: bool = False
    confidence: ConfidenceLevel | None = None
    verified_by_human: bool | None = None
    ai_notes: str | None = None
