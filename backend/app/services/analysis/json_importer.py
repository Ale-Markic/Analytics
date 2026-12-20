from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any

from pydantic import ValidationError

from app.core.enums import TeamSide
from app.schemas.analysis_json import GeminiSegmentResponseRaw


class JsonImportError(ValueError):
    """Raised when Gemini's JSON response cannot be extracted or fails validation."""

    def __init__(self, message: str, details: list[str] | None = None) -> None:
        super().__init__(message)
        self.details = details or []


@dataclass
class NormalizedEvent:
    attacking_team: TeamSide
    player_number: int | None
    timestamp_start: float
    timestamp_end: float
    phase: str
    event_category: str
    play_type: str | None
    shot_origin: str | None
    goal_zone: int | None
    outcome: str | None
    confidence: str
    ai_notes: str | None
    extra_data: dict[str, Any] | None


@dataclass
class ParsedSegmentImport:
    segment_summary: str
    events: list[NormalizedEvent]


_MMSS_RE = re.compile(r"^\s*(\d+):([0-5]\d(?:\.\d+)?)\s*$")
_HHMMSS_RE = re.compile(r"^\s*(\d+):([0-5]\d):([0-5]\d(?:\.\d+)?)\s*$")
_FENCE_RE = re.compile(r"```(?:json|JSON)?\s*([\s\S]*?)```")


def parse_mmss_to_seconds(value: str | int | float) -> float:
    """Convert 'MM:SS', 'HH:MM:SS', or numeric seconds to float seconds."""
    if isinstance(value, bool):
        raise JsonImportError(f"Timestamp inválido: {value!r}")

    if isinstance(value, (int, float)):
        if value < 0:
            raise JsonImportError(f"El timestamp no puede ser negativo: {value}")
        return float(value)

    if not isinstance(value, str):
        raise JsonImportError(f"Formato de timestamp no soportado: {value!r}")

    text = value.strip()
    if not text:
        raise JsonImportError("Timestamp vacío.")

    match_hh = _HHMMSS_RE.match(text)
    if match_hh:
        hours = int(match_hh.group(1))
        minutes = int(match_hh.group(2))
        seconds = float(match_hh.group(3))
        return hours * 3600.0 + minutes * 60.0 + seconds

    match_mm = _MMSS_RE.match(text)
    if match_mm:
        minutes = int(match_mm.group(1))
        seconds = float(match_mm.group(2))
        return minutes * 60.0 + seconds

    # Fallback: plain numeric string like "125" or "125.5"
    try:
        numeric = float(text)
        if numeric < 0:
            raise JsonImportError(f"El timestamp no puede ser negativo: {text}")
        return numeric
    except ValueError as exc:
        raise JsonImportError(
            f"Timestamp inválido '{text}'. Usá formato 'MM:SS' (ej. '04:32')."
        ) from exc


def _remove_trailing_commas(text: str) -> str:
    return re.sub(r",\s*([}\]])", r"\1", text)


def _try_loads_dict(candidate: str) -> dict[str, Any] | None:
    cleaned = candidate.strip()
    if not cleaned:
        return None
    for attempt in (cleaned, _remove_trailing_commas(cleaned)):
        try:
            loaded = json.loads(attempt)
            if isinstance(loaded, dict):
                return loaded
        except json.JSONDecodeError:
            continue
    return None


def _extract_balanced_braces(text: str) -> list[str]:
    """Find top-level balanced {...} blocks ignoring braces inside JSON strings."""
    blocks: list[str] = []
    depth = 0
    start_idx: int | None = None
    in_string = False
    escape = False

    for idx, ch in enumerate(text):
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue

        if ch == '"':
            in_string = True
        elif ch == "{":
            if depth == 0:
                start_idx = idx
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start_idx is not None:
                    blocks.append(text[start_idx : idx + 1])
                    start_idx = None
    return blocks


def extract_json_payload(raw_text: str) -> dict[str, Any]:
    """Tolerantly extract a JSON object even when surrounded by prose or markdown fences."""
    if not raw_text or not raw_text.strip():
        raise JsonImportError("El texto pegado está vacío. Pegá la respuesta JSON de Gemini.")

    # 1. Direct JSON parse
    direct = _try_loads_dict(raw_text)
    if direct is not None:
        return direct

    # 2. Markdown code fences (prefer blocks containing "events")
    fenced_candidates = _FENCE_RE.findall(raw_text)
    parsed_fenced: list[dict[str, Any]] = []
    for block in fenced_candidates:
        loaded = _try_loads_dict(block)
        if loaded is not None:
            parsed_fenced.append(loaded)
    for item in parsed_fenced:
        if "events" in item:
            return item
    if parsed_fenced:
        return parsed_fenced[0]

    # 3. Balanced top-level {...} blocks anywhere in prose
    brace_blocks = _extract_balanced_braces(raw_text)
    parsed_blocks: list[dict[str, Any]] = []
    for block in brace_blocks:
        loaded = _try_loads_dict(block)
        if loaded is not None:
            parsed_blocks.append(loaded)
    for item in parsed_blocks:
        if "events" in item:
            return item
    if parsed_blocks:
        return parsed_blocks[0]

    raise JsonImportError(
        "No se pudo extraer un objeto JSON válido del texto pegado. "
        "Verificá que la respuesta de Gemini esté completa (sin cortarse) y contenga '{ ... }'."
    )


def _format_pydantic_errors(exc: ValidationError) -> list[str]:
    messages: list[str] = []
    for err in exc.errors():
        loc = err.get("loc", ())
        msg = err.get("msg", "Valor inválido")
        inp = err.get("input")
        if len(loc) >= 3 and loc[0] == "events" and isinstance(loc[1], int):
            event_idx = loc[1] + 1
            field_name = ".".join(str(part) for part in loc[2:])
            messages.append(
                f"Evento #{event_idx} -> campo '{field_name}': {msg} (recibido: {inp!r})"
            )
        else:
            field_name = ".".join(str(part) for part in loc) or "raíz"
            messages.append(f"Campo '{field_name}': {msg}")
    return messages


class JsonImporter:
    """Validates Gemini's JSON payload and converts relative MM:SS timestamps to absolute seconds."""

    def parse_and_validate(
        self,
        raw_text: str,
        start_offset_seconds: float = 0.0,
    ) -> ParsedSegmentImport:
        payload = extract_json_payload(raw_text)

        if "events" not in payload or not isinstance(payload.get("events"), list):
            raise JsonImportError(
                "El JSON debe incluir la clave 'events' como una lista de eventos.",
                details=["Falta la clave obligatoria 'events' (lista)."],
            )

        try:
            validated = GeminiSegmentResponseRaw.model_validate(payload)
        except ValidationError as exc:
            details = _format_pydantic_errors(exc)
            raise JsonImportError(
                f"El JSON contiene {len(details)} error(es) de validación.",
                details=details,
            ) from exc

        normalized_events: list[NormalizedEvent] = []
        timestamp_errors: list[str] = []

        for idx, ev in enumerate(validated.events, start=1):
            try:
                rel_start = parse_mmss_to_seconds(ev.timestamp_start)
            except JsonImportError as exc:
                timestamp_errors.append(f"Evento #{idx} -> timestamp_start: {exc}")
                continue

            if ev.timestamp_end is not None:
                try:
                    rel_end = parse_mmss_to_seconds(ev.timestamp_end)
                except JsonImportError as exc:
                    timestamp_errors.append(f"Evento #{idx} -> timestamp_end: {exc}")
                    continue
            else:
                rel_end = rel_start + 5.0

            if rel_end < rel_start:
                rel_end = rel_start + 5.0

            abs_start = round(start_offset_seconds + rel_start, 3)
            abs_end = round(start_offset_seconds + rel_end, 3)

            normalized_events.append(
                NormalizedEvent(
                    attacking_team=ev.attacking_team,
                    player_number=ev.player_number,
                    timestamp_start=abs_start,
                    timestamp_end=abs_end,
                    phase=ev.phase.value,
                    event_category=ev.event_category.value,
                    play_type=ev.play_type.value if ev.play_type else None,
                    shot_origin=ev.shot_origin.value if ev.shot_origin else None,
                    goal_zone=ev.goal_zone,
                    outcome=ev.outcome.value if ev.outcome else None,
                    confidence=ev.confidence.value,
                    ai_notes=ev.ai_notes,
                    extra_data=ev.extra_data,
                )
            )

        if timestamp_errors:
            raise JsonImportError(
                f"Se encontraron {len(timestamp_errors)} error(es) en timestamps.",
                details=timestamp_errors,
            )

        return ParsedSegmentImport(
            segment_summary=validated.segment_summary.strip(),
            events=normalized_events,
        )
