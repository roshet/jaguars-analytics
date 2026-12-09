"""M6: was each 4th-down and two-point decision the one that gave the best chance to win?

The audit combines four small models, each fitted leave-one-season-out with the
season in progress kept out of finished seasons' training (as in M3):

1. **Win probability** ``wp(state)``: P(the team with the ball wins) from score,
   clock, field position, down and distance, timeouts and the closing spread. A
   smooth spline model (see ``WPModel`` for why not trees), since the audit lives
   on differences between nearby, partly invented, states.
2. **Conversion** ``P(gain >= distance)`` on a 3rd or 4th down, by distance and
   field position. Third downs are included: they are the same play with far more
   samples.
3. **Field goal** ``P(make)`` by kick distance (logistic).
4. **Punt** where the receiving team starts, by the spot of the punt (empirical,
   smoothed); and where a team starts after a kickoff, by season.

Each option's win probability is the probability-weighted value of what follows:

- go: ``p * wp(first down further on, or a touchdown)``
  ``+ (1 - p) * (1 - wp(opponent takes over here))``
- field goal: ``p * (1 - wp(opponent after a kickoff, 3 points down))``
  ``+ (1 - p) * (1 - wp(opponent at the spot of the kick))``
- punt: ``1 - wp(opponent at the expected start)``

Deliberately simple where the outcome barely moves the answer (a fixed few seconds
off the clock for every option, no penalties, a failed attempt gives the ball over
at the line of scrimmage), and stated as limits on the methodology page.
Not graded: timeouts (no credible counterfactual for one) and two-point tries. A try
turns on football's key numbers late in a game (down 6 wins with a touchdown and an
extra point, down 7 only ties, down 8 needs two more), which a general win-probability
model can't learn reliably from five seasons: given one bucket per key number, this
one came out valuing up 7 below up 6 with 6:39 left.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler
from sqlalchemy import Engine

WP_FEATURES = [
    "score_differential",
    "game_seconds_remaining",
    "half_seconds_remaining",
    "qtr",
    "yardline_100",
    "down",
    "ydstogo",
    "posteam_timeouts_remaining",
    "defteam_timeouts_remaining",
    "posteam_spread",
]
#: The tree model used for the end of the game (see ``WPModel``).
_MONOTONE = {"score_differential": 1, "posteam_spread": 1, "yardline_100": -1}
TREE_PARAMS: dict[str, Any] = {
    "n_estimators": 500,
    "learning_rate": 0.05,
    "num_leaves": 63,
    "min_child_samples": 200,
    "monotone_constraints": [_MONOTONE.get(f, 0) for f in WP_FEATURES],
    "monotone_constraints_method": "advanced",
    "random_state": 0,
    "deterministic": True,
    "force_row_wise": True,
    "n_jobs": 4,
    "verbose": -1,
}
#: The blend hands over from the smooth model to the tree between these many seconds left.
HANDOVER = (480, 120)

#: Late-game margin buckets. A smooth curve can't know that 9 is two scores and 8 is one;
#: these step features, weighted to matter only as the clock runs out, teach it.
#: Coarse on purpose. Single key-number buckets (one for -7, one for -8, ...) were tried:
#: too few late-game snaps each, and the model came out non-monotone (up 7 below up 6).
LATE_BUCKETS = [(9, 99), (4, 8), (1, 3), (0, 0), (-3, -1), (-8, -4), (-99, -9)]

#: Seconds every option takes off the clock: equal for all, so it rarely decides anything.
PLAY_SECONDS = 6
#: Expected points of a touchdown including the try (league extra-point rate ~94%).
TD_POINTS = 6.94
#: A recommendation weaker than this (in win probability) is a toss-up, not a mistake.
CLOSE_CALL = 0.01

_PLAYS = """
SELECT p.game_id, p.play_id, p.season, p.week, p.season_type, p.posteam, p.defteam, p.qtr,
       p.down, p.ydstogo, p.yardline_100, p.goal_to_go, p.score_differential,
       p.game_seconds_remaining, p.half_seconds_remaining,
       p.posteam_timeouts_remaining, p.defteam_timeouts_remaining,
       p.play_type, p.yards_gained, p.two_point_attempt, p.kick_distance, p.field_goal_result,
       p.wp, p.description,
       g.home_team, g.away_team, g.home_score, g.away_score, g.spread_line, g.gameday
FROM plays p JOIN games g ON g.game_id = p.game_id
WHERE p.posteam IS NOT NULL
"""


def load(engine: Engine) -> pd.DataFrame:
    return prepare(pd.read_sql(_PLAYS, engine))


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(["game_id", "play_id"]).reset_index(drop=True)
    # Null on non-plays (timeouts, end of quarter): not a try.
    df["two_point_attempt"] = df["two_point_attempt"].fillna(False).astype(bool)
    home = df["posteam"] == df["home_team"]
    df["posteam_spread"] = np.where(home, df["spread_line"], -df["spread_line"])
    margin = np.where(
        home, df["home_score"] - df["away_score"], df["away_score"] - df["home_score"]
    )
    df["won"] = np.select([margin > 0, margin < 0], [1.0, 0.0], np.nan)  # ties and unplayed: NaN
    df["choice"] = np.select(
        [
            df["play_type"].isin(["pass", "run"]) & (df["down"] == 4),
            df["play_type"] == "punt",
            df["play_type"] == "field_goal",
        ],
        ["go", "punt", "field_goal"],
        "",
    )
    return df


# --- the four models ---------------------------------------------------------------


def wp_features(df: pd.DataFrame) -> pd.DataFrame:
    """The win-probability model's inputs, built from the raw game state.

    Smooth terms (margin, margin scaled by time elapsed as in nflfastR, field
    position and its late-game weight, spread fading with time, distance, down,
    timeouts late) go through splines; the late-game margin buckets do not.
    """
    x = df[WP_FEATURES].astype("float64")
    left = x["game_seconds_remaining"] / 3600
    elapsed = 1 - left
    m = x["score_differential"].clip(-35, 35)
    out = pd.DataFrame(
        {
            "margin": m,
            "margin_time": (m * np.exp(4 * elapsed)).clip(-300, 300),
            "yardline": x["yardline_100"],
            "yardline_late": x["yardline_100"] * np.exp(3 * elapsed),
            "spread_left": x["posteam_spread"] * left,
            "log_togo": np.log1p(x["ydstogo"].clip(1, 30)),
            "down2": (x["down"] == 2).astype(float),
            "down3": (x["down"] == 3).astype(float),
            "down4": (x["down"] == 4).astype(float),
            "timeouts_late": (x["posteam_timeouts_remaining"] - x["defteam_timeouts_remaining"])
            * np.exp(4 * elapsed)
            / 50,
            "half_left": x["half_seconds_remaining"] / 1800,
            "margin_end_of_half": m * ((x["half_seconds_remaining"] <= 120) & (x["qtr"] == 2)),
        },
        index=df.index,
    )
    late = np.exp(6 * elapsed - 6)
    for lo, hi in LATE_BUCKETS:
        out[f"late_{lo}_{hi}"] = late * m.between(lo, hi)
    return out


_SMOOTH = [
    "margin", "margin_time", "yardline", "yardline_late", "spread_left", "log_togo",
    "down2", "down3", "down4", "timeouts_late", "half_left", "margin_end_of_half",
]  # fmt: skip


def handover(game_seconds_remaining: pd.Series) -> np.ndarray:
    """Weight on the tree model: 0 until 8:00 left in the game, 1 from 2:00 left."""
    start, end = HANDOVER
    return np.clip((start - game_seconds_remaining.to_numpy(dtype=float)) / (start - end), 0, 1)


class WPModel:
    """P(the team with the ball wins) from a game state with ``WP_FEATURES``.

    Two models, blended by the clock:

    - for most of the game, a spline logistic regression (Platt-calibrated across
      seasons). The audit compares *nearby* states, and trees put steps between
      them: one tested tree valued going for two when up 6 in the first half at
      +4.8 points of win probability, where expected points say about zero; the
      spline model says +0.0.
    - in the last minutes, a monotone gradient-boosted tree. A smooth curve cannot
      learn that the leader with the ball and 1:54 left wins ~90%: the spline model
      once valued punting, down 3 at 2:00, above both going for it and a 59-yard kick.

    ``handover`` moves the weight from one to the other between 8:00 and 2:00 left.
    """

    def __init__(self) -> None:
        splines = ColumnTransformer(
            [("smooth", SplineTransformer(n_knots=8, degree=3, extrapolation="linear"), _SMOOTH)],
            remainder="passthrough",
        )
        self._base = make_pipeline(
            splines, StandardScaler(), LogisticRegression(C=1.0, max_iter=4000)
        )
        self._model: CalibratedClassifierCV | Pipeline | None = None
        self._tree = lgb.LGBMClassifier(**TREE_PARAMS)

    def fit(self, states: pd.DataFrame, won: pd.Series, seasons: pd.Series) -> WPModel:
        x, y = wp_features(states), won.astype(int)
        groups = seasons.to_numpy()
        n = len(np.unique(groups))
        if n >= 2:
            folds = list(GroupKFold(n_splits=min(3, n)).split(x, y, groups))
            self._model = CalibratedClassifierCV(self._base, method="sigmoid", cv=folds).fit(x, y)
        else:
            self._model = self._base.fit(x, y)
        self._tree.fit(states[WP_FEATURES].astype("float64"), y)
        return self

    def predict(self, states: pd.DataFrame) -> np.ndarray:
        assert self._model is not None, "fit first"
        smooth = np.asarray(self._model.predict_proba(wp_features(states)))[:, 1]
        w = handover(states["game_seconds_remaining"])
        if not w.any():
            return smooth
        tree = np.asarray(self._tree.predict_proba(states[WP_FEATURES].astype("float64")))[:, 1]
        return (1 - w) * smooth + w * tree


def fit_wp(df: pd.DataFrame, in_progress: int) -> tuple[pd.Series, dict[int, WPModel]]:
    """Out-of-season WP for every scrimmage play, and the model used for each season."""
    train_rows = (
        df["down"].notna()
        & df["won"].notna()
        & (df["qtr"] <= 4)
        & df["play_type"].isin(["pass", "run", "punt", "field_goal"])
    )
    preds = pd.Series(np.nan, index=df.index)
    models: dict[int, WPModel] = {}
    for season in sorted(df["season"].unique()):
        train = train_rows & (df["season"] != season)
        if season != in_progress:
            train &= df["season"] != in_progress
        model = WPModel().fit(df[train], df.loc[train, "won"], df.loc[train, "season"])
        models[int(season)] = model
        rows = (df["season"] == season) & df["down"].notna()
        preds[rows] = model.predict(df[rows])
    return preds, models


@dataclass(frozen=True)
class Submodels:
    """Conversion, field goal, punt and kickoff models fitted without one season."""

    convert: lgb.LGBMClassifier
    fg: LogisticRegression
    punt_start: pd.Series  # opponent's yardline_100 after a punt, by punt yardline_100 (1-99)
    kickoff_start: float  # receiving team's yardline_100 after a kickoff
    extra_gain: float  # yards beyond the line to gain on a successful conversion (median)


def _next_start(df: pd.DataFrame, rows: pd.Series, *, same_team: bool) -> pd.Series:
    """For each marked play, the yardline_100 where the receiving team's drive starts.

    nflverse lists the *kicking* team as posteam on a punt but the *receiving* team
    on a kickoff, so the drive that follows is the other team's after a punt and the
    same team's after a kickoff.
    """
    nxt = df.groupby("game_id")[["posteam", "yardline_100", "down"]].shift(-1)
    team_ok = (nxt["posteam"] == df["posteam"]) if same_team else (nxt["posteam"] != df["posteam"])
    ok = rows & team_ok & (nxt["down"] == 1)
    return nxt.loc[ok, "yardline_100"]


def fit_submodels(df: pd.DataFrame, train: pd.Series) -> Submodels:
    t = df[train]
    short = t[
        t["down"].isin([3, 4]) & t["play_type"].isin(["pass", "run"]) & ~t["two_point_attempt"]
    ]
    converted = (short["yards_gained"] >= short["ydstogo"]).astype(int)
    convert = lgb.LGBMClassifier(
        n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=100,
        monotone_constraints=[-1, 0, 0], random_state=0, deterministic=True,
        force_row_wise=True, n_jobs=4, verbose=-1,
    )  # fmt: skip
    convert.fit(short[["ydstogo", "yardline_100", "down"]].astype("float64"), converted)
    gained = (
        short.loc[converted.astype(bool), "yards_gained"]
        - short.loc[converted.astype(bool), "ydstogo"]
    )

    kicks = t[(t["play_type"] == "field_goal") & t["kick_distance"].notna()]
    fg = LogisticRegression()
    fg.fit(
        kicks[["kick_distance"]].astype("float64"),
        (kicks["field_goal_result"] == "made").astype(int),
    )

    punts = df.index.isin(t.index) & (df["play_type"] == "punt").to_numpy()
    start = _next_start(df, pd.Series(punts, index=df.index), same_team=False)
    by_spot = (100 - start).groupby(df.loc[start.index, "yardline_100"]).median()
    # Smooth across neighbouring spots and fill every yardline a punt could come from.
    punt_start = (
        by_spot.reindex(range(1, 100))
        .interpolate(limit_direction="both")
        .rolling(5, center=True, min_periods=1)
        .median()
    )

    kickoffs = df.index.isin(t.index) & (df["play_type"] == "kickoff").to_numpy()
    kick_start = float(
        _next_start(df, pd.Series(kickoffs, index=df.index), same_team=True).median()
    )

    return Submodels(
        convert=convert,
        fg=fg,
        punt_start=100 - punt_start,  # back to the receiving team's own yardline_100
        kickoff_start=kick_start,
        extra_gain=float(gained.median()) if len(gained) else 0.0,
    )


# --- valuing the options -------------------------------------------------------------


def _states(base: pd.DataFrame, **changes: Any) -> pd.DataFrame:
    s = base[WP_FEATURES].copy().astype("float64")
    for k, v in changes.items():
        s[k] = v
    s["game_seconds_remaining"] = (s["game_seconds_remaining"] - PLAY_SECONDS).clip(lower=1)
    s["half_seconds_remaining"] = (s["half_seconds_remaining"] - PLAY_SECONDS).clip(lower=1)
    return s


def _flip(base: pd.DataFrame, yardline: pd.Series | float, margin: pd.Series) -> pd.DataFrame:
    """The opponent's first down at ``yardline`` (their yardline_100), margin from *their* side."""
    yl = pd.Series(yardline, index=base.index).clip(1, 99)
    return _states(
        base,
        score_differential=-margin,
        posteam_spread=-base["posteam_spread"],
        posteam_timeouts_remaining=base["defteam_timeouts_remaining"],
        defteam_timeouts_remaining=base["posteam_timeouts_remaining"],
        yardline_100=yl,
        down=1,
        ydstogo=np.minimum(10, yl),
    )


def value_fourth_downs(plays: pd.DataFrame, wp: WPModel, sub: Submodels) -> pd.DataFrame:
    """WP of going, kicking and punting for each 4th down in ``plays``."""
    b = plays.reset_index(drop=True)
    margin = b["score_differential"].astype("float64")
    yl, togo = b["yardline_100"].astype("float64"), b["ydstogo"].astype("float64")

    p_win = wp.predict

    p_conv = np.asarray(
        sub.convert.predict_proba(pd.DataFrame({"ydstogo": togo, "yardline_100": yl, "down": 4.0}))
    )[:, 1]
    touchdown = togo >= yl
    new_yl = (yl - togo - sub.extra_gain).clip(lower=1)
    win_first = p_win(_states(b, yardline_100=new_yl, down=1, ydstogo=np.minimum(10, new_yl)))
    win_td = 1 - p_win(_flip(b, sub.kickoff_start, margin + TD_POINTS))
    win_success = np.where(touchdown, win_td, win_first)
    win_fail = 1 - p_win(_flip(b, 100 - yl, margin))
    wp_go = p_conv * win_success + (1 - p_conv) * win_fail

    distance = yl + 17
    p_make = np.asarray(sub.fg.predict_proba(pd.DataFrame({"kick_distance": distance})))[:, 1]
    win_made = 1 - p_win(_flip(b, sub.kickoff_start, margin + 3))
    miss_spot = 100 - np.maximum(yl + 7, 20)
    win_missed = 1 - p_win(_flip(b, miss_spot, margin))
    wp_fg = np.where(distance <= 66, p_make * win_made + (1 - p_make) * win_missed, np.nan)

    start = sub.punt_start.reindex(yl.astype(int).clip(1, 99)).to_numpy()
    wp_punt = np.where(yl >= 30, 1 - p_win(_flip(b, start, margin)), np.nan)

    out = plays.copy()
    out["p_convert"], out["p_make"] = p_conv, np.where(np.isnan(wp_fg), np.nan, p_make)
    out["wp_go"], out["wp_fg"], out["wp_punt"] = wp_go, wp_fg, wp_punt
    # The pieces behind each total, so a page can walk through one call step by step.
    has_fg = ~np.isnan(wp_fg)
    out["win_convert"], out["win_fail"] = win_success, win_fail
    out["win_made"] = np.where(has_fg, win_made, np.nan)
    out["win_missed"] = np.where(has_fg, win_missed, np.nan)
    out["punt_to"] = np.where(np.isnan(wp_punt), np.nan, start)  # receiving team's yardline_100
    return out


def grade(row: pd.Series, options: dict[str, float], chose: str) -> dict[str, Any]:
    """Best option, what the choice cost, and whether it was a real call or a toss-up."""
    valid = {k: v for k, v in options.items() if v is not None and not np.isnan(v)}
    best = max(valid, key=valid.__getitem__)
    ranked = sorted(valid.values(), reverse=True)
    edge = ranked[0] - ranked[1] if len(ranked) > 1 else 1.0
    cost = valid[best] - valid.get(chose, valid[best])
    if chose == best:
        verdict = "agree"
    elif cost < CLOSE_CALL:
        verdict = "close"
    else:
        verdict = "disagree"
    return {"best": best, "edge": edge, "cost": max(cost, 0.0), "verdict": verdict}


# --- the whole audit ------------------------------------------------------------------


@dataclass(frozen=True)
class Audit:
    fourth: pd.DataFrame  # every regular-season 4th-down decision, valued and graded
    plays: pd.DataFrame  # all plays with out-of-season ``wp_model``, for validation
    submodels: dict[int, Submodels]
    in_progress: int


def _graded(df: pd.DataFrame, options: list[str], chose: pd.Series) -> pd.DataFrame:
    rows = [
        grade(r, {o: r[f"wp_{o}"] for o in options}, c)
        for (_, r), c in zip(df.iterrows(), chose, strict=True)
    ]
    return pd.concat([df.reset_index(drop=True), pd.DataFrame(rows)], axis=1)


def audit(df: pd.DataFrame) -> Audit:
    """Value and grade every decision in ``df`` (``load`` output), each season out of sample."""
    in_progress = int(df["season"].max())
    df = df.copy()
    df["wp_model"], wp_models = fit_wp(df, in_progress)
    fourth_parts, subs = [], {}
    for season, model in wp_models.items():
        train = df["season"] != season
        if season != in_progress:
            train &= df["season"] != in_progress
        sub = fit_submodels(df, train)
        subs[season] = sub
        this = (df["season"] == season) & (df["season_type"] == "REG") & (df["qtr"] <= 4)
        fourth = df[this & (df["down"] == 4) & (df["choice"] != "")]
        if len(fourth):
            fourth_parts.append(value_fourth_downs(fourth, model, sub))
    fourth_all = pd.concat(fourth_parts, ignore_index=True)
    fourth_all = _graded(
        fourth_all, ["go", "fg", "punt"], fourth_all["choice"].replace({"field_goal": "fg"})
    )
    return Audit(fourth_all, df, subs, in_progress)


# --- saving and reporting on a run ---------------------------------------------------

_SAVED = [
    "game_id", "play_id", "season", "week", "gameday", "posteam", "defteam", "home_team",
    "qtr", "game_seconds_remaining", "half_seconds_remaining", "score_differential",
    "down", "ydstogo", "yardline_100", "choice", "description", "p_convert", "p_make",
    "wp_go", "wp_fg", "wp_punt", "best", "edge", "cost", "verdict",
    "win_convert", "win_fail", "win_made", "win_missed", "punt_to",
]  # fmt: skip


def validation(a: Audit) -> dict[str, Any]:
    """What the methodology page reports about the win-probability model and its parts."""
    from sklearn.metrics import log_loss

    p = a.plays
    ok = (
        p["wp_model"].notna() & p["won"].notna() & p["wp"].notna() & (p["qtr"] <= 4)
        & p["play_type"].isin(["pass", "run"])
    )  # fmt: skip
    y, ours = p.loc[ok, "won"], p.loc[ok, "wp_model"]
    bins = (ours * 10).clip(0, 9.999).astype(int)
    calib = (
        pd.DataFrame({"p": ours, "y": y})
        .groupby(bins)
        .agg(predicted=("p", "mean"), observed=("y", "mean"), n=("y", "size"))
    )
    sub = a.submodels[a.in_progress]
    fg = np.asarray(
        sub.fg.predict_proba(pd.DataFrame({"kick_distance": [30.0, 40.0, 50.0, 55.0, 60.0]}))
    )[:, 1]
    conv = np.asarray(
        sub.convert.predict_proba(
            pd.DataFrame({"ydstogo": [1.0, 2.0, 5.0, 10.0], "yardline_100": 50.0, "down": 4.0})
        )
    )[:, 1]
    f = a.fourth
    strong_go = f[(f["best"] == "go") & (f["edge"] >= CLOSE_CALL)]
    return {
        "plays": int(ok.sum()),
        "log_loss": round(float(log_loss(y, ours)), 4),
        "log_loss_nflverse": round(float(log_loss(y, p.loc[ok, "wp"].clip(1e-6, 1 - 1e-6))), 4),
        "calibration": [
            {"predicted": round(r.predicted, 4), "observed": round(r.observed, 4), "n": int(r.n)}
            for r in calib.itertuples()
        ],
        "fg_make": dict(
            zip(["30", "40", "50", "55", "60"], [round(float(v), 3) for v in fg], strict=True)
        ),
        "fourth_and_convert": dict(
            zip(["1", "2", "5", "10"], [round(float(v), 3) for v in conv], strict=True)
        ),
        "kickoff_start_own": round(100 - sub.kickoff_start, 1),
        "decisions": len(f),
        "verdicts": {k: int(v) for k, v in f["verdict"].value_counts().items()},
        "league_go_rate_when_go": round(float((strong_go["choice"] == "go").mean()), 4),
        "close_call": CLOSE_CALL,
        "handover_seconds": list(HANDOVER),
    }


def save(a: Audit, models_dir: Any) -> None:
    import json
    from pathlib import Path

    out = Path(models_dir)
    out.mkdir(parents=True, exist_ok=True)
    a.fourth[_SAVED].to_parquet(out / "decisions.parquet", index=False)
    (out / "decisions_validation.json").write_text(
        json.dumps(validation(a), indent=2), encoding="utf-8"
    )


def load_saved(models_dir: Any) -> pd.DataFrame:
    from pathlib import Path

    path = Path(models_dir) / "decisions.parquet"
    if not path.exists():
        raise LookupError("no saved decision audit: run `jax decisions build` first")
    return pd.read_parquet(path)
