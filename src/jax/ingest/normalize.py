"""Turn raw nflverse frames into rows for the ``games`` and ``plays`` tables.

Pure functions on Polars frames: no I/O, so the tests feed them tiny hand-built
frames.
"""

from __future__ import annotations

import re

import polars as pl

GAME_COLUMNS = [
    "game_id",
    "season",
    "game_type",
    "week",
    "gameday",
    "home_team",
    "away_team",
    "home_score",
    "away_score",
    "spread_line",
    "total_line",
    "roof",
    "home_coach",
    "away_coach",
]

#: pbp flag columns stored as booleans, renamed where the pbp name is a Python keyword.
_PBP_FLAGS = {
    "pass": "is_pass",
    "rush": "is_rush",
    "qb_dropback": "qb_dropback",
    "shotgun": "shotgun",
    "no_huddle": "no_huddle",
    "penalty": "penalty",
    "two_point_attempt": "two_point_attempt",
    "timeout": "timeout",
    "goal_to_go": "goal_to_go",
    "success": "success",
}
_PBP_INTS = [
    "qtr",
    "down",
    "ydstogo",
    "yardline_100",
    "half_seconds_remaining",
    "game_seconds_remaining",
    "score_differential",
    "total_home_score",
    "total_away_score",
    "posteam_timeouts_remaining",
    "defteam_timeouts_remaining",
    "yards_gained",
    "kick_distance",
]
_PBP_KEEP = [
    "season",
    "week",
    "season_type",
    "posteam",
    "defteam",
    "play_type",
    "timeout_team",
    "ep",
    "epa",
    "wp",
    "wpa",
    "xpass",
    "field_goal_result",
]

_FTN_COLUMNS = [
    "qb_location",
    "n_offense_backfield",
    "n_defense_box",
    "is_motion",
    "is_play_action",
    "is_rpo",
    "is_screen_pass",
    "n_blitzers",
    "n_pass_rushers",
]
_PART_COLUMNS = [
    "offense_personnel",
    "offense_formation",
    "defense_man_zone",
    "defense_coverage",
    "was_pressure",
]

_POSITION_COUNT = re.compile(r"(\d+)\s+([A-Z]+)")


def personnel_code(raw: str | None) -> str | None:
    """``"1 C, 2 G, 1 QB, 1 RB, 2 T, 1 TE, 3 WR"`` -> ``"11"`` (backs, then tight ends).

    Fullbacks count as backs, the usual convention (21 personnel = RB + FB + TE).
    Anything without a position list is unknown, not "00".
    """
    if not raw:
        return None
    counts: dict[str, int] = {}
    for n, pos in _POSITION_COUNT.findall(raw):
        counts[pos] = counts.get(pos, 0) + int(n)
    if not counts:
        return None
    backs = counts.get("RB", 0) + counts.get("FB", 0)
    return f"{backs}{counts.get('TE', 0)}"


def build_games(schedules: pl.DataFrame) -> pl.DataFrame:
    return schedules.select(
        pl.col("game_id"),
        pl.col("season").cast(pl.Int32),
        pl.col("game_type"),
        pl.col("week").cast(pl.Int32),
        pl.col("gameday").str.to_date(),
        pl.col("home_team"),
        pl.col("away_team"),
        pl.col("home_score").cast(pl.Int32),
        pl.col("away_score").cast(pl.Int32),
        pl.col("spread_line").cast(pl.Float64),
        pl.col("total_line").cast(pl.Float64),
        pl.col("roof"),
        pl.col("home_coach"),
        pl.col("away_coach"),
    )


def build_plays(
    pbp: pl.DataFrame, ftn: pl.DataFrame | None, participation: pl.DataFrame | None
) -> pl.DataFrame:
    """One row per pbp play, left-joined to FTN charting and participation."""
    plays = pbp.select(
        pl.col("game_id"),
        pl.col("play_id").cast(pl.Int32),
        *[pl.col(c) for c in _PBP_KEEP],
        *[pl.col(c).cast(pl.Int32) for c in _PBP_INTS],
        *[(pl.col(src) == 1).alias(dst) for src, dst in _PBP_FLAGS.items()],
        pl.col("desc").alias("description"),
    ).with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))

    if ftn is not None:
        charting = ftn.select(
            pl.col("nflverse_game_id").alias("game_id"),
            pl.col("nflverse_play_id").cast(pl.Int32).alias("play_id"),
            # "0" is FTN's "not charted" (kicks, penalties before the snap).
            pl.when(pl.col("qb_location").is_in(["S", "U", "P"]))
            .then(pl.col("qb_location"))
            .alias("qb_location"),
            *[pl.col(c) for c in _FTN_COLUMNS if c != "qb_location"],
            pl.lit(True).alias("ftn_charted"),
        ).unique(subset=["game_id", "play_id"], keep="first")
        plays = plays.join(charting, on=["game_id", "play_id"], how="left")
    else:
        plays = plays.with_columns(
            pl.lit(None, dtype=pl.String).alias("qb_location"),
            *[
                pl.lit(None, dtype=pl.Boolean if c.startswith("is_") else pl.Int32).alias(c)
                for c in _FTN_COLUMNS
                if c != "qb_location"
            ],
            pl.lit(None, dtype=pl.Boolean).alias("ftn_charted"),
        )

    if participation is not None:
        part = participation.select(
            pl.col("nflverse_game_id").alias("game_id"),
            pl.col("play_id").cast(pl.Int32),
            pl.col("offense_personnel")
            .map_elements(personnel_code, return_dtype=pl.String)
            .alias("offense_personnel"),
            pl.col("offense_formation"),
            pl.col("defense_man_zone_type")
            .str.replace("_COVERAGE", "")
            .replace("", None)
            .alias("defense_man_zone"),
            pl.col("defense_coverage_type").alias("defense_coverage"),
            pl.col("was_pressure"),
            pl.lit(True).alias("has_participation"),
        ).unique(subset=["game_id", "play_id"], keep="first")
        plays = plays.join(part, on=["game_id", "play_id"], how="left")
    else:
        plays = plays.with_columns(
            *[
                pl.lit(None, dtype=pl.Boolean if c == "was_pressure" else pl.String).alias(c)
                for c in _PART_COLUMNS
            ],
            pl.lit(None, dtype=pl.Boolean).alias("has_participation"),
        )

    return plays.with_columns(
        pl.col("ftn_charted").fill_null(False),
        pl.col("has_participation").fill_null(False),
    )
