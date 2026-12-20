from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from app.core.enums import EventCategory, EventOutcome, PLAY_TYPE_LABELS
from app.services.analytics.goalkeeper_heatmap import is_shot_event


def _pct(num: int, den: int) -> float:
    return round((num / den) * 100.0, 1) if den > 0 else 0.0


def _aggregate_play_items(events: list[Any]) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, int]] = defaultdict(
        lambda: {"total_events": 0, "shots": 0, "goals": 0, "saves": 0, "turnovers": 0}
    )
    total_all = len(events)

    for ev in events:
        pt = getattr(ev, "play_type", None) or "otro"
        stats = grouped[pt]
        stats["total_events"] += 1
        if is_shot_event(ev):
            stats["shots"] += 1
        outcome = getattr(ev, "outcome", None)
        if outcome == EventOutcome.GOL.value:
            stats["goals"] += 1
        elif outcome == EventOutcome.ATAJADA.value:
            stats["saves"] += 1
        if getattr(ev, "event_category", None) == EventCategory.PERDIDA.value:
            stats["turnovers"] += 1

    items = []
    for play_type, st in grouped.items():
        denom = st["shots"] if st["shots"] > 0 else st["total_events"]
        items.append(
            {
                "play_type": play_type,
                "label": PLAY_TYPE_LABELS.get(play_type, play_type),
                "total_events": st["total_events"],
                "shots": st["shots"],
                "goals": st["goals"],
                "saves": st["saves"],
                "turnovers": st["turnovers"],
                "efficiency_pct": _pct(st["goals"], denom),
                "share_pct": _pct(st["total_events"], total_all),
            }
        )

    items.sort(key=lambda x: (-x["total_events"], -x["goals"], x["play_type"]))
    return items


def calculate_play_frequency(
    events: Iterable[Any],
    teams_by_id: dict[int, Any] | None = None,
) -> dict[str, Any]:
    """Rank play types by frequency and effectiveness overall and per team."""
    event_list = list(events)
    teams_map = teams_by_id or {}

    ranking = _aggregate_play_items(event_list)

    by_team_events: dict[int | None, list[Any]] = defaultdict(list)
    for ev in event_list:
        by_team_events[getattr(ev, "team_id", None)].append(ev)

    by_team = []
    for team_id, team_events in by_team_events.items():
        team = teams_map.get(team_id) if team_id is not None else None
        shots = sum(1 for e in team_events if is_shot_event(e))
        goals = sum(1 for e in team_events if getattr(e, "outcome", None) == EventOutcome.GOL.value)
        by_team.append(
            {
                "team_id": team_id,
                "team_name": getattr(team, "name", "Sin equipo") if team else "Sin equipo",
                "team_side": getattr(team, "side", None) if team else None,
                "jersey_color": getattr(team, "jersey_color", None) if team else None,
                "total_events": len(team_events),
                "shots": shots,
                "goals": goals,
                "efficiency_pct": _pct(goals, shots),
                "plays": _aggregate_play_items(team_events),
            }
        )

    by_team.sort(key=lambda t: (0 if t["team_side"] == "home" else 1, t["team_name"]))

    return {
        "total_events": len(event_list),
        "ranking": ranking,
        "by_team": by_team,
    }
