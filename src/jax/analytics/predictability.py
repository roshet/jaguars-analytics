"""M3: how readable is an offense before the snap?

Two layers, both strictly out-of-sample:

1. **League model** ``p_league``: a gradient-boosted classifier of P(dropback) from
   the situation and the offense's look (``features.FEATURES``). Each season's
   predictions come from a model trained on the *other* seasons, so every number
   reported, 2026 included, is a prediction the model did not see the answer to.

2. **Team layer** ``p_team``: what a defense that has studied *this* offense's film
   would expect. For each play it adds a logit offset learned from the same
   team's earlier games that season, in the same (down group, look) bucket. The
   offset is a one-step empirical-Bayes logistic update,

       offset = sum(y - p) / (sum(p * (1 - p)) + k),

   so a bucket with little film stays at the league expectation and ``k``, the
   prior's weight (in p(1-p) units, ~4 snaps each), is tuned on finished seasons only.

The gap between the two is the self-scout's subject: how much an offense gives
away beyond what league-wide habits already predict.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import beta
from sklearn.metrics import brier_score_loss, log_loss

from jax.analytics.features import BASELINE, FEATURES, SITUATION

MODEL_PARAMS: dict[str, Any] = {
    "n_estimators": 400,
    "learning_rate": 0.05,
    "num_leaves": 31,
    "min_child_samples": 100,
    "random_state": 0,
    "deterministic": True,
    "force_row_wise": True,
    "n_jobs": 4,
    "verbose": -1,
}
K_GRID = (1, 2, 3, 5, 10, 20, 40, 80)
#: Calibration bins for the methodology page's reliability chart.
N_BINS = 10
_EPS = 1e-6


def fit_loso(df: pd.DataFrame, features: list[str], in_progress: int | None = None) -> pd.Series:
    """Leave-one-season-out predictions of ``y`` from ``features``.

    ``in_progress`` (the season still being played) is never in a *finished* season's
    training set: otherwise every week's new games would re-fit the models for past
    seasons and their published numbers would drift. It is itself predicted from
    every finished season, as before.
    """
    preds = pd.Series(np.nan, index=df.index, dtype="float64")
    for season in sorted(df["season"].unique()):
        train, test = df["season"] != season, df["season"] == season
        if in_progress is not None and season != in_progress:
            train &= df["season"] != in_progress
        if not train.any():
            raise ValueError("leave-one-season-out needs at least two seasons")
        model = lgb.LGBMClassifier(**MODEL_PARAMS)
        model.fit(df.loc[train, features], df.loc[train, "y"])
        preds[test] = np.asarray(model.predict_proba(df.loc[test, features]))[:, 1]
    return preds


def _logit(p: pd.Series | np.ndarray) -> np.ndarray:
    q = np.clip(np.asarray(p, dtype="float64"), _EPS, 1 - _EPS)
    return np.log(q / (1 - q))


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-x))


def bucket(df: pd.DataFrame) -> pd.Series:
    """A play's film bucket: down group and look (uncharted plays share one look)."""
    return df["down_group"] + " | " + df["look"].fillna("uncharted")


def team_layer(df: pd.DataFrame, p_league: pd.Series, k: float) -> pd.Series:
    """``p_team``: the league prediction adjusted by the offense's *earlier* games."""
    work = pd.DataFrame(
        {
            "team": df["posteam"],
            "season": df["season"],
            "game": df["game_id"],
            "gameday": df["gameday"],
            "bucket": bucket(df),
            "resid": df["y"] - p_league,
            "weight": p_league * (1 - p_league),
        }
    )
    keys = ["team", "season", "bucket"]
    per_game = (
        work.groupby([*keys, "gameday", "game"], sort=True)[["resid", "weight"]].sum().reset_index()
    )
    # What the film showed *before* each game: running total minus the game itself.
    cum = per_game.groupby(keys)[["resid", "weight"]].cumsum()
    per_game["prior_resid"] = cum["resid"] - per_game["resid"]
    per_game["prior_weight"] = cum["weight"] - per_game["weight"]
    merged = work.merge(
        per_game[[*keys, "game", "prior_resid", "prior_weight"]],
        on=[*keys, "game"],
        how="left",
        validate="many_to_one",
    )
    offset = merged["prior_resid"] / (merged["prior_weight"] + k)
    return pd.Series(_sigmoid(_logit(p_league) + offset.to_numpy()), index=df.index)


def tune_k(
    df: pd.DataFrame, p_league: pd.Series, finished: pd.Series
) -> tuple[float, dict[float, float]]:
    """The prior weight that best predicts finished seasons' plays."""
    scores = {
        float(k): float(log_loss(df.loc[finished, "y"], team_layer(df, p_league, k)[finished]))
        for k in K_GRID
    }
    return min(scores, key=scores.__getitem__), scores


@dataclass(frozen=True)
class Score:
    log_loss: float
    brier: float
    accuracy: float
    n: int


def score(y: pd.Series, p: pd.Series) -> Score:
    ok = p.notna()
    y, p = y[ok], p[ok]
    return Score(
        log_loss=round(float(log_loss(y, p, labels=[0, 1])), 4),
        brier=round(float(brier_score_loss(y, p)), 4),
        accuracy=round(float(((p > 0.5) == y.astype(bool)).mean()), 4),
        n=int(ok.sum()),
    )


def calibration(y: pd.Series, p: pd.Series) -> list[dict[str, float]]:
    bins = np.clip((p * N_BINS).astype(int), 0, N_BINS - 1)
    frame = pd.DataFrame({"y": y, "p": p, "bin": bins})
    out = frame.groupby("bin").agg(predicted=("p", "mean"), observed=("y", "mean"), n=("y", "size"))
    return [
        {"predicted": round(r.predicted, 4), "observed": round(r.observed, 4), "n": int(r.n)}
        for r in out.itertuples()
    ]


@dataclass(frozen=True)
class ModelRun:
    snaps: pd.DataFrame  # the input frame plus p_baseline, p_situation, p_league, p_team
    k: float
    k_scores: dict[float, float]
    current_season: int


def build(df: pd.DataFrame) -> ModelRun:
    """Fit every layer. ``df`` is ``features.load_snaps`` output (or a test frame like it)."""
    out = df.copy()
    current = int(out["season"].max())
    out["p_baseline"] = fit_loso(out, BASELINE, in_progress=current)
    out["p_situation"] = fit_loso(out, SITUATION, in_progress=current)
    out["p_league"] = fit_loso(out, FEATURES, in_progress=current)
    finished = out["season"] < current
    if not finished.any():
        raise ValueError("tuning k needs at least one finished season")
    k, k_scores = tune_k(out, out["p_league"], finished)
    out["p_team"] = team_layer(out, out["p_league"], k)
    return ModelRun(out, k, k_scores, current)


def validation(run: ModelRun) -> dict[str, object]:
    """Everything the methodology page reports about the model."""
    s = run.snaps
    models = {
        "Down & distance": "p_baseline",
        "Situation": "p_situation",
        "nflverse xpass": "xpass",
        "Situation + look (league model)": "p_league",
        "+ team film (team layer)": "p_team",
    }
    return {
        "snaps": len(s),
        "seasons": sorted(int(x) for x in s["season"].unique()),
        "pass_rate": round(float(s["y"].mean()), 4),
        "k": run.k,
        "k_scores": {str(k): v for k, v in run.k_scores.items()},
        "models": [
            {
                "name": name,
                "overall": score(s["y"], s[col]).__dict__,
                "by_season": {
                    str(season): score(g["y"], g[col]).__dict__ for season, g in s.groupby("season")
                },
            }
            for name, col in models.items()
        ],
        "calibration": calibration(s["y"], s["p_league"]),
    }


def team_table(run: ModelRun) -> pd.DataFrame:
    """Per team-season: how readable the offense is by league habits and with its film."""
    rows = []
    for (season, team), g in run.snaps.groupby(["season", "posteam"]):
        league, film = score(g["y"], g["p_league"]), score(g["y"], g["p_team"])
        rows.append(
            {
                "season": int(season),
                "team": team,
                "snaps": league.n,
                "pass_rate": round(float(g["y"].mean()), 4),
                "log_loss_league": league.log_loss,
                "log_loss_film": film.log_loss,
                "accuracy_league": league.accuracy,
                "accuracy_film": film.accuracy,
                # Positive: the offense's own film makes it easier to read than league habits do.
                "film_gain": round(league.log_loss - film.log_loss, 4),
            }
        )
    table = pd.DataFrame(rows)
    # Rank 1 = most readable (lowest log-loss) within the season.
    for col in ("log_loss_league", "log_loss_film"):
        table[f"rank_{col.removeprefix('log_loss_')}"] = (
            table.groupby("season")[col].rank(method="min").astype(int)
        )
    return table.sort_values(["season", "rank_film"]).reset_index(drop=True)


def prior_snaps(expected: pd.Series, k: float) -> pd.Series:
    """The team layer's prior weight ``k`` expressed in snaps.

    ``k`` is in information units (each snap adds p(1-p)), so the same prior in snaps
    is k / (e(1-e)): every place that shrinks a rate toward the league shrinks alike.
    """
    e = expected.clip(0.05, 0.95)
    return k / (e * (1 - e))


def shrunk_rate(passes: pd.Series, snaps: pd.Series, expected: pd.Series, k: float) -> pd.Series:
    """A pass rate pulled toward the league's expectation by ``prior_snaps``."""
    prior = prior_snaps(expected, k)
    return (passes + prior * expected) / (snaps + prior)


#: A tell must survive this family-wise error rate across every bucket tested.
TELL_ALPHA = 0.05


def poisson_binomial_pmf(p: np.ndarray) -> np.ndarray:
    """P(exactly j passes) for j = 0..n when snap i is a pass with probability ``p[i]``.

    Exact, by dynamic programming: the league model gives every snap its own odds,
    so the count is Poisson-binomial, not binomial.
    """
    pmf = np.zeros(len(p) + 1)
    pmf[0] = 1.0
    for i, q in enumerate(p, start=1):
        pmf[1 : i + 1] = pmf[1 : i + 1] * (1 - q) + pmf[:i] * q
        pmf[0] *= 1 - q
    return pmf


def chance(p: np.ndarray, passes: int) -> float:
    """Two-sided probability that snaps called at the league's odds stray this far.

    The one-sided tail in the direction of the departure, doubled, because we look
    for departures either way.
    """
    pmf = poisson_binomial_pmf(np.asarray(p, dtype="float64"))
    upper, lower = pmf[passes:].sum(), pmf[: passes + 1].sum()
    tail = upper if passes >= p.sum() else lower
    return float(min(1.0, 2 * tail))


def holm(pvalues: pd.Series) -> pd.Series:
    """Holm-Bonferroni adjusted p-values: testing m buckets must not buy m chances to be fooled."""
    m = len(pvalues)
    order = pvalues.sort_values().index
    adjusted = (pvalues[order] * np.arange(m, 0, -1)).cummax().clip(upper=1.0)
    return adjusted.reindex(pvalues.index)


def tells(
    run: ModelRun, team: str, season: int, *, min_snaps: int = 15, credible: float = 0.8
) -> pd.DataFrame:
    """The offense's habits, by down group and look, on neutral snaps.

    Each bucket's pass rate is a Beta posterior centred on what the league model
    expected for those exact snaps, weighted like the team layer's prior: a
    bucket seen 15 times does not get to claim 100%.

    Each bucket is also tested: ``p_chance`` is how often an offense calling
    plays at exactly the league's odds would stray this far, and ``p_adjusted``
    corrects it for the number of buckets tested (Holm). ``status`` is

    - ``"tell"``: the departure survives that correction (``TELL_ALPHA``);
    - ``"watch"``: the league's odds sit outside the 80% interval, but with this
      many buckets tested it could still be chance;
    - ``"none"``: in line with what the league would expect.
    """
    g = run.snaps[
        (run.snaps["posteam"] == team)
        & (run.snaps["season"] == season)
        & run.snaps["neutral"]
        & run.snaps["look"].notna()
    ]
    buckets = g.groupby(["down_group", "look"])
    grouped = buckets.agg(snaps=("y", "size"), passes=("y", "sum"), expected=("p_league", "mean"))
    grouped["p_chance"] = buckets.apply(
        lambda b: chance(b["p_league"].to_numpy(), int(b["y"].sum())), include_groups=False
    )
    grouped = grouped[grouped["snaps"] >= min_snaps].reset_index()
    grouped["p_adjusted"] = holm(grouped["p_chance"]) if len(grouped) else grouped["p_chance"]
    grouped["prior_snaps"] = prior_snaps(grouped["expected"], run.k)
    a = grouped["passes"] + grouped["prior_snaps"] * grouped["expected"]
    b = grouped["snaps"] - grouped["passes"] + grouped["prior_snaps"] * (1 - grouped["expected"])
    tail = (1 - credible) / 2
    grouped["observed"] = grouped["passes"] / grouped["snaps"]
    grouped["estimate"] = a / (a + b)
    grouped["low"] = beta.ppf(tail, a, b)
    grouped["high"] = beta.ppf(1 - tail, a, b)
    grouped["departs"] = (grouped["low"] > grouped["expected"]) | (
        grouped["high"] < grouped["expected"]
    )
    grouped["status"] = np.select(
        [grouped["departs"] & (grouped["p_adjusted"] < TELL_ALPHA), grouped["departs"]],
        ["tell", "watch"],
        "none",
    )
    grouped["lean"] = np.where(grouped["estimate"] >= 0.5, "pass", "run")
    grouped["certainty"] = np.maximum(grouped["estimate"], 1 - grouped["estimate"])
    # A tell is where the offense departs from what a defense would assume, not where it is
    # merely predictable: everyone knows 3rd & long is a pass.
    grouped["gap"] = grouped["estimate"] - grouped["expected"]
    grouped["rank"] = grouped["status"].map({"tell": 0, "watch": 1, "none": 2})
    grouped["abs_gap"] = grouped["gap"].abs()
    ordered = grouped.sort_values(["rank", "abs_gap", "snaps"], ascending=[True, False, False])
    return ordered.drop(columns=["rank", "abs_gap"]).reset_index(drop=True)


def false_tell_rate(
    run: ModelRun, team: str, season: int, *, sims: int = 200, seed: int = 0
) -> dict[str, float]:
    """How often an offense with *no* habits would still show tells, with and without the test.

    Replays ``team``'s neutral snaps ``sims`` times with every call drawn at the league
    model's own odds, so any "tell" is luck by construction. ``uncorrected`` counts a
    season as fooled when any bucket's 80% interval excludes the league; ``corrected``
    when any bucket passes the chance test as well (what the page calls a Tell).
    """
    rng = np.random.default_rng(seed)
    mine = (run.snaps["posteam"] == team) & (run.snaps["season"] == season) & run.snaps["neutral"]
    p = run.snaps.loc[mine, "p_league"].to_numpy()
    uncorrected = corrected = 0
    for _ in range(sims):
        sim = run.snaps.copy()
        sim.loc[mine, "y"] = (rng.random(len(p)) < p).astype(int)
        t = tells(ModelRun(sim, run.k, run.k_scores, run.current_season), team, season)
        uncorrected += bool(t["departs"].any())
        corrected += bool((t["status"] == "tell").any())
    return {
        "sims": float(sims),
        "uncorrected": round(uncorrected / sims, 3),
        "corrected": round(corrected / sims, 3),
    }
