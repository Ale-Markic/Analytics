from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.db.models import Match, MatchEvent, VideoSegment
from app.services.analysis.json_importer import ParsedSegmentImport


@dataclass
class ImportPersistenceResult:
    segment_summary: str
    created_events: list[MatchEvent]
    low_confidence_count: int


class BaseAnalysisProvider(ABC):
    """Strategy interface for tactical analysis providers (manual Gemini bridge, API, CV)."""

    provider_name: str = "base"

    @abstractmethod
    def build_prompt(self, match: Match, segment: VideoSegment) -> str:
        """Prepare the tactical analysis instruction/prompt for a segment."""

    @abstractmethod
    def parse_raw_response(
        self,
        raw_payload: str,
        segment: VideoSegment,
    ) -> ParsedSegmentImport:
        """Parse and validate provider output into normalized absolute-time events."""

    @abstractmethod
    def import_segment_analysis(
        self,
        db: Session,
        match: Match,
        segment: VideoSegment,
        raw_payload: str,
        *,
        replace_existing: bool = True,
    ) -> ImportPersistenceResult:
        """Persist parsed events into DB and mark the segment as imported."""
