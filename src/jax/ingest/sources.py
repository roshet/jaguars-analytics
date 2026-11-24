"""The nflverse datasets we use, and archiving them as parquet.

Each (dataset, season) is one file under ``data/cache/<dataset>/<season>.parquet``.
A finished season never changes, so it is downloaded once; the current season is
refetched on every run. A season nflverse has not published (participation
in-season) is reported as unavailable, not as an error.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import nflreadpy as nfl
import polars as pl


@dataclass(frozen=True)
class Dataset:
    name: str
    load: Callable[[list[int]], pl.DataFrame]
    first_season: int


DATASETS: dict[str, Dataset] = {
    d.name: d
    for d in (
        Dataset("schedules", nfl.load_schedules, 1999),
        Dataset("pbp", nfl.load_pbp, 1999),
        Dataset("ftn", nfl.load_ftn_charting, 2022),
        Dataset("participation", nfl.load_participation, 2016),
    )
}


class Fetched(Enum):
    DOWNLOADED = "downloaded"
    CACHED = "cached"
    UNAVAILABLE = "unavailable"


def cache_path(cache_dir: Path, dataset: str, season: int) -> Path:
    return cache_dir / dataset / f"{season}.parquet"


def fetch(dataset: Dataset, season: int, cache_dir: Path, *, refresh: bool) -> tuple[Fetched, int]:
    """Archive one season of one dataset. Returns what happened and the row count."""
    path = cache_path(cache_dir, dataset.name, season)
    if path.exists() and not refresh:
        return Fetched.CACHED, pl.scan_parquet(path).select(pl.len()).collect().item()
    if season < dataset.first_season:
        return Fetched.UNAVAILABLE, 0
    try:
        frame = dataset.load([season])
    except ValueError:
        # nflreadpy refuses seasons nflverse has not published.
        return Fetched.UNAVAILABLE, 0
    if frame.height == 0:
        return Fetched.UNAVAILABLE, 0
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".parquet.tmp")
    frame.write_parquet(tmp)
    tmp.replace(path)  # never leave a half-written file behind
    return Fetched.DOWNLOADED, frame.height


def read(cache_dir: Path, dataset: str, season: int) -> pl.DataFrame | None:
    path = cache_path(cache_dir, dataset, season)
    return pl.read_parquet(path) if path.exists() else None
