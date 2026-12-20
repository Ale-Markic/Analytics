from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, Field

from app.schemas.match import JobProgressOut


class SegmentOut(BaseModel):
    id: int
    match_id: int
    segment_number: int
    label: str
    start_offset_seconds: float
    end_offset_seconds: float
    duration_seconds: float
    file_path: str
    file_exists: bool
    file_size_mb: float | None = None
    status: str
    segment_summary: str | None = None
    event_count: int = 0
    low_confidence_count: int = 0
    clips_ready_count: int = 0
    clip_job: JobProgressOut | None = None
    created_at: datetime


class SegmentPromptOut(BaseModel):
    segment_id: int
    match_id: int
    segment_label: str
    file_path: str
    prompt: str


class OpenFolderOut(BaseModel):
    ok: bool = True
    opened_path: str
    platform: str


class SegmentImportRequest(BaseModel):
    raw_json: str = Field(..., min_length=2)
    replace_existing: bool = True


class SegmentImportResultOut(BaseModel):
    segment_id: int
    match_id: int
    segment_summary: str
    imported_count: int
    low_confidence_count: int
    clip_job_id: str | None = None
    message: str


class MockJsonOut(BaseModel):
    segment_id: int
    raw_json: str
