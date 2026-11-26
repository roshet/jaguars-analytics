"""Each check must pass on clean data and catch the breakage it exists for."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import frames
import polars as pl
import pytest
from sqlalchemy import Engine, create_engine

from jax.audit.checks import CHECKS, Status, run_all
from jax.db.load import replace_season
from jax.db.migrate import upgrade
from jax.ingest.normalize import build_games, build_plays

G = "2025_01_CAR_JAX"


def _play(play_id: int, **over: Any) -> dict[str, Any]:
    return {
        "game_id": G,
        "play_id": float(play_id),
        "pass": 1.0,
        "shotgun": 1.0,
        "down": 1.0,
        "ydstogo": 10.0,
        "yardline_100": 75.0,
        "total_home_score": 26.0,
        "total_away_score": 10.0,
        **over,
    }


def _engine(tmp_path: Path, plays: list[dict[str, Any]], **game: Any) -> Engine:
    url = f"sqlite:///{tmp_path / 'a.db'}"
    upgrade(url)
    engine = create_engine(url)
    schedule = frames.schedules(G).with_columns(**{k: pl.lit(v) for k, v in game.items()})
    ftn = frames.ftn(
        [{"nflverse_game_id": G, "nflverse_play_id": int(p["play_id"])} for p in plays]
    )
    part = frames.participation([{"nflverse_game_id": G, "play_id": p["play_id"]} for p in plays])
    replace_season(engine, 2025, build_games(schedule), build_plays(frames.pbp(plays), ftn, part))
    return engine


def _status(engine: Engine, name: str) -> Status:
    return next(r.status for r in run_all(engine) if r.name == name)


CLEAN_CHECKS = [c.name for c in CHECKS if c.name != "jaguars_schedule_complete"]


@pytest.mark.parametrize("name", CLEAN_CHECKS)
def test_clean_data_passes(tmp_path: Path, name: str) -> None:
    assert _status(_engine(tmp_path, [_play(1), _play(2)]), name) is Status.OK


@pytest.mark.parametrize(
    ("name", "plays", "game"),
    [
        ("final_scores_match", [_play(1, total_home_score=23.0)], {}),
        ("play_teams_belong_to_game", [_play(1, posteam="MIA")], {}),
        ("play_teams_belong_to_game", [_play(1, defteam="JAX")], {}),
        ("scrimmage_epa_present", [_play(1, epa=None)], {}),
        ("situation_valid", [_play(1, ydstogo=12.0, yardline_100=8.0)], {}),
        ("jaguars_schedule_complete", [_play(1)], {}),  # one game, not 17
    ],
)
def test_breakage_fails(
    tmp_path: Path, name: str, plays: list[dict[str, Any]], game: dict[str, Any]
) -> None:
    assert _status(_engine(tmp_path, plays, **game), name) is Status.FAIL


def test_completed_game_without_plays_fails(tmp_path: Path) -> None:
    engine = _engine(tmp_path, [_play(1)])
    with engine.begin() as conn:
        conn.exec_driver_sql("DELETE FROM plays")
    assert _status(engine, "completed_games_have_plays") is Status.FAIL


def test_unpublished_participation_is_a_warning_not_a_failure(tmp_path: Path) -> None:
    engine = _engine(tmp_path, [_play(1)])
    with engine.begin() as conn:
        conn.exec_driver_sql("UPDATE plays SET has_participation = 0")
    assert _status(engine, "participation_published") is Status.WARN


def test_disagreeing_shotgun_warns(tmp_path: Path) -> None:
    plays = [_play(i, shotgun=0.0) for i in range(1, 4)]  # FTN says S, pbp says under center
    assert _status(_engine(tmp_path, plays), "shotgun_agrees_with_ftn") is Status.WARN
