from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import (
    ConfidenceLevel,
    MatchStatus,
    SegmentMode,
    SegmentStatus,
)
from app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    original_video_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    segment_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SegmentMode.HALVES.value
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=MatchStatus.PENDING.value
    )
    status_message: Mapped[str | None] = mapped_column(String(512), nullable=True)
    match_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    teams: Mapped[list[Team]] = relationship(
        "Team", back_populates="match", cascade="all, delete-orphan", order_by="Team.id"
    )
    segments: Mapped[list[VideoSegment]] = relationship(
        "VideoSegment",
        back_populates="match",
        cascade="all, delete-orphan",
        order_by="VideoSegment.segment_number",
    )
    events: Mapped[list[MatchEvent]] = relationship(
        "MatchEvent",
        back_populates="match",
        cascade="all, delete-orphan",
        order_by="MatchEvent.timestamp_start",
    )


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    match_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    jersey_color: Mapped[str] = mapped_column(String(64), nullable=False)
    side: Mapped[str] = mapped_column(String(16), nullable=False)

    match: Mapped[Match] = relationship("Match", back_populates="teams")
    players: Mapped[list[Player]] = relationship(
        "Player", back_populates="team", cascade="all, delete-orphan"
    )
    events: Mapped[list[MatchEvent]] = relationship("MatchEvent", back_populates="team")


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    team_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    position: Mapped[str | None] = mapped_column(String(64), nullable=True)

    team: Mapped[Team] = relationship("Team", back_populates="players")
    events: Mapped[list[MatchEvent]] = relationship("MatchEvent", back_populates="player")


class VideoSegment(Base):
    __tablename__ = "video_segments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    match_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    segment_number: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(128), nullable=False)
    start_offset_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    end_offset_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SegmentStatus.PENDING_ANALYSIS.value
    )
    segment_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    match: Mapped[Match] = relationship("Match", back_populates="segments")
    events: Mapped[list[MatchEvent]] = relationship(
        "MatchEvent",
        back_populates="segment",
        cascade="all, delete-orphan",
        order_by="MatchEvent.timestamp_start",
    )


class MatchEvent(Base):
    __tablename__ = "match_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    match_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    segment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("video_segments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    team_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, index=True
    )
    player_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("players.id", ondelete="SET NULL"), nullable=True
    )
    player_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timestamp_start: Mapped[float] = mapped_column(Float, nullable=False)
    timestamp_end: Mapped[float] = mapped_column(Float, nullable=False)
    clip_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    phase: Mapped[str] = mapped_column(String(64), nullable=False)
    event_category: Mapped[str] = mapped_column(String(64), nullable=False)
    play_type: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    shot_origin: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    goal_zone: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    outcome: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    confidence: Mapped[str] = mapped_column(
        String(16), nullable=False, default=ConfidenceLevel.MEDIUM.value, index=True
    )
    verified_by_human: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ai_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    match: Mapped[Match] = relationship("Match", back_populates="events")
    segment: Mapped[VideoSegment] = relationship("VideoSegment", back_populates="events")
    team: Mapped[Team | None] = relationship("Team", back_populates="events")
    player: Mapped[Player | None] = relationship("Player", back_populates="events")
