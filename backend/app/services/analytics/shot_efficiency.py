from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from typing import Any

from app.core.enums import EventOutcome, SHOT_ORIGIN_LABELS
from app.services.analytics.goalkeeper_heatmap import is_shot_event


def _pct(num: int, den: int) -> float:
    return round((num / den) * 100.0, 1) if den > 0 else 0.0


def calculate_shot_efficiency(events: Iterable[Any]) -> dict[str, Any]:
    """Calculate shooting effectiveness grouped by shot_origin."""
    grouped: dict[str, dict[str, int]] = defaultdict(
        lambda: {"shots": 0, "goals": 0, "saves": 0, "posts": 0, "misses": 0}
    )

    total_shots = 0
    total_goals = 0

    for ev in events:
        if not is_shot_event(ev):
            continue
        total_shots += 1
        outcome = getattr(ev, "outcome", None)
        if outcome == EventOutcome.GOL.value:
            total_goals += 1

        origin = getattr(ev, "shot_origin", None) or "sin_origen"
        st = grouped[origin]
        st["shots"] += 1
        if outcome == EventOutcome.GOL.value:
            st["goals"] += 1
        elif outcome == EventOutcome.ATAJADA.value:
            st["saves"] += 1
        elif outcome == EventOutcome.PALO.value:
            st["posts"] += 1
        elif outcome == EventOutcome.AFUERA.value:
            st["misses"] += 1

    by_origin = []
    for origin, st in grouped.items():
        by_origin.append(
            {
                "shot_origin": origin,
                "label": SHOT_ORIGIN_LABELS.get(origin, "Sin origen"),
                "shots": st["shots"],
                "goals": st["goals"],
                "saves": st["saves"],
                "posts": st["posts"],
                "misses": st["misses"],
                "efficiency_pct": _pct(st["goals"], st["shots"]),
            }
        )

    by_origin.sort(key=lambda x: (-x["shots"], -x["efficiency_pct"], x["shot_origin"]))

    return {
        "total_shots": total_shots,
        "total_goals": total_goals,
        "overall_efficiency_pct": _pct(total_goals, total_shots),
        "by_origin": by_origin,
    }
