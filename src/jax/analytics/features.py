"""The plays the predictability model sees, and what it may know about them.

Only what the defense can see *before the snap* is a feature: the situation and
the offense's look. Anything decided or revealed at the snap (play-action, RPO,
screen, blitzers, pressure) would leak the answer and is excluded. Personnel and
formation are excluded too: nflverse publishes them after the season, so the
in-season model could not use them (see the ``participation_published`` audit).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import Engine

SITUATION = [
    "down",
    "ydstogo",
    "yardline_100",
    "score_differential",
    "half_seconds_remaining",
    "qtr",
    "posteam_timeouts_remaining",
    "goal_to_go",
    "wp",
]
LOOK = ["qb_location", "n_offense_backfield", "is_motion", "no_huddle", "n_defense_box"]
FEATURES = SITUATION + LOOK
BASELINE = ["down", "ydstogo"]

_QUERY = """
SELECT p.game_id, p.play_id, p.season, p.week, g.gameday, p.posteam, p.defteam,
       p.down, p.ydstogo, p.yardline_100, p.score_differential, p.half_seconds_remaining,
       p.qtr, p.posteam_timeouts_remaining, p.goal_to_go, p.wp, p.xpass,
       p.qb_location, p.n_offense_backfield, p.is_motion, p.no_huddle, p.n_defense_box,
       p.qb_dropback, p.description
FROM plays p JOIN games g ON g.game_id = p.game_id
WHERE p.play_type IN ('pass', 'run')
  AND p.down IS NOT NULL
  AND p.season_type = 'REG'
  AND NOT p.two_point_attempt
"""


def load_snaps(engine: Engine) -> pd.DataFrame:
    """Regular-season scrimmage snaps with the called play (dropback = pass) as ``y``."""
    df = pd.read_sql(_QUERY, engine)
    return prepare(df)


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["y"] = df["qb_dropback"].astype(int)
    df["gameday"] = pd.to_datetime(df["gameday"])
    df["qb_location"] = pd.Categorical(df["qb_location"], categories=["S", "U", "P"])
    for col in ("goal_to_go", "is_motion", "no_huddle"):
        # Nullable: an uncharted play's motion is unknown, which LightGBM handles as missing.
        df[col] = df[col].astype("float64")
    df["down_group"] = down_group(df["down"], df["ydstogo"])
    df["look"] = look_label(df["qb_location"], df["n_offense_backfield"], df["is_motion"])
    df["neutral"] = is_neutral(df)
    return df.sort_values(["season", "gameday", "game_id", "play_id"]).reset_index(drop=True)


def down_group(down: pd.Series, ydstogo: pd.Series) -> pd.Series:
    """The down-and-distance buckets a coordinator calls by."""
    dist = np.select([ydstogo <= 3, ydstogo <= 6], ["short", "medium"], "long")
    first = np.where(ydstogo == 10, "1st & 10", "1st & other")
    ordinal = down.map({2: "2nd", 3: "3rd", 4: "4th"})
    later = ordinal.astype(str) + " & " + pd.Series(dist, index=down.index)
    return pd.Series(np.where(down == 1, first, later), index=down.index)


_ALIGNMENT = {"S": "Shotgun", "U": "Under center", "P": "Pistol"}


def _backs(n: float) -> str | None:
    if pd.isna(n):
        return None
    if n == 0:
        return "empty"
    return "1 back" if n == 1 else "2+ backs"


def look_label(qb_location: pd.Series, backfield: pd.Series, motion: pd.Series) -> pd.Series:
    """``"Shotgun, 1 back, motion"``; ``None`` when the play was not charted."""
    align = qb_location.astype(object).map(_ALIGNMENT)
    backs = backfield.map(_backs)
    mot = motion.map(lambda m: None if pd.isna(m) else ("motion" if m else "no motion"))
    label = align + ", " + backs + ", " + mot
    return label.where(align.notna() & backs.notna() & mot.notna())


def is_neutral(df: pd.DataFrame) -> pd.Series:
    """Snaps where the call is a choice: not the last two minutes of a half, not garbage time.

    The model sees every snap (it knows the clock and score). Tells are drawn from
    neutral snaps only, where a tendency is a habit, not a necessity.
    """
    return (df["half_seconds_remaining"] > 120) & df["wp"].between(0.05, 0.95)
