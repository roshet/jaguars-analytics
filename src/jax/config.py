"""Application settings, loaded from environment / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]

#: The team every report is built around (nflverse abbreviation).
TEAM = "JAX"
#: The first season FTN charting (motion, play-action, blitzers, box) exists.
FIRST_CHARTED_SEASON = 2022


class Settings(BaseSettings):
    """Runtime configuration; every field is overridable by a ``JAX_`` environment variable."""

    model_config = SettingsConfigDict(
        env_prefix="JAX_",
        env_file=(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://jax:jax@localhost:5434/jax"
    #: Raw nflverse downloads, archived as parquet so a rebuild never needs the network.
    cache_dir: Path = Path("data/cache")
    #: Where ``jax export static`` writes the site's JSON.
    export_dir: Path = Path("web/public/data")
    #: The latest audit's findings; the methodology page reports them.
    audit_path: Path = Path("data/audit/latest.json")
    #: Model summaries (validation, team table) written by ``jax model build``.
    models_dir: Path = Path("data/models")

    def resolve(self, path: Path) -> Path:
        return path if path.is_absolute() else PROJECT_ROOT / path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
