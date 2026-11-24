from __future__ import annotations

from pathlib import Path

import frames
import polars as pl
import pytest
from sqlalchemy import create_engine, select

from jax.db.load import replace_season, season_counts
from jax.db.migrate import upgrade
from jax.db.schema import Play
from jax.ingest.normalize import build_games, build_plays, personnel_code

G = "2025_01_CAR_JAX"


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("1 C, 2 G, 1 QB, 1 RB, 2 T, 1 TE, 3 WR", "11"),
        ("1 C, 2 G, 1 QB, 1 RB, 2 T, 2 TE, 2 WR", "12"),
        ("1 C, 1 FB, 2 G, 1 QB, 1 RB, 2 T, 1 TE, 2 WR", "21"),
        ("1 C, 1 G, 1 QB, 1 RB, 3 T, 1 TE, 3 WR", "11"),  # extra lineman: still 11
        ("1 C, 2 G, 1 QB, 2 T, 5 WR", "00"),
        ("", None),
        (None, None),
    ],
)
def test_personnel_code(raw: str | None, code: str | None) -> None:
    assert personnel_code(raw) == code


def test_plays_join_ftn_and_participation() -> None:
    plays = build_plays(
        frames.pbp([{"game_id": G, "play_id": 40.0, "pass": 1.0}, {"game_id": G, "play_id": 61.0}]),
        frames.ftn([{"nflverse_game_id": G, "nflverse_play_id": 40, "is_motion": True}]),
        frames.participation([{"nflverse_game_id": G, "play_id": 40.0}]),
    ).sort("play_id")
    charted, bare = plays.to_dicts()
    assert charted["is_pass"] is True and charted["is_motion"] is True
    assert charted["ftn_charted"] and charted["has_participation"]
    assert charted["offense_personnel"] == "11" and charted["defense_man_zone"] == "ZONE"
    # An uncharted play is unknown, not "no motion".
    assert bare["ftn_charted"] is False and bare["is_motion"] is None
    assert bare["has_participation"] is False and bare["offense_personnel"] is None


def test_uncharted_qb_location_is_null() -> None:
    plays = build_plays(
        frames.pbp([{"game_id": G, "play_id": 1.0}]),
        frames.ftn([{"nflverse_game_id": G, "nflverse_play_id": 1, "qb_location": "0"}]),
        None,
    )
    assert plays["qb_location"].to_list() == [None]


def test_missing_enrichments_still_build() -> None:
    plays = build_plays(frames.pbp([{"game_id": G, "play_id": 1.0}]), None, None)
    assert plays["ftn_charted"].to_list() == [False]
    assert plays["has_participation"].to_list() == [False]
    assert plays.schema["is_motion"] == pl.Boolean


def _db(tmp_path: Path):  # type: ignore[no-untyped-def]
    url = f"sqlite:///{tmp_path / 'jax.db'}"
    upgrade(url)
    return create_engine(url)


def test_replace_season_is_idempotent(tmp_path: Path) -> None:
    engine = _db(tmp_path)
    games = build_games(frames.schedules(G))
    plays = build_plays(
        frames.pbp([{"game_id": G, "play_id": float(i)} for i in (1, 2, 3)]),
        frames.ftn([{"nflverse_game_id": G, "nflverse_play_id": 1}]),
        None,
    )
    replace_season(engine, 2025, games, plays)
    replace_season(engine, 2025, games, plays)
    assert season_counts(engine) == [(2025, 1, 3, 1, 0)]
    with engine.connect() as conn:
        assert conn.execute(select(Play.is_motion).where(Play.play_id == 1)).scalar() is False


def test_replace_season_rejects_plays_without_a_game(tmp_path: Path) -> None:
    engine = _db(tmp_path)
    plays = build_plays(frames.pbp([{"game_id": "2025_01_X_Y", "play_id": 1.0}]), None, None)
    with pytest.raises(ValueError, match="missing from the schedule"):
        replace_season(engine, 2025, build_games(frames.schedules(G)), plays)
