from __future__ import annotations

from app.services.analysis.prompt_builder import format_seconds_mmss


def generate_mock_segment_payload(
    segment_duration_seconds: float,
    home_name: str = "Equipo Local",
    away_name: str = "Equipo Visitante",
) -> dict:
    """Build a realistic 12-event handball tactical JSON scaled to segment duration."""
    usable_dur = max(60.0, segment_duration_seconds - 8.0)

    template_events = [
        (0.05, "home", 9, "ataque_posicional", "lanzamiento", "cruce", "9m_izq", 7, "gol", "high",
         "Cruce central-lateral y lanzamiento potente abajo al primer palo."),
        (0.12, "away", 14, "ataque_posicional", "lanzamiento", "pivote", "6m_centro", 3, "atajada", "high",
         "Pase picado al pivote; gran respuesta del arquero arriba a la derecha."),
        (0.20, "home", 7, "contraataque", "lanzamiento", "contraataque_directo", "6m_der", 9, "gol", "high",
         "Robo en primera línea y definición cruzada abajo."),
        (0.28, "away", 11, "ataque_posicional", "lanzamiento", "extremo_izq", "extremo_izq", 1, "gol", "low",
         "Ángulo cerrado desde extremo izquierdo; confirmar si entró por cuadrante 1 o 2."),
        (0.36, "home", 22, "ataque_posicional", "lanzamiento", "lanzamiento_exterior_9m", "9m_centro", 2, "palo", "low",
         "Lanzamiento en suspensión desde 9m; dudoso si tocó el travesaño (zona 2) o atajada."),
        (0.44, "away", 4, "ataque_posicional", "lanzamiento", "penetracion_1v1", "6m_izq", 7, "gol", "high",
         "Finta de brazo y penetración entre 2 y 3 defensores."),
        (0.52, "home", 10, "ataque_posicional", "lanzamiento", "7_metros", "7m", 8, "gol", "high",
         "Penal de 7 metros ejecutado entre las piernas del arquero."),
        (0.60, "away", 19, "contraataque", "lanzamiento", "contraataque_segunda_oleada", "9m_der", 6, "atajada", "low",
         "Llegada en segunda oleada; cámara abierta, verificar cuadrante 6 vs 9."),
        (0.68, "home", 15, "ataque_posicional", "lanzamiento", "extremo_der", "extremo_der", 4, "atajada", "high",
         "Rosca desde extremo derecho contenida a media altura."),
        (0.76, "away", 8, "ataque_posicional", "lanzamiento", "cruce", "9m_izq", 3, "gol", "high",
         "Cruce con bloqueo exterior y tiro al ángulo superior derecho."),
        (0.84, "home", 5, "ataque_posicional", "lanzamiento", "pivote", "6m_centro", 5, "afuera", "low",
         "Lanzamiento forzado bajo contacto; revisar si fue afuera o atajada."),
        (0.92, "away", 12, "ataque_posicional", "lanzamiento", "arco_vacio", "campo_propio", 2, "gol", "high",
         "Recuperación defensiva ante ataque 7v6 y gol a arco vacío desde campo propio."),
    ]

    events = []
    for ratio, side, dorsal, phase, category, play_type, origin, zone, outcome, conf, notes in template_events:
        t_start = round(usable_dur * ratio, 1)
        t_end = round(t_start + 5.0, 1)
        events.append(
            {
                "attacking_team": side,
                "player_number": dorsal,
                "timestamp_start": format_seconds_mmss(t_start),
                "timestamp_end": format_seconds_mmss(t_end),
                "phase": phase,
                "event_category": category,
                "play_type": play_type,
                "shot_origin": origin,
                "goal_zone": zone,
                "outcome": outcome,
                "confidence": conf,
                "ai_notes": notes,
            }
        )

    return {
        "segment_summary": (
            f"Segmento de prueba ({home_name} vs {away_name}): ritmo alto con predominio de cruces, "
            "conexiones con el pivote y transiciones rápidas. Incluye 4 eventos con confianza baja "
            "para probar la Cola de Validación en 1 clic."
        ),
        "events": events,
    }
