"""Initial schema for Handball Tactical Analytics.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-20
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "matches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("source_url", sa.String(length=1024), nullable=True),
        sa.Column("original_video_path", sa.String(length=1024), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("segment_mode", sa.String(length=32), nullable=False, server_default="halves"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("status_message", sa.String(length=512), nullable=True),
        sa.Column("match_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "teams",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("match_id", sa.Integer(), sa.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("jersey_color", sa.String(length=64), nullable=False),
        sa.Column("side", sa.String(length=16), nullable=False),
    )
    op.create_index("ix_teams_match_id", "teams", ["match_id"])

    op.create_table(
        "players",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("team_id", sa.Integer(), sa.ForeignKey("teams.id", ondelete="CASCADE"), nullable=False),
        sa.Column("number", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("position", sa.String(length=64), nullable=True),
    )
    op.create_index("ix_players_team_id", "players", ["team_id"])

    op.create_table(
        "video_segments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("match_id", sa.Integer(), sa.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("segment_number", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=128), nullable=False),
        sa.Column("start_offset_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("end_offset_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("file_path", sa.String(length=1024), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending_analysis"),
        sa.Column("segment_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_video_segments_match_id", "video_segments", ["match_id"])

    op.create_table(
        "match_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("match_id", sa.Integer(), sa.ForeignKey("matches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("segment_id", sa.Integer(), sa.ForeignKey("video_segments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("team_id", sa.Integer(), sa.ForeignKey("teams.id", ondelete="SET NULL"), nullable=True),
        sa.Column("player_id", sa.Integer(), sa.ForeignKey("players.id", ondelete="SET NULL"), nullable=True),
        sa.Column("player_number", sa.Integer(), nullable=True),
        sa.Column("timestamp_start", sa.Float(), nullable=False),
        sa.Column("timestamp_end", sa.Float(), nullable=False),
        sa.Column("clip_path", sa.String(length=1024), nullable=True),
        sa.Column("phase", sa.String(length=64), nullable=False),
        sa.Column("event_category", sa.String(length=64), nullable=False),
        sa.Column("play_type", sa.String(length=64), nullable=True),
        sa.Column("shot_origin", sa.String(length=64), nullable=True),
        sa.Column("goal_zone", sa.Integer(), nullable=True),
        sa.Column("outcome", sa.String(length=32), nullable=True),
        sa.Column("confidence", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("verified_by_human", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ai_notes", sa.Text(), nullable=True),
        sa.Column("extra_data", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_match_events_match_id", "match_events", ["match_id"])
    op.create_index("ix_match_events_segment_id", "match_events", ["segment_id"])
    op.create_index("ix_match_events_team_id", "match_events", ["team_id"])
    op.create_index("ix_match_events_play_type", "match_events", ["play_type"])
    op.create_index("ix_match_events_shot_origin", "match_events", ["shot_origin"])
    op.create_index("ix_match_events_goal_zone", "match_events", ["goal_zone"])
    op.create_index("ix_match_events_outcome", "match_events", ["outcome"])
    op.create_index("ix_match_events_confidence", "match_events", ["confidence"])


def downgrade() -> None:
    op.drop_table("match_events")
    op.drop_table("video_segments")
    op.drop_table("players")
    op.drop_table("teams")
    op.drop_table("matches")
