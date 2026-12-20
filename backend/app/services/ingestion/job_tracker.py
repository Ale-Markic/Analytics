from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
import uuid


@dataclass
class JobState:
    job_id: str
    kind: str  # "ingestion" | "clips"
    match_id: int
    segment_id: int | None = None
    status: str = "queued"  # "queued" | "running" | "completed" | "failed"
    stage: str = "queued"
    progress: float = 0.0
    message: str = "En cola..."
    completed_items: int = 0
    total_items: int = 0
    error: str | None = None
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "kind": self.kind,
            "match_id": self.match_id,
            "segment_id": self.segment_id,
            "status": self.status,
            "stage": self.stage,
            "progress": round(float(self.progress), 1),
            "message": self.message,
            "completed_items": self.completed_items,
            "total_items": self.total_items,
            "error": self.error,
            "updated_at": self.updated_at,
        }


class JobTracker:
    """Thread-safe in-memory progress tracker for background ingestion and clip cutting."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._jobs: dict[str, JobState] = {}
        self._latest_by_match: dict[int, str] = {}
        self._latest_by_segment: dict[int, str] = {}

    def create_job(
        self,
        kind: str,
        match_id: int,
        segment_id: int | None = None,
        total_items: int = 0,
        message: str = "Iniciando tarea...",
    ) -> JobState:
        job_id = uuid.uuid4().hex[:12]
        state = JobState(
            job_id=job_id,
            kind=kind,
            match_id=match_id,
            segment_id=segment_id,
            status="queued",
            stage="queued",
            progress=0.0,
            message=message,
            total_items=total_items,
        )
        with self._lock:
            self._jobs[job_id] = state
            if kind == "ingestion":
                self._latest_by_match[match_id] = job_id
            elif kind == "clips" and segment_id is not None:
                self._latest_by_segment[segment_id] = job_id
        return state

    def update(
        self,
        job_id: str,
        *,
        status: str | None = None,
        stage: str | None = None,
        progress: float | None = None,
        message: str | None = None,
        completed_items: int | None = None,
        total_items: int | None = None,
        error: str | None = None,
    ) -> JobState | None:
        with self._lock:
            state = self._jobs.get(job_id)
            if not state:
                return None
            if status is not None:
                state.status = status
            if stage is not None:
                state.stage = stage
            if progress is not None:
                state.progress = max(0.0, min(100.0, float(progress)))
            if message is not None:
                state.message = message
            if completed_items is not None:
                state.completed_items = completed_items
            if total_items is not None:
                state.total_items = total_items
            if error is not None:
                state.error = error
            state.updated_at = datetime.now(timezone.utc)
            return state

    def get(self, job_id: str) -> JobState | None:
        with self._lock:
            return self._jobs.get(job_id)

    def get_latest_for_match(self, match_id: int) -> JobState | None:
        with self._lock:
            job_id = self._latest_by_match.get(match_id)
            return self._jobs.get(job_id) if job_id else None

    def get_latest_for_segment(self, segment_id: int) -> JobState | None:
        with self._lock:
            job_id = self._latest_by_segment.get(segment_id)
            return self._jobs.get(job_id) if job_id else None


job_tracker = JobTracker()
