from __future__ import annotations

from app.services.analysis.prompt_builder import PromptBuilder, PromptContext


def test_prompt_builder_interpolates_context_and_keeps_all_rules() -> None:
    builder = PromptBuilder()
    ctx = PromptContext(
        match_title="Final Nacional: Sedalo vs Dorrego",
        segment_label="2.do Tiempo",
        segment_number=2,
        start_offset_seconds=1800.0,
        end_offset_seconds=3600.0,
        home_team_name="Sedalo",
        home_jersey_color="Azul Marino",
        away_team_name="Dorrego",
        away_jersey_color="Rojo",
    )

    rendered = builder.build(ctx)

    # Dynamic placeholders substituted cleanly
    assert "Final Nacional: Sedalo vs Dorrego" in rendered
    assert "2.do Tiempo" in rendered
    assert "30:00" in rendered
    assert "Sedalo" in rendered
    assert "Azul Marino" in rendered
    assert "Dorrego" in rendered
    assert "Rojo" in rendered
    assert "{match_title}" not in rendered
    assert "{home_jersey_color}" not in rendered

    # Mandatory tactical instructions present
    lower = rendered.lower()
    assert "replays" in lower
    assert "7v6" in lower
    assert "mm:ss" in lower
    assert "perspectiva del lanzador" in lower
    assert '"confidence": "low"' in rendered
    assert "segment_summary" in rendered
    assert "attacking_team" in rendered
    assert "player_number" in rendered
