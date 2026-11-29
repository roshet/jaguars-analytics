"""M5: the weekly opponent report: how a defense plays, set against the Jaguars' looks.

One page per opponent, printable on two US Letter sheets. Every number is what
the defense did this season on FTN-charted snaps, beside the league figure for
the same slice. Coverage is from the last *published* season and says whose
staff it was.
"""

from __future__ import annotations

import math
from datetime import date, datetime

import pandas as pd
from pydantic import BaseModel, Field
from sqlalchemy import Engine, text

from jax.analytics import defense
from jax.reports.self_scout import DOWN_ORDER

#: nflverse abbreviation -> name. Plain text only: no logos or marks anywhere.
TEAM_NAMES = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
    "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
    "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys",
    "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
    "KC": "Kansas City Chiefs", "LA": "Los Angeles Rams", "LAC": "Los Angeles Chargers",
    "LV": "Las Vegas Raiders", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
    "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
    "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
    "SEA": "Seattle Seahawks", "SF": "San Francisco 49ers", "TB": "Tampa Bay Buccaneers",
    "TEN": "Tennessee Titans", "WAS": "Washington Commanders",
}  # fmt: skip
LOOKS_SHOWN = 6

_SHELLS = {
    "COVER_0": "Cover 0", "COVER_1": "Cover 1", "COVER_2": "Cover 2", "2_MAN": "2-Man",
    "COVER_3": "Cover 3", "COVER_4": "Cover 4 (quarters)", "COVER_6": "Cover 6",
    "COVER_9": "Cover 9",
}  # fmt: skip


def _f(x: float) -> float | None:
    """JSON-safe: a slice with no snaps has no rate, not a rate of zero."""
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 4)


class Game(BaseModel):
    week: int
    gameday: date
    jax_home: bool


class Tile(BaseModel):
    key: str
    label: str
    value: float | None
    league: float | None
    rank: int | None
    good: str = Field(
        description='"low": lower is better for the defense; "neutral": style, no better'
    )


class Split(BaseModel):
    """One slice (a down group or a look): the opponent's defense against the league's."""

    label: str
    snaps: int
    dropbacks: int
    blitz_rate: float | None
    league_blitz_rate: float | None
    box: float | None
    league_box: float | None
    light_box_rate: float | None
    league_light_box_rate: float | None
    epa_pass: float | None
    league_epa_pass: float | None
    epa_rush: float | None
    league_epa_rush: float | None
    jax_snaps: int | None = Field(default=None, description="How often the Jaguars ran this look")
    jax_tell: bool = False


class Meeting(BaseModel):
    week: int
    gameday: date
    jax_score: int
    opp_score: int
    jax_plays: int
    jax_pass_rate: float
    jax_epa_play: float | None
    blitz_rate: float | None
    light_box_rate: float | None


class Shell(BaseModel):
    shell: str
    share: float
    league_share: float


class Coverage(BaseModel):
    season: int
    coach: str | None
    dropbacks: int
    man_rate: float
    league_man_rate: float
    shells: list[Shell]


class OpponentReport(BaseModel):
    team: str
    name: str
    season: int
    built_at: datetime
    data_through: date
    game: Game | None = Field(description="The next Jaguars game against this team, if scheduled")
    coach: str | None
    coach_last_season: str | None
    coach_changed: bool
    snaps: int
    teams_in_league: int
    tiles: list[Tile]
    by_down: list[Split]
    vs_jaguars_looks: list[Split]
    meetings: list[Meeting]
    coverage: Coverage | None


def next_opponent(engine: Engine, team: str, season: int) -> tuple[str, Game] | None:
    """The team's first unplayed regular-season game."""
    sql = """
        SELECT week, gameday, home_team, away_team FROM games
        WHERE season = :season AND game_type = 'REG' AND home_score IS NULL
          AND (home_team = :team OR away_team = :team)
        ORDER BY gameday LIMIT 1
    """
    with engine.connect() as conn:
        row = conn.execute(text(sql), {"season": season, "team": team}).first()
    if row is None:
        return None
    week, gameday, home, away = row
    opp = away if home == team else home
    return opp, Game(week=int(week), gameday=pd.Timestamp(gameday).date(), jax_home=home == team)


def _upcoming(engine: Engine, team: str, opp: str, season: int) -> Game | None:
    sql = """
        SELECT week, gameday, home_team FROM games
        WHERE season = :season AND game_type = 'REG' AND home_score IS NULL
          AND ((home_team = :team AND away_team = :opp) OR (home_team = :opp AND away_team = :team))
        ORDER BY gameday LIMIT 1
    """
    with engine.connect() as conn:
        row = conn.execute(text(sql), {"season": season, "team": team, "opp": opp}).first()
    if row is None:
        return None
    return Game(week=int(row[0]), gameday=pd.Timestamp(row[1]).date(), jax_home=row[2] == team)


def _split(label: str, team: dict[str, float], lg: dict[str, float]) -> Split:
    return Split(
        label=label,
        snaps=int(team["snaps"]),
        dropbacks=int(team["dropbacks"]),
        blitz_rate=_f(team["blitz_rate"]),
        league_blitz_rate=_f(lg["blitz_rate"]),
        box=_f(team["box"]),
        league_box=_f(lg["box"]),
        light_box_rate=_f(team["light_box_rate"]),
        league_light_box_rate=_f(lg["light_box_rate"]),
        epa_pass=_f(team["epa_pass"]),
        league_epa_pass=_f(lg["epa_pass"]),
        epa_rush=_f(team["epa_rush"]),
        league_epa_rush=_f(lg["epa_rush"]),
    )


def _meetings(engine: Engine, df: pd.DataFrame, me: str, opp: str, season: int) -> list[Meeting]:
    sql = """
        SELECT game_id, week, gameday, home_team, home_score, away_score FROM games
        WHERE season = :season AND game_type = 'REG' AND home_score IS NOT NULL
          AND ((home_team = :me AND away_team = :opp) OR (home_team = :opp AND away_team = :me))
        ORDER BY gameday
    """
    with engine.connect() as conn:
        games = conn.execute(text(sql), {"season": season, "me": me, "opp": opp}).all()
    out = []
    for game_id, week, gameday, home, hs, aw in games:
        g = df[(df["game_id"] == game_id) & (df["posteam"] == me)]
        if g.empty:
            continue
        s = defense.summarize(g)
        out.append(
            Meeting(
                week=int(week),
                gameday=pd.Timestamp(gameday).date(),
                jax_score=int(hs if home == me else aw),
                opp_score=int(aw if home == me else hs),
                jax_plays=len(g),
                jax_pass_rate=round(float(g["dropback"].mean()), 4),
                jax_epa_play=_f(float(g["epa"].mean())),
                blitz_rate=_f(s["blitz_rate"]),
                light_box_rate=_f(s["light_box_rate"]),
            )
        )
    return out


def _coverage(engine: Engine, opp: str) -> Coverage | None:
    season = defense.last_published_coverage_season(engine)
    if season is None:
        return None
    team, lg = defense.coverage(engine, opp, season), defense.coverage_league(engine, season)
    if team.empty:
        return None
    total, lg_total = team["n"].sum(), lg["n"].sum()
    by_shell = team.groupby("shell")["n"].sum()
    lg_shell = lg.set_index("shell")["n"]
    shells = [
        Shell(
            shell=_SHELLS.get(shell, shell.replace("_", " ").title()),
            share=round(float(n / total), 4),
            league_share=round(float(lg_shell.get(shell, 0) / lg_total), 4),
        )
        for shell, n in by_shell.sort_values(ascending=False).items()
    ]
    # Man share from the shells (the man/zone flag is blank on some charted snaps).
    man = {"COVER_0", "COVER_1", "2_MAN"}
    return Coverage(
        season=season,
        coach=defense.head_coach(engine, opp, season),
        dropbacks=int(total),
        man_rate=round(float(by_shell[by_shell.index.isin(man)].sum() / total), 4),
        league_man_rate=round(float(lg_shell[lg_shell.index.isin(man)].sum() / lg_total), 4),
        shells=shells,
    )


def build(
    engine: Engine,
    df: pd.DataFrame,
    me: str,
    opp: str,
    season: int,
    built_at: datetime,
    *,
    jax_looks: list[str],
    tell_looks: set[str],
) -> OpponentReport:
    """``df`` is ``defense.load(engine, season)``; ``jax_looks``: the Jaguars' most-used looks."""
    table = defense.team_table(df)
    lg = defense.league(df)
    row = table.loc[opp]
    tiles = [
        Tile(
            key=col,
            label=label,
            value=_f(row[col]),
            league=_f(lg[col]),
            rank=None if pd.isna(row[f"rank_{col}"]) else int(row[f"rank_{col}"]),
            good=good,
        )
        for col, label, good in defense.METRICS
    ]

    downs = defense.by_down(df, opp).set_index("down_group")
    by_down = [
        _split(
            dg,
            {k.removeprefix("team_"): v for k, v in downs.loc[dg].items() if k.startswith("team_")},
            {
                k.removeprefix("league_"): v
                for k, v in downs.loc[dg].items()
                if k.startswith("league_")
            },
        )
        for dg in DOWN_ORDER
        if dg in downs.index and downs.loc[dg, "team_snaps"] > 0
    ]

    mine = df[df["posteam"] == me]
    looks = defense.vs_looks(df, opp, jax_looks).set_index("look")
    vs_looks = []
    for look in jax_looks:
        r = looks.loc[look]
        split = _split(
            look,
            {k.removeprefix("team_"): v for k, v in r.items() if k.startswith("team_")},
            {k.removeprefix("league_"): v for k, v in r.items() if k.startswith("league_")},
        )
        split.jax_snaps = int((mine["look"] == look).sum())
        split.jax_tell = look in tell_looks
        vs_looks.append(split)

    coach = defense.head_coach(engine, opp, season)
    coverage = _coverage(engine, opp)
    last = defense.head_coach(engine, opp, coverage.season) if coverage else None
    return OpponentReport(
        team=opp,
        name=TEAM_NAMES.get(opp, opp),
        season=season,
        built_at=built_at,
        data_through=df["gameday"].max().date(),
        game=_upcoming(engine, me, opp, season),
        coach=coach,
        coach_last_season=last,
        coach_changed=bool(coach and last and coach != last),
        snaps=int(row["snaps"]),
        teams_in_league=len(table),
        tiles=tiles,
        by_down=by_down,
        vs_jaguars_looks=vs_looks,
        meetings=_meetings(engine, df, me, opp, season),
        coverage=coverage,
    )
