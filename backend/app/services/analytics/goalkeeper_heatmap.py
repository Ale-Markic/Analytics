from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from app.core.enums import EventCategory, EventOutcome, GOAL_ZONE_LABELS


def _pct(numerator: int, denominator: int) -> float:
    if denominator <= 0:
        return 0.0
    return round((numerator / denominator) * 100.0, 1)


def is_shot_event(event: Any) -> bool:
    return (
        getattr(event, "event_category", None) == EventCategory.LANZAMIENTO.value
        or getattr(event, "goal_zone", None) is not None
        or getattr(event, "outcome", None)
        in {
            EventOutcome.GOL.value,
            EventOutcome.ATAJADA.value,
            EventOutcome.PALO.value,
            EventOutcome.AFUERA.value,
        }
    )


def calculate_goalkeeper_heatmap(events: Iterable[Any]) -> dict[str, Any]:
    """Build 3x3 goalkeeper heatmap (zones 1..9, shooter facing goal perspective)."""
    buckets: dict[int, dict[str, int]] = {
        zone: {"shots": 0, "goals": 0, "saves": 0, "posts": 0, "misses": 0}
        for zone in range(1, 10)
    }

    total_shots = 0
    total_goals = 0
    total_saves = 0
    total_posts = 0
    total_misses = 0
    unassigned_zone_shots = 0

    for ev in events:
        if not is_shot_event(ev):
            continue

        total_shots += 1
        outcome = getattr(ev, "outcome", None)
        if outcome == EventOutcome.GOL.value:
            total_goals += 1
        elif outcome == EventOutcome.ATAJADA.value:
            total_saves += 1
        elif outcome == EventOutcome.PALO.value:
            total_posts += 1
        elif outcome == EventOutcome.AFUERA.value:
            total_misses += 1

        zone = getattr(ev, "goal_zone", None)
        if isinstance(zone, int) and 1 <= zone <= 9:
            cell = buckets[zone]
            cell["shots"] += 1
            if outcome == EventOutcome.GOL.value:
                cell["goals"] += 1
            elif outcome == EventOutcome.ATAJADA.value:
                cell["saves"] += 1
            elif outcome == EventOutcome.PALO.value:
                cell["posts"] += 1
            elif outcome == EventOutcome.AFUERA.value:
                cell["misses"] += 1
        else:
            unassigned_zone_shots += 1

    cells = []
    for zone in range(1, 10):
        b = buckets[zone]
        row = (zone - 1) // 3
        col = (zone - 1) % 3
        on_target = b["goals"] + b["saves"]
        cells.append(
            {
                "zone": zone,
                "row": row,
                "col": col,
                "label": GOAL_ZONE_LABELS[zone],
                "shots": b["shots"],
                "goals": b["goals"],
                "saves": b["saves"],
                "posts": b["posts"],
                "misses": b["misses"],
                "goal_pct": _pct(b["goals"], b["shots"]),
                "save_pct": _pct(b["saves"], on_target if on_target > 0 else b["shots"]),
            }
        )

    total_on_target = total_goals + total_saves
    return {
        "cells": cells,
        "total_shots": total_shots,
        "total_goals": total_goals,
        "total_saves": total_saves,
        "total_posts": total_posts,
        "total_misses": total_misses,
        "unassigned_zone_shots": unassigned_zone_shots,
        "overall_goal_pct": _pct(total_goals, total_shots),
        "overall_save_pct": _pct(total_saves, total_on_target if total_on_target > 0 else total_shots),
    }
