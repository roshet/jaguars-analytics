"""M6: the game-management page's data, from a saved decision audit.

Every regular-season 4th down the team faced this season, valued three ways (go,
field goal, punt), with the season totals set against the league's.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from jax.analytics.decisions import CLOSE_CALL

Choice = Literal["go", "fg", "punt"]
_CHOICE = {"go": "go", "field_goal": "fg", "punt": "punt"}


class Decision(BaseModel):
    week: int
    opponent: str
    qtr: int
    clock: str = Field(description='Time left in the quarter, "12:41"')
    margin: int = Field(description="The team's lead (negative: trailing) before the snap")
    down: int
    ydstogo: int
    yardline_100: int
    field: str = Field(description='"own 25", "opp 42", "midfield"')
    choice: Choice
    best: Choice
    wp_go: float | None
    wp_fg: float | None
    wp_punt: float | None
    p_convert: float | None
    p_make: float | None
    cost: float = Field(description="Win probability the choice gave up against the best option")
    edge: float = Field(description="How far the best option was ahead of the next one")
    verdict: Literal["agree", "close", "disagree"]
    description: str


class GameRow(BaseModel):
    week: int
    gameday: date
    opponent: str
    decisions: int
    against: int
    cost: float


class TeamRow(BaseModel):
    team: str
    decisions: int
    cost: float
    go_rate_when_go: float | None = Field(
        description="Went for it when the model favoured going by 1+ point"
    )
    rank_cost: int = Field(description="1 = least win probability given up")


class DecisionReport(BaseModel):
    team: str
    season: int
    built_at: datetime
    data_through: date
    close_call: float
    decisions: int
    agree: int
    close: int
    against: int
    cost: float
    go_rate_when_go: float | None
    league_go_rate_when_go: float | None
    rank_cost: int
    rank_go_rate: int | None = Field(description="1 = goes for it most often when it should")
    teams_in_league: int
    by_game: list[GameRow]
    biggest: list[Decision] = Field(
        description="The calls the model disagreed with, costliest first"
    )
    all: list[Decision]
    league: list[TeamRow]


def _clock(qtr: int, game_seconds: float) -> str:
    in_quarter = int(game_seconds - (4 - qtr) * 900)
    return f"{in_quarter // 60}:{in_quarter % 60:02d}"


def _field(yardline_100: int) -> str:
    if yardline_100 == 50:
        return "midfield"
    return f"opp {yardline_100}" if yardline_100 < 50 else f"own {100 - yardline_100}"


def _opt(x: float) -> float | None:
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 4)


def _go_rate(rows: pd.DataFrame) -> float | None:
    should = rows[(rows["best"] == "go") & (rows["edge"] >= CLOSE_CALL)]
    return round(float((should["choice"] == "go").mean()), 4) if len(should) else None


def build(fourth: pd.DataFrame, team: str, season: int, built_at: datetime) -> DecisionReport:
    """``fourth`` is ``decisions.load_saved`` output (every team, every season)."""
    year = fourth[fourth["season"] == season].copy()
    mine = year[year["posteam"] == team].sort_values(
        ["week", "game_seconds_remaining"], ascending=[True, False]
    )
    if mine.empty:
        raise ValueError(f"no {team} 4th downs in {season}")

    def decision(r: pd.Series) -> Decision:
        return Decision(
            week=int(r["week"]),
            opponent=str(r["defteam"]),
            qtr=int(r["qtr"]),
            clock=_clock(int(r["qtr"]), float(r["game_seconds_remaining"])),
            margin=int(r["score_differential"]),
            down=int(r["down"]),
            ydstogo=int(r["ydstogo"]),
            yardline_100=int(r["yardline_100"]),
            field=_field(int(r["yardline_100"])),
            choice=_CHOICE[r["choice"]],
            best=r["best"],
            wp_go=_opt(r["wp_go"]),
            wp_fg=_opt(r["wp_fg"]),
            wp_punt=_opt(r["wp_punt"]),
            p_convert=_opt(r["p_convert"]),
            p_make=_opt(r["p_make"]),
            cost=round(float(r["cost"]), 4),
            edge=round(float(r["edge"]), 4),
            verdict=r["verdict"],
            description=str(r["description"] or ""),
        )

    league_rows = []
    for t, g in year.groupby("posteam"):
        league_rows.append(
            {
                "team": t,
                "decisions": len(g),
                "cost": float(g["cost"].sum()),
                "go_rate_when_go": _go_rate(g),
            }
        )
    league = pd.DataFrame(league_rows)
    league["rank_cost"] = league["cost"].rank(method="min").astype(int)
    league["rank_go"] = league["go_rate_when_go"].rank(ascending=False, method="min")
    me = league.set_index("team").loc[team]

    games = []
    for (week, opp), g in mine.groupby(["week", "defteam"], sort=True):
        games.append(
            GameRow(
                week=int(week),
                gameday=pd.Timestamp(g["gameday"].iloc[0]).date(),
                opponent=str(opp),
                decisions=len(g),
                against=int((g["verdict"] == "disagree").sum()),
                cost=round(float(g["cost"].sum()), 4),
            )
        )

    against = mine[mine["verdict"] == "disagree"].sort_values("cost", ascending=False)
    strong = year[(year["best"] == "go") & (year["edge"] >= CLOSE_CALL)]
    return DecisionReport(
        team=team,
        season=season,
        built_at=built_at,
        data_through=pd.Timestamp(mine["gameday"].max()).date(),
        close_call=CLOSE_CALL,
        decisions=len(mine),
        agree=int((mine["verdict"] == "agree").sum()),
        close=int((mine["verdict"] == "close").sum()),
        against=len(against),
        cost=round(float(mine["cost"].sum()), 4),
        go_rate_when_go=_go_rate(mine),
        league_go_rate_when_go=round(float((strong["choice"] == "go").mean()), 4)
        if len(strong)
        else None,
        rank_cost=int(me["rank_cost"]),
        rank_go_rate=None if pd.isna(me["rank_go"]) else int(me["rank_go"]),
        teams_in_league=len(league),
        by_game=games,
        biggest=[decision(r) for _, r in against.iterrows()],
        all=[decision(r) for _, r in mine.iterrows()],
        league=[
            TeamRow(
                team=r.team,
                decisions=int(r.decisions),
                cost=round(float(r.cost), 4),
                go_rate_when_go=None
                if pd.isna(r.go_rate_when_go)
                else round(float(r.go_rate_when_go), 4),
                rank_cost=int(r.rank_cost),
            )
            for r in league.sort_values("rank_cost").itertuples()
        ],
    )
