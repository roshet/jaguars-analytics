"""Each pipeline step as a function: what the CLI commands and the nightly run both call.

The CLI adds tables and colour around these; the nightly run adds ordering,
stopping rules and a ``pipeline_runs`` record. Neither re-implements a step.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import nflreadpy as nfl
from sqlalchemy import Engine

from jax.audit.checks import Result
from jax.config import FIRST_CHARTED_SEASON, Settings
from jax.export import DataIndex, export_static
from jax.ingest.sources import DATASETS, Fetched, fetch, read


@dataclass(frozen=True)
class FetchResult:
    dataset: str
    season: int
    outcome: Fetched
    rows: int


def current_season() -> int:
    return int(nfl.get_current_season())


def fetch_seasons(
    settings: Settings, seasons: list[int], *, refresh: bool = False
) -> list[FetchResult]:
    """Archive every dataset for ``seasons``; the current season is always refetched."""
    cache_dir = settings.resolve(settings.cache_dir)
    current = current_season()
    out = []
    for dataset in DATASETS.values():
        for season in seasons:
            outcome, rows = fetch(dataset, season, cache_dir, refresh=refresh or season == current)
            out.append(FetchResult(dataset.name, season, outcome, rows))
    return out


def load_seasons(
    engine: Engine, settings: Settings, seasons: list[int]
) -> dict[int, tuple[int, int]]:
    """Normalize archived seasons into the database: {season: (games, plays)}."""
    from jax.db.load import replace_season
    from jax.ingest.normalize import build_games, build_plays

    cache_dir = settings.resolve(settings.cache_dir)
    loaded = {}
    for season in seasons:
        schedules, pbp = read(cache_dir, "schedules", season), read(cache_dir, "pbp", season)
        if schedules is None or pbp is None:
            raise LookupError(f"{season}: not archived; fetch it first")
        games = build_games(schedules)
        plays = build_plays(
            pbp, read(cache_dir, "ftn", season), read(cache_dir, "participation", season)
        )
        replace_season(engine, season, games, plays)
        loaded[season] = (games.height, plays.height)
    return loaded


def run_audit(engine: Engine, settings: Settings) -> list[Result]:
    """Run every check and save the results for the methodology page."""
    from jax.audit.checks import run_all

    results = run_all(engine)
    out = settings.resolve(settings.audit_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps([{**asdict(r), "status": r.status.value} for r in results], indent=2),
        encoding="utf-8",
    )
    return results


def build_model(engine: Engine, settings: Settings):  # type: ignore[no-untyped-def]
    """Fit the predictability model (M3) and save its predictions and validation."""
    from jax.analytics import features, predictability, store

    run = predictability.build(features.load_snaps(engine))
    store.save(engine, run, settings.resolve(settings.models_dir))
    return run


def build_decisions(engine: Engine, settings: Settings):  # type: ignore[no-untyped-def]
    """Grade every 4th down (M6) and save the results."""
    from jax.analytics import decisions

    audit = decisions.audit(decisions.load(engine))
    decisions.save(audit, settings.resolve(settings.models_dir))
    return audit


def export(
    engine: Engine, settings: Settings, team: str, now: datetime
) -> tuple[DataIndex, list[str]]:
    """Write every page's data from the saved stages. Returns the index and any skip notes."""
    from jax.analytics import decisions, store
    from jax.reports import method

    notes: list[str] = []
    run = store.load(engine, settings.resolve(settings.models_dir))
    try:
        graded = decisions.load_saved(settings.resolve(settings.models_dir))
    except LookupError as exc:
        notes.append(f"{exc}; skipping the game-management page")
        graded = None
    audit_path: Path = settings.resolve(settings.audit_path)
    page = None
    if audit_path.exists():
        page = method.build(engine, settings.resolve(settings.models_dir), audit_path, now)
    else:
        notes.append("no audit results; skipping the methodology page")
    out = settings.resolve(settings.export_dir)
    return export_static(run, team, out, now, engine, graded, page), notes


def default_seasons() -> list[int]:
    return list(range(FIRST_CHARTED_SEASON, current_season() + 1))
