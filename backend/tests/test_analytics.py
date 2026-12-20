from __future__ import annotations

from types import SimpleNamespace

from app.services.analytics.goalkeeper_heatmap import calculate_goalkeeper_heatmap
from app.services.analytics.play_frequency import calculate_play_frequency
from app.services.analytics.shot_efficiency import calculate_shot_efficiency


def _make_event(**kwargs):
    defaults = {
        "team_id": 1,
        "event_category": "lanzamiento",
        "play_type": "cruce",
        "shot_origin": "9m_izq",
        "goal_zone": 1,
        "outcome": "gol",
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_goalkeeper_heatmap_3x3_calculations() -> None:
    events = [
        _make_event(goal_zone=1, outcome="gol"),
        _make_event(goal_zone=1, outcome="gol"),
        _make_event(goal_zone=1, outcome="atajada"),
        _make_event(goal_zone=9, outcome="atajada"),
        _make_event(goal_zone=9, outcome="palo"),
        _make_event(goal_zone=None, outcome="afuera"),
        # Non-shot turnover should not count as a shot
        _make_event(event_category="perdida", goal_zone=None, outcome=None),
    ]

    result = calculate_goalkeeper_heatmap(events)
    assert len(result["cells"]) == 9
    assert result["total_shots"] == 6
    assert result["total_goals"] == 2
    assert result["total_saves"] == 2
    assert result["total_posts"] == 1
    assert result["total_misses"] == 1
    assert result["unassigned_zone_shots"] == 1

    cell_1 = result["cells"][0]
    assert cell_1["zone"] == 1
    assert cell_1["shots"] == 3
    assert cell_1["goals"] == 2
    assert cell_1["saves"] == 1
    assert cell_1["goal_pct"] == 66.7
    assert cell_1["save_pct"] == 33.3

    cell_9 = result["cells"][8]
    assert cell_9["zone"] == 9
    assert cell_9["shots"] == 2
    assert cell_9["saves"] == 1
    assert cell_9["posts"] == 1


def test_play_frequency_ranking_and_team_breakdown() -> None:
    teams = {
        1: SimpleNamespace(id=1, name="Local", side="home", jersey_color="Azul"),
        2: SimpleNamespace(id=2, name="Visitante", side="away", jersey_color="Blanco"),
    }
    events = [
        _make_event(team_id=1, play_type="cruce", outcome="gol"),
        _make_event(team_id=1, play_type="cruce", outcome="atajada"),
        _make_event(team_id=2, play_type="cruce", outcome="gol"),
        _make_event(team_id=2, play_type="pivote", outcome="gol"),
    ]

    result = calculate_play_frequency(events, teams)
    assert result["total_events"] == 4
    assert result["ranking"][0]["play_type"] == "cruce"
    assert result["ranking"][0]["total_events"] == 3
    assert result["ranking"][0]["goals"] == 2
    assert result["ranking"][0]["efficiency_pct"] == 66.7
    assert result["ranking"][1]["play_type"] == "pivote"
    assert result["ranking"][1]["efficiency_pct"] == 100.0
    assert len(result["by_team"]) == 2
    assert result["by_team"][0]["team_name"] == "Local"


def test_shot_efficiency_by_origin() -> None:
    events = [
        _make_event(shot_origin="6m_centro", outcome="gol"),
        _make_event(shot_origin="6m_centro", outcome="gol"),
        _make_event(shot_origin="9m_izq", outcome="atajada"),
        _make_event(shot_origin="9m_izq", outcome="gol"),
    ]

    result = calculate_shot_efficiency(events)
    assert result["total_shots"] == 4
    assert result["total_goals"] == 3
    assert result["overall_efficiency_pct"] == 75.0
    by_origin = {item["shot_origin"]: item for item in result["by_origin"]}
    assert by_origin["6m_centro"]["efficiency_pct"] == 100.0
    assert by_origin["9m_izq"]["efficiency_pct"] == 50.0
