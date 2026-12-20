from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field, field_validator

from app.core.enums import (
    ConfidenceLevel,
    EventCategory,
    EventOutcome,
    GamePhase,
    PlayType,
    ShotOrigin,
    TeamSide,
)


class GeminiEventRaw(BaseModel):
    attacking_team: TeamSide
    player_number: int | None = Field(default=None, ge=0, le=99)
    timestamp_start: str | int | float
    timestamp_end: str | int | float | None = None
    phase: GamePhase
    event_category: EventCategory
    play_type: PlayType | None = None
    shot_origin: ShotOrigin | None = None
    goal_zone: int | None = Field(default=None, ge=1, le=9)
    outcome: EventOutcome | None = None
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM
    ai_notes: str | None = None
    extra_data: dict[str, Any] | None = None

    @field_validator("player_number", mode="before")
    @classmethod
    def coerce_empty_player_number(cls, v: Any) -> Any:
        if v == "" or v == "null" or v == "unknown":
            return None
        return v

    @field_validator("play_type", "shot_origin", "outcome", "goal_zone", mode="before")
    @classmethod
    def coerce_empty_nullable(cls, v: Any) -> Any:
        if v == "" or v == "null" or v == "none" or v == "None":
            return None
        return v


class GeminiSegmentResponseRaw(BaseModel):
    segment_summary: str = Field(default="", max_length=4000)
    events: list[GeminiEventRaw] = Field(default_factory=list)
