"""M5: how a defense plays, from FTN charting and play-by-play.

Everything here is what a defense *did*, measured on regular-season scrimmage
snaps the FTN charters saw. Definitions, stated once:

- **Blitz**: five or more pass rushers on a dropback. FTN's ``n_blitzers`` is
  exactly ``n_pass_rushers >= 5`` in this data, so the report uses the rusher
  count and says so.
- **Light box**: six or fewer defenders in the box at the snap; **heavy**: eight+.
- **EPA allowed**: the offense's expected points added, so higher is worse for
  the defense.

Coverage (man/zone, shell) comes only from nflverse participation, which is
published after the season; it is reported from the last published season, with
the head coach for both seasons so a staff change is visible.
"""

from __future__ import annotations

import pandas as pd
from sqlalchemy import Engine, text

from jax.analytics.features import down_group, look_label

_QUERY = """
SELECT p.game_id, p.play_id, p.season, p.week, g.gameday, p.posteam, p.defteam,
       p.down, p.ydstogo, p.qb_dropback, p.is_rush, p.epa, p.success,
       p.qb_location, p.n_offense_backfield, p.is_motion,
       p.n_pass_rushers, p.n_defense_box, p.half_seconds_remaining, p.wp
FROM plays p JOIN games g ON g.game_id = p.game_id
WHERE p.season = :season AND p.season_type = 'REG'
  AND p.play_type IN ('pass', 'run') AND p.down IS NOT NULL
  AND NOT p.two_point_attempt AND p.ftn_charted
"""


def load(engine: Engine, season: int) -> pd.DataFrame:
    df = pd.read_sql(text(_QUERY), engine, params={"season": season})
    return prepare(df)


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["gameday"] = pd.to_datetime(df["gameday"])
    df["dropback"] = df["qb_dropback"].astype(bool)
    df["blitz"] = (df["n_pass_rushers"] >= 5).where(df["dropback"])
    df["light_box"] = df["n_defense_box"] <= 6
    df["heavy_box"] = df["n_defense_box"] >= 8
    df["success"] = df["success"].astype(float)
    df["down_group"] = down_group(df["down"], df["ydstogo"])
    df["look"] = look_label(
        df["qb_location"], df["n_offense_backfield"], df["is_motion"].astype("float64")
    )
    return df


#: Metrics in report order: column, label, which way is good *for the defense*.
METRICS: list[tuple[str, str, str]] = [
    ("epa_pass", "EPA allowed per dropback", "low"),
    ("epa_rush", "EPA allowed per run", "low"),
    ("success_allowed", "Success rate allowed", "low"),
    ("blitz_rate", "Blitz rate (5+ rushers)", "neutral"),
    ("light_box_rate", "Light box (6 or fewer)", "neutral"),
    ("heavy_box_vs_run", "Heavy box (8+) on runs", "neutral"),
]


def summarize(g: pd.DataFrame) -> dict[str, float]:
    """The metrics for any slice of snaps (a team, a down group, a look, a game)."""
    drop, rush = g[g["dropback"]], g[~g["dropback"]]
    return {
        "snaps": float(len(g)),
        "dropbacks": float(len(drop)),
        "epa_pass": float(drop["epa"].mean()) if len(drop) else float("nan"),
        "epa_rush": float(rush["epa"].mean()) if len(rush) else float("nan"),
        "success_allowed": float(g["success"].mean()) if len(g) else float("nan"),
        "blitz_rate": float(drop["blitz"].mean()) if len(drop) else float("nan"),
        "rushers": float(drop["n_pass_rushers"].mean()) if len(drop) else float("nan"),
        "box": float(g["n_defense_box"].mean()) if len(g) else float("nan"),
        "light_box_rate": float(g["light_box"].mean()) if len(g) else float("nan"),
        "heavy_box_vs_run": float(rush["heavy_box"].mean()) if len(rush) else float("nan"),
    }


def team_table(df: pd.DataFrame) -> pd.DataFrame:
    """One row per defense with every metric and its rank of 32.

    Rank 1 is the *best defense* for EPA and success (least allowed); for the
    neutral style metrics (blitz, box) rank 1 is simply the most.
    """
    table = pd.DataFrame({team: summarize(g) for team, g in df.groupby("defteam")}).T
    for col, _, good in METRICS:
        ascending = good == "low"
        # A defense with no snaps of a kind has no rate, so no rank (not a last place).
        table[f"rank_{col}"] = table[col].rank(ascending=ascending, method="min").astype("Int64")
    return table


def league(df: pd.DataFrame) -> dict[str, float]:
    """The league-wide figure: every snap counted once, so it is not an average of averages."""
    return summarize(df)


def by_down(df: pd.DataFrame, team: str) -> pd.DataFrame:
    rows = []
    for dg, g in df.groupby("down_group"):
        rows.append(
            {
                "down_group": dg,
                **{f"team_{k}": v for k, v in summarize(g[g["defteam"] == team]).items()},
                **{f"league_{k}": v for k, v in summarize(g).items()},
            }
        )
    return pd.DataFrame(rows)


def vs_looks(df: pd.DataFrame, team: str, looks: list[str]) -> pd.DataFrame:
    """How ``team`` defends each look, against how the league defends it."""
    rows = []
    for look in looks:
        g = df[df["look"] == look]
        rows.append(
            {
                "look": look,
                **{f"team_{k}": v for k, v in summarize(g[g["defteam"] == team]).items()},
                **{f"league_{k}": v for k, v in summarize(g).items()},
            }
        )
    return pd.DataFrame(rows)


def coverage(engine: Engine, team: str, season: int) -> pd.DataFrame:
    """Coverage shells on ``team``'s defensive dropbacks in a published season."""
    sql = """
        SELECT defense_man_zone AS man_zone, defense_coverage AS shell, COUNT(*) AS n
        FROM plays
        WHERE season = :season AND season_type = 'REG' AND defteam = :team
          AND qb_dropback AND has_participation AND defense_coverage IS NOT NULL
          AND defense_coverage NOT IN ('BLOWN', 'COMBO')
        GROUP BY defense_man_zone, defense_coverage
    """
    return pd.read_sql(text(sql), engine, params={"season": season, "team": team})


def coverage_league(engine: Engine, season: int) -> pd.DataFrame:
    sql = """
        SELECT defense_coverage AS shell, COUNT(*) AS n FROM plays
        WHERE season = :season AND season_type = 'REG' AND qb_dropback AND has_participation
          AND defense_coverage IS NOT NULL AND defense_coverage NOT IN ('BLOWN', 'COMBO')
        GROUP BY defense_coverage
    """
    return pd.read_sql(text(sql), engine, params={"season": season})


def last_published_coverage_season(engine: Engine) -> int | None:
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT MAX(season) FROM plays"
                " WHERE has_participation AND defense_coverage IS NOT NULL"
            )
        ).scalar()
    return int(row) if row is not None else None


def head_coach(engine: Engine, team: str, season: int) -> str | None:
    sql = """
        SELECT CASE WHEN home_team = :team THEN home_coach ELSE away_coach END
        FROM games WHERE season = :season AND game_type = 'REG'
          AND (home_team = :team OR away_team = :team)
        ORDER BY gameday DESC LIMIT 1
    """
    with engine.connect() as conn:
        row = conn.execute(text(sql), {"team": team, "season": season}).scalar()
    return str(row) if row else None
