from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import MatchSource, SegmentMode


class TeamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    match_id: int
    name: str
    jersey_color: str
    side: str


class JobProgressOut(BaseModel):
    job_id: str
    kind: str
    match_id: int
    segment_id: int | None = None
    status: str
    stage: str
    progress: float = 0.0
    message: str = ""
    completed_items: int = 0
    total_items: int = 0
    error: str | None = None
    updated_at: datetime


class MatchUrlCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    url: str = Field(..., min_length=8, max_length=1024)
    source: MatchSource | None = None
    home_team_name: str = Field(..., min_length=1, max_length=128)
    home_jersey_color: str = Field(..., min_length=1, max_length=64)
    away_team_name: str = Field(..., min_length=1, max_length=128)
    away_jersey_color: str = Field(..., min_length=1, max_length=64)
    segment_mode: SegmentMode = SegmentMode.HALVES


class MatchOut(BaseModel):
    id: int
    title: str
    source: str
    source_url: str | None = None
    original_video_path: str | None = None
    duration_seconds: float | None = None
    segment_mode: str
    status: str
    status_message: str | None = None
    match_date: datetime
    created_at: datetime
    teams: list[TeamOut] = []
    segment_count: int = 0
    imported_segment_count: int = 0
    event_count: int = 0
    low_confidence_count: int = 0
    active_job: JobProgressOut | None = None


class MatchCreateResponse(BaseModel):
    match: MatchOut
    job_id: str
