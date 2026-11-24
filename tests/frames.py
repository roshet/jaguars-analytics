"""Tiny hand-built nflverse frames with only the columns the pipeline reads."""

from __future__ import annotations

from typing import Any

import polars as pl

from jax.ingest import normalize as n


def schedules(*game_ids: str, season: int = 2025) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "game_id": list(game_ids),
            "season": [season] * len(game_ids),
            "game_type": ["REG"] * len(game_ids),
            "week": [1] * len(game_ids),
            "gameday": ["2025-09-07"] * len(game_ids),
            "home_team": ["JAX"] * len(game_ids),
            "away_team": ["CAR"] * len(game_ids),
            "home_score": [26] * len(game_ids),
            "away_score": [10] * len(game_ids),
            "spread_line": [3.5] * len(game_ids),
            "total_line": [46.5] * len(game_ids),
            "roof": ["outdoors"] * len(game_ids),
            "home_coach": ["Liam Coen"] * len(game_ids),
            "away_coach": ["Dave Canales"] * len(game_ids),
        }
    )


def pbp(rows: list[dict[str, Any]], season: int = 2025) -> pl.DataFrame:
    base: dict[str, Any] = {
        "season": season,
        "week": 1,
        "season_type": "REG",
        "posteam": "JAX",
        "defteam": "CAR",
        "play_type": "pass",
        "timeout_team": None,
        "ep": 1.0,
        "epa": 0.5,
        "wp": 0.6,
        "wpa": 0.01,
        "xpass": 0.6,
        "field_goal_result": None,
        "desc": "pass short right",
        **{c: 1.0 for c in n._PBP_INTS},
        **{c: 0.0 for c in n._PBP_FLAGS},
    }
    return pl.DataFrame([{**base, **r} for r in rows], infer_schema_length=None)


def ftn(rows: list[dict[str, Any]]) -> pl.DataFrame:
    base: dict[str, Any] = {
        "qb_location": "S",
        "n_offense_backfield": 1,
        "n_defense_box": 6,
        "is_motion": False,
        "is_play_action": False,
        "is_rpo": False,
        "is_screen_pass": False,
        "n_blitzers": 0,
        "n_pass_rushers": 4,
    }
    return pl.DataFrame([{**base, **r} for r in rows])


def participation(rows: list[dict[str, Any]]) -> pl.DataFrame:
    base: dict[str, Any] = {
        "offense_personnel": "1 C, 2 G, 1 QB, 1 RB, 2 T, 1 TE, 3 WR",
        "offense_formation": "SHOTGUN",
        "defense_man_zone_type": "ZONE_COVERAGE",
        "defense_coverage_type": "COVER_3",
        "was_pressure": False,
    }
    return pl.DataFrame([{**base, **r} for r in rows])
