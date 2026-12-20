from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings resolved cleanly relative to the monorepo root."""

    model_config = SettingsConfigDict(env_prefix="HANDBALL_", extra="ignore")

    app_name: str = "Handball Tactical Analytics"
    app_version: str = "1.0.0"

    project_root: Path = Path(__file__).resolve().parents[3]
    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"

    clip_target_duration_seconds: float = 5.0
    clip_pre_roll_seconds: float = 2.0
    clip_post_roll_seconds: float = 3.0

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]

    @property
    def storage_dir(self) -> Path:
        return (self.project_root / "storage").resolve()

    @property
    def originals_dir(self) -> Path:
        return self.storage_dir / "originals"

    @property
    def segments_dir(self) -> Path:
        return self.storage_dir / "segments"

    @property
    def clips_dir(self) -> Path:
        return self.storage_dir / "clips"

    @property
    def database_path(self) -> Path:
        return self.storage_dir / "handball.db"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path.as_posix()}"

    def ensure_storage_dirs(self) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.originals_dir.mkdir(parents=True, exist_ok=True)
        self.segments_dir.mkdir(parents=True, exist_ok=True)
        self.clips_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
