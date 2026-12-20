from __future__ import annotations

import pytest

from app.services.analysis.json_importer import (
    JsonImportError,
    JsonImporter,
    extract_json_payload,
    parse_mmss_to_seconds,
)


def test_parse_mmss_and_hhmmss_to_seconds() -> None:
    assert parse_mmss_to_seconds("00:00") == 0.0
    assert parse_mmss_to_seconds("02:14") == 134.0
    assert parse_mmss_to_seconds("15:05.5") == 905.5
    assert parse_mmss_to_seconds("1:02:03") == 3723.0
    assert parse_mmss_to_seconds(45) == 45.0

    with pytest.raises(JsonImportError):
        parse_mmss_to_seconds("invalid")

    with pytest.raises(JsonImportError):
        parse_mmss_to_seconds("02:75")

    with pytest.raises(JsonImportError):
        parse_mmss_to_seconds(-5)


def test_tolerant_extractor_handles_prose_and_markdown_fences() -> None:
    raw = """
    ¡Claro! Aquí tenés el análisis táctico del 2.do Tiempo:

    ```json
    {
      "segment_summary": "Segundo tiempo intenso con defensa 5:1.",
      "events": [
        {
          "attacking_team": "home",
          "player_number": 9,
          "timestamp_start": "01:30",
          "timestamp_end": "01:35",
          "phase": "ataque_posicional",
          "event_category": "lanzamiento",
          "play_type": "cruce",
          "shot_origin": "9m_izq",
          "goal_zone": 7,
          "outcome": "gol",
          "confidence": "high",
          "ai_notes": "Gol abajo al primer palo."
        },
      ]
    }
    ```

    Avisame si necesitás más detalle.
    """
    payload = extract_json_payload(raw)
    assert payload["segment_summary"].startswith("Segundo tiempo")
    assert len(payload["events"]) == 1


def test_importer_adds_segment_offset_seconds() -> None:
    importer = JsonImporter()
    raw = """
    Texto introductorio sin fences:
    {
      "segment_summary": "Resumen de prueba",
      "events": [
        {
          "attacking_team": "away",
          "player_number": 14,
          "timestamp_start": "02:10",
          "timestamp_end": "02:16",
          "phase": "contraataque",
          "event_category": "lanzamiento",
          "play_type": "contraataque_directo",
          "shot_origin": "6m_centro",
          "goal_zone": 3,
          "outcome": "atajada",
          "confidence": "low",
          "ai_notes": "Confirmar cuadrante."
        }
      ]
    }
    Texto final.
    """
    # Segment starts at 30:00 (1800 seconds)
    parsed = importer.parse_and_validate(raw, start_offset_seconds=1800.0)
    assert len(parsed.events) == 1
    ev = parsed.events[0]
    assert ev.timestamp_start == 1930.0  # 1800 + 130
    assert ev.timestamp_end == 1936.0  # 1800 + 136
    assert ev.goal_zone == 3
    assert ev.confidence == "low"


def test_importer_rejects_invalid_enum_and_out_of_range_goal_zone() -> None:
    importer = JsonImporter()
    bad_raw = """
    {
      "segment_summary": "Bad",
      "events": [
        {
          "attacking_team": "home",
          "player_number": 7,
          "timestamp_start": "00:10",
          "timestamp_end": "00:15",
          "phase": "ataque_posicional",
          "event_category": "lanzamiento",
          "play_type": "jugada_inventada",
          "shot_origin": "9m_izq",
          "goal_zone": 12,
          "outcome": "gol",
          "confidence": "high"
        }
      ]
    }
    """
    with pytest.raises(JsonImportError) as exc_info:
        importer.parse_and_validate(bad_raw, start_offset_seconds=0.0)

    assert len(exc_info.value.details) >= 2
    joined = " ".join(exc_info.value.details)
    assert "play_type" in joined
    assert "goal_zone" in joined
