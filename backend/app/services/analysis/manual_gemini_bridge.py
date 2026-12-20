from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.enums import ConfidenceLevel, SegmentStatus, TeamSide
from app.db.models import Match, MatchEvent, Team, VideoSegment
from app.services.analysis.base import BaseAnalysisProvider, ImportPersistenceResult
from app.services.analysis.json_importer import JsonImporter, ParsedSegmentImport
from app.services.analysis.prompt_builder import PromptBuilder, PromptContext


class ManualGeminiBridgeProvider(BaseAnalysisProvider):
    """Zero-API-key tactical analysis provider bridging the user with Gemini web."""

    provider_name = "manual_gemini_bridge"

    def __init__(
        self,
        prompt_builder: PromptBuilder | None = None,
        json_importer: JsonImporter | None = None,
    ) -> None:
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.json_importer = json_importer or JsonImporter()

    def _get_teams_by_side(self, match: Match) -> dict[str, Team]:
        return {team.side: team for team in match.teams}

    def build_prompt(self, match: Match, segment: VideoSegment) -> str:
        teams = self._get_teams_by_side(match)
        home = teams.get(TeamSide.HOME.value)
        away = teams.get(TeamSide.AWAY.value)
        ctx = PromptContext(
            match_title=match.title,
            segment_label=segment.label,
            segment_number=segment.segment_number,
            start_offset_seconds=segment.start_offset_seconds,
            end_offset_seconds=segment.end_offset_seconds,
            home_team_name=home.name if home else "Local",
            home_jersey_color=home.jersey_color if home else "Azul",
            away_team_name=away.name if away else "Visitante",
            away_jersey_color=away.jersey_color if away else "Blanco",
        )
        return self.prompt_builder.build(ctx)

    def parse_raw_response(
        self,
        raw_payload: str,
        segment: VideoSegment,
    ) -> ParsedSegmentImport:
        return self.json_importer.parse_and_validate(
            raw_text=raw_payload,
            start_offset_seconds=segment.start_offset_seconds,
        )

    def import_segment_analysis(
        self,
        db: Session,
        match: Match,
        segment: VideoSegment,
        raw_payload: str,
        *,
        replace_existing: bool = True,
    ) -> ImportPersistenceResult:
        parsed = self.parse_raw_response(raw_payload, segment)
        teams = self._get_teams_by_side(match)

        if replace_existing:
            existing_events = (
                db.query(MatchEvent).filter(MatchEvent.segment_id == segment.id).all()
            )
            for ev in existing_events:
                db.delete(ev)
            db.flush()

        created: list[MatchEvent] = []
        low_confidence = 0

        for item in parsed.events:
            team = teams.get(item.attacking_team.value)
            event = MatchEvent(
                match_id=match.id,
                segment_id=segment.id,
                team_id=team.id if team else None,
                player_id=None,
                player_number=item.player_number,
                timestamp_start=item.timestamp_start,
                timestamp_end=item.timestamp_end,
                clip_path=None,
                phase=item.phase,
                event_category=item.event_category,
                play_type=item.play_type,
                shot_origin=item.shot_origin,
                goal_zone=item.goal_zone,
                outcome=item.outcome,
                confidence=item.confidence,
                verified_by_human=False,
                ai_notes=item.ai_notes,
                extra_data=item.extra_data,
            )
            db.add(event)
            created.append(event)
            if item.confidence == ConfidenceLevel.LOW.value:
                low_confidence += 1

        segment.status = SegmentStatus.IMPORTED.value
        segment.segment_summary = parsed.segment_summary or segment.segment_summary
        db.commit()

        for ev in created:
            db.refresh(ev)

        return ImportPersistenceResult(
            segment_summary=parsed.segment_summary,
            created_events=created,
            low_confidence_count=low_confidence,
        )
