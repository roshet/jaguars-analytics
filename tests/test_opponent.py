"""The opponent report against a tiny two-game database."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import frames
import polars as pl
import pytest
from sqlalchemy import Engine, create_engine

from jax.analytics import defense
from jax.db.load import replace_season
from jax.db.migrate import upgrade
from jax.ingest.normalize import build_games, build_plays
from jax.reports import opponent

NOW = datetime(2026, 11, 29, tzinfo=UTC)
PLAYED, NEXT = "2026_01_TEN_JAX", "2026_02_JAX_TEN"


def _schedule() -> pl.DataFrame:
    base = frames.schedules(PLAYED, NEXT, season=2026)
    return base.with_columns(
        pl.Series("week", [1, 2]),
        pl.Series("gameday", ["2026-09-13", "2026-11-29"]),
        pl.Series("home_team", ["JAX", "TEN"]),
        pl.Series("away_team", ["TEN", "JAX"]),
        pl.Series("home_score", [26, None], dtype=pl.Int64),
        pl.Series("away_score", [10, None], dtype=pl.Int64),
        pl.Series("home_coach", ["Liam Coen", "Robert Saleh"]),
        pl.Series("away_coach", ["Robert Saleh", "Liam Coen"]),
    )


def _snap(i: int, **over: Any) -> dict[str, Any]:
    return {
        "game_id": PLAYED, "play_id": float(i), "posteam": "JAX", "defteam": "TEN",
        "down": 1.0, "ydstogo": 10.0, "yardline_100": 70.0, "pass": 1.0, "qb_dropback": 1.0,
        "shotgun": 1.0, "epa": 0.5, "success": 1.0,
        "total_home_score": 26.0, "total_away_score": 10.0, **over,
    }  # fmt: skip


@pytest.fixture
def engine(tmp_path: Path) -> Engine:
    url = f"sqlite:///{tmp_path / 'o.db'}"
    upgrade(url)
    eng = create_engine(url)
    snaps = [
        _snap(1),  # JAX dropback vs TEN, 6 rushers (blitz), light box
        _snap(2, epa=-0.5, success=0.0),  # dropback, 4 rushers
        _snap(3, **{"pass": 0.0, "rush": 1.0, "qb_dropback": 0.0, "epa": 0.1}),  # run, heavy box
        _snap(4, posteam="TEN", defteam="JAX", epa=0.2),  # TEN offense: not TEN's defense
    ]
    ftn = frames.ftn(
        [
            {
                "nflverse_game_id": PLAYED,
                "nflverse_play_id": 1,
                "n_pass_rushers": 6,
                "n_defense_box": 6,
            },
            {
                "nflverse_game_id": PLAYED,
                "nflverse_play_id": 2,
                "n_pass_rushers": 4,
                "n_defense_box": 7,
            },
            {
                "nflverse_game_id": PLAYED,
                "nflverse_play_id": 3,
                "n_pass_rushers": 0,
                "n_defense_box": 8,
            },
            {
                "nflverse_game_id": PLAYED,
                "nflverse_play_id": 4,
                "n_pass_rushers": 5,
                "n_defense_box": 6,
            },
        ]
    )
    replace_season(
        eng, 2026, build_games(_schedule()), build_plays(frames.pbp(snaps, season=2026), ftn, None)
    )
    return eng


def test_defense_metrics_and_definitions(engine: Engine) -> None:
    df = defense.load(engine, 2026)
    ten = defense.summarize(df[df["defteam"] == "TEN"])
    assert ten["snaps"] == 3 and ten["dropbacks"] == 2
    assert ten["blitz_rate"] == 0.5  # 5+ rushers on one of two dropbacks
    assert ten["epa_pass"] == 0.0 and ten["epa_rush"] == pytest.approx(0.1)
    assert ten["heavy_box_vs_run"] == 1.0 and ten["light_box_rate"] == pytest.approx(1 / 3)


def test_ranks_put_the_stingiest_defense_first(engine: Engine) -> None:
    table = defense.team_table(defense.load(engine, 2026))
    # TEN allows 0.0 per dropback, JAX allows 0.2: TEN ranks 1st (best).
    assert table.loc["TEN", "rank_epa_pass"] == 1 and table.loc["JAX", "rank_epa_pass"] == 2


def test_next_opponent_is_the_first_unplayed_game(engine: Engine) -> None:
    opp, game = opponent.next_opponent(engine, "JAX", 2026)  # type: ignore[misc]
    assert opp == "TEN" and game.week == 2 and game.gameday == date(2026, 11, 29)
    assert not game.jax_home


def test_report(engine: Engine) -> None:
    df = defense.load(engine, 2026)
    looks = ["Shotgun, 1 back, no motion", "Under center, 1 back, motion"]
    page = opponent.build(
        engine, df, "JAX", "TEN", 2026, NOW, jax_looks=looks, tell_looks={looks[0]}
    )
    assert page.name == "Tennessee Titans" and page.game and page.game.week == 2
    assert [m.week for m in page.meetings] == [1]
    assert (page.meetings[0].jax_score, page.meetings[0].opp_score) == (26, 10)
    assert page.vs_jaguars_looks[0].jax_tell and not page.vs_jaguars_looks[1].jax_tell
    assert page.vs_jaguars_looks[1].snaps == 0 and page.vs_jaguars_looks[1].epa_pass is None
    assert page.coverage is None and not page.coach_changed  # no published coverage season
    assert {t.key for t in page.tiles} == {m[0] for m in defense.METRICS}
