from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


DEFAULT_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "handball_tactical.txt"


def format_seconds_mmss(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    minutes, secs = divmod(total, 60)
    return f"{minutes:02d}:{secs:02d}"


@dataclass(frozen=True)
class PromptContext:
    match_title: str
    segment_label: str
    segment_number: int
    start_offset_seconds: float
    end_offset_seconds: float
    home_team_name: str
    home_jersey_color: str
    away_team_name: str
    away_jersey_color: str


class PromptBuilder:
    """Loads external tactical prompt template and fills match/segment context."""

    def __init__(self, template_path: Path | None = None) -> None:
        self.template_path = template_path or DEFAULT_PROMPT_PATH

    def load_template(self) -> str:
        if not self.template_path.exists():
            raise FileNotFoundError(
                f"No se encontró la plantilla de prompt en: {self.template_path}"
            )
        return self.template_path.read_text(encoding="utf-8")

    def build(self, ctx: PromptContext) -> str:
        template = self.load_template()
        duration = max(0.0, ctx.end_offset_seconds - ctx.start_offset_seconds)
        replacements = {
            "{match_title}": ctx.match_title,
            "{segment_label}": ctx.segment_label,
            "{segment_number}": str(ctx.segment_number),
            "{segment_duration}": format_seconds_mmss(duration),
            "{start_offset_mmss}": format_seconds_mmss(ctx.start_offset_seconds),
            "{home_team_name}": ctx.home_team_name,
            "{home_jersey_color}": ctx.home_jersey_color,
            "{away_team_name}": ctx.away_team_name,
            "{away_jersey_color}": ctx.away_jersey_color,
        }
        rendered = template
        for placeholder, value in replacements.items():
            rendered = rendered.replace(placeholder, value)
        return rendered
