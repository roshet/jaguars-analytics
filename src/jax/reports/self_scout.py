"""M4: the self-scout page's data, built from a saved model run.

The page answers three questions, in order:

1. How readable is this offense? (rank by league habits and with film, by season)
2. Where does it tip its hand? (the tells: departures from the league's expectation)
3. Is it getting more or less predictable? (game by game, pass rate vs expected)

The Pydantic models are the contract with the web app: ``jax export schema``
writes their JSON schema and ``npm run gen:types`` turns it into TypeScript.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field

from jax.analytics.features import is_neutral
from jax.analytics.predictability import ModelRun, shrunk_rate, team_table, tells

#: Down groups in the order a coordinator reads them.
DOWN_ORDER = [
    "1st & 10",
    "1st & other",
    "2nd & short",
    "2nd & medium",
    "2nd & long",
    "3rd & short",
    "3rd & medium",
    "3rd & long",
    "4th & short",
    "4th & medium",
    "4th & long",
]
#: How many looks the heatmap shows: the team's most-used, the rest are too thin to read.
HEATMAP_LOOKS = 6
MIN_TELL_SNAPS = 15
MAX_TELLS = 10


class Readability(BaseModel):
    season: int
    snaps: int
    pass_rate: float
    rank_league: int = Field(description="1 = most readable of 32 by league-wide habits")
    rank_film: int = Field(
        description="1 = most readable of 32 once its own earlier games are known"
    )
    accuracy_league: float
    film_gain: float = Field(description="Log-loss the offense's own film saves over league habits")


class Tell(BaseModel):
    down_group: str
    look: str
    snaps: int
    passes: int
    observed: float
    estimate: float = Field(description="Pass rate shrunk toward the league expectation")
    low: float
    high: float
    expected: float = Field(description="What the league model expected on these exact snaps")
    departs: bool = Field(description="The league expectation is outside the 80% interval")
    p_chance: float = Field(description="How often league-odds calls would stray this far")
    p_adjusted: float = Field(description="p_chance corrected for every bucket tested (Holm)")
    status: Literal["tell", "watch", "none"]
    lean: str  # "pass" | "run"
    sentence: str


class Cell(BaseModel):
    down_group: str
    look: str
    snaps: int
    observed: float
    expected: float
    estimate: float = Field(description="Shrunk like a tell's estimate; the heatmap tints by this")


class GameRow(BaseModel):
    week: int
    gameday: date
    opponent: str
    home: bool
    snaps: int
    pass_rate: float
    expected: float
    accuracy_league: float


class SelfScoutReport(BaseModel):
    team: str
    season: int
    built_at: datetime
    data_through: date
    games: int
    snaps: int
    neutral_snaps: int
    buckets_tested: int = Field(
        description="Buckets with enough snaps to test; the tells' correction is for this many"
    )
    teams_in_league: int
    league_median_accuracy: float = Field(
        description="Median across teams this season, so one team's accuracy has a yardstick"
    )
    readability: list[Readability]
    tells: list[Tell]
    looks: list[str] = Field(description="Heatmap columns, most-used first")
    down_groups: list[str] = Field(description="Heatmap rows, in down order")
    heatmap: list[Cell]
    by_game: list[GameRow]
    k: float


def _pct(x: float) -> str:
    return f"{x:.0%}"


def sentence(t: pd.Series) -> str:
    """``"1st & 10, shotgun, 1 back, no motion: 88% pass on 25 snaps (league expects 60%)."``"""
    look = t["look"][0].lower() + t["look"][1:]
    return (
        f"{t['down_group']}, {look}: {_pct(t['observed'])} pass on {int(t['snaps'])} snaps "
        f"(league expects {_pct(t['expected'])})."
    )


def build(run: ModelRun, team: str, season: int, built_at: datetime) -> SelfScoutReport:
    snaps = run.snaps
    mine = snaps[(snaps["posteam"] == team) & (snaps["season"] == season)]
    if mine.empty:
        raise ValueError(f"no {team} snaps in {season}")
    neutral = mine[is_neutral(mine) & mine["look"].notna()]

    table = team_table(run)
    readability = [
        Readability(
            season=int(r.season),
            snaps=int(r.snaps),
            pass_rate=float(r.pass_rate),
            rank_league=int(r.rank_league),
            rank_film=int(r.rank_film),
            accuracy_league=float(r.accuracy_league),
            film_gain=float(r.film_gain),
        )
        for r in table[table["team"] == team].sort_values("season").itertuples()
    ]

    found = tells(run, team, season, min_snaps=MIN_TELL_SNAPS)
    tell_rows = [
        Tell(
            down_group=t["down_group"],
            look=t["look"],
            snaps=int(t["snaps"]),
            passes=int(t["passes"]),
            observed=round(float(t["observed"]), 4),
            estimate=round(float(t["estimate"]), 4),
            low=round(float(t["low"]), 4),
            high=round(float(t["high"]), 4),
            expected=round(float(t["expected"]), 4),
            departs=bool(t["departs"]),
            p_chance=round(float(t["p_chance"]), 4),
            p_adjusted=round(float(t["p_adjusted"]), 4),
            status=t["status"],
            lean=str(t["lean"]),
            sentence=sentence(t),
        )
        for _, t in found.head(MAX_TELLS).iterrows()
    ]

    looks = neutral["look"].value_counts().head(HEATMAP_LOOKS).index.tolist()
    cells = (
        neutral[neutral["look"].isin(looks)]
        .groupby(["down_group", "look"])
        .agg(
            snaps=("y", "size"),
            passes=("y", "sum"),
            observed=("y", "mean"),
            expected=("p_league", "mean"),
        )
        .reset_index()
    )
    cells["estimate"] = shrunk_rate(cells["passes"], cells["snaps"], cells["expected"], run.k)
    present = set(cells["down_group"])
    heatmap = [
        Cell(
            down_group=c.down_group,
            look=c.look,
            snaps=int(c.snaps),
            observed=round(float(c.observed), 4),
            expected=round(float(c.expected), 4),
            estimate=round(float(c.estimate), 4),
        )
        for c in cells.itertuples()
    ]

    by_game = []
    for game_id, g in neutral.groupby("game_id", sort=False):
        opponent = g["defteam"].iloc[0]
        by_game.append(
            GameRow(
                week=int(g["week"].iloc[0]),
                gameday=g["gameday"].iloc[0].date(),
                opponent=opponent,
                home=str(game_id).endswith(f"_{team}"),
                snaps=len(g),
                pass_rate=round(float(g["y"].mean()), 4),
                expected=round(float(g["p_league"].mean()), 4),
                accuracy_league=round(
                    float(((g["p_league"] > 0.5) == g["y"].astype(bool)).mean()), 4
                ),
            )
        )
    by_game.sort(key=lambda r: r.week)

    return SelfScoutReport(
        team=team,
        season=season,
        built_at=built_at,
        data_through=mine["gameday"].max().date(),
        games=int(mine["game_id"].nunique()),
        snaps=len(mine),
        neutral_snaps=len(neutral),
        buckets_tested=len(found),
        teams_in_league=int(table[table["season"] == season]["team"].nunique()),
        league_median_accuracy=round(
            float(table[table["season"] == season]["accuracy_league"].median()), 4
        ),
        readability=readability,
        tells=tell_rows,
        looks=looks,
        down_groups=[d for d in DOWN_ORDER if d in present],
        heatmap=heatmap,
        by_game=by_game,
        k=run.k,
    )
