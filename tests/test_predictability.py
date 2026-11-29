"""The model's guarantees: out-of-sample everywhere, film only from earlier games."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from jax.analytics import features as f
from jax.analytics import predictability as pr


def _snaps(n_per_season: int = 1500, seasons: tuple[int, ...] = (2023, 2024, 2025)) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    rows = []
    for season in seasons:
        for i in range(n_per_season):
            team = ["JAX", "TEN", "HOU", "IND"][i % 4]
            down = int(rng.integers(1, 4))
            shotgun = bool(rng.random() < 0.6)
            p = 0.75 if shotgun else 0.3
            rows.append(
                {
                    "game_id": f"{season}_{i // 120:02d}_{team}",
                    "play_id": i,
                    "season": season,
                    "week": i // 120 + 1,
                    "gameday": f"{season}-09-{1 + i // 120:02d}",
                    "posteam": team,
                    "defteam": "XXX",
                    "down": down,
                    "ydstogo": 10 if down == 1 else int(rng.integers(1, 12)),
                    "yardline_100": int(rng.integers(10, 90)),
                    "score_differential": 0,
                    "half_seconds_remaining": 1000,
                    "qtr": 1,
                    "posteam_timeouts_remaining": 3,
                    "goal_to_go": False,
                    "wp": 0.5,
                    "xpass": p,
                    "qb_location": "S" if shotgun else "U",
                    "n_offense_backfield": 1,
                    "is_motion": bool(rng.random() < 0.5),
                    "no_huddle": False,
                    "n_defense_box": 6,
                    "qb_dropback": bool(rng.random() < p),
                    "description": "",
                }
            )
    return f.prepare(pd.DataFrame(rows))


def test_labels() -> None:
    down = pd.Series([1, 1, 2, 3, 4])
    dist = pd.Series([10, 5, 2, 5, 9])
    assert f.down_group(down, dist).tolist() == [
        "1st & 10",
        "1st & other",
        "2nd & short",
        "3rd & medium",
        "4th & long",
    ]
    look = f.look_label(
        pd.Series(["S", "U", None]), pd.Series([0, 2, 1]), pd.Series([1.0, 0.0, 1.0])
    )
    assert look.tolist()[:2] == ["Shotgun, empty, motion", "Under center, 2+ backs, no motion"]
    assert pd.isna(look.iloc[2])  # uncharted: unknown, not a look


def test_loso_never_sees_the_season_it_predicts() -> None:
    df = _snaps()
    before = pr.fit_loso(df, f.FEATURES)
    flipped = df.copy()
    target = flipped["season"] == 2024
    flipped.loc[target, "y"] = 1 - flipped.loc[target, "y"]
    after = pr.fit_loso(flipped, f.FEATURES)
    pd.testing.assert_series_equal(before[target], after[target])
    assert not np.allclose(before[~target], after[~target])  # other seasons did learn from it


def test_team_layer_uses_only_earlier_games() -> None:
    df = _snaps()
    p = pd.Series(0.5, index=df.index)
    base = pr.team_layer(df, p, k=5)
    jax = df[(df["posteam"] == "JAX") & (df["season"] == 2024)]
    games = sorted(jax["game_id"].unique())
    first, middle = games[0], games[len(games) // 2]
    # The first game has no film: it is exactly the league prediction.
    assert np.allclose(base[jax.index[jax["game_id"] == first]], 0.5)

    changed = df.copy()
    changed.loc[jax.index[jax["game_id"] == middle], "y"] = 1
    after = pr.team_layer(changed, p, k=5)
    up_to = jax.index[jax["game_id"] <= middle]
    later = jax.index[jax["game_id"] > middle]
    assert np.allclose(base[up_to], after[up_to])  # a game never sees itself or the future
    assert not np.allclose(base[later], after[later])  # later games do see it
    other_team = df.index[df["posteam"] == "TEN"]
    assert np.allclose(base[other_team], after[other_team])


def test_build_tunes_k_on_finished_seasons_and_beats_baseline() -> None:
    run = pr.build(_snaps())
    assert run.current_season == 2025 and run.k in pr.K_GRID
    report = pr.validation(run)
    by_name = {m["name"]: m["overall"] for m in report["models"]}  # type: ignore[index]
    assert (
        by_name["Situation + look (league model)"]["log_loss"]
        < by_name["Down & distance"]["log_loss"]
    )
    assert sum(b["n"] for b in report["calibration"]) == len(run.snaps)  # type: ignore[index]


def _run_with_habit() -> pr.ModelRun:
    """JAX passes on every 1st & 10 from under center with motion; the league runs 70%."""
    df = _snaps(seasons=(2024, 2025))
    habit = (
        (df["posteam"] == "JAX")
        & (df["season"] == 2025)
        & (df["down_group"] == "1st & 10")
        & (df["look"] == "Under center, 1 back, motion")
    )
    df.loc[habit, "y"] = 1
    snaps = df.assign(p_league=0.3, p_team=0.3)
    return pr.ModelRun(snaps, k=5.0, k_scores={}, current_season=2025)


def test_tells_find_the_habit_and_shrink_it() -> None:
    tells = pr.tells(_run_with_habit(), "JAX", 2025, min_snaps=10)
    top = tells.iloc[0]
    assert (top["down_group"], top["look"]) == ("1st & 10", "Under center, 1 back, motion")
    assert top["observed"] == 1.0 and top["status"] == "tell" and top["lean"] == "pass"
    assert top["expected"] < top["low"] < top["estimate"] < 1.0  # shrunk, not 100%


def test_tells_drop_thin_buckets() -> None:
    tells = pr.tells(_run_with_habit(), "JAX", 2025, min_snaps=10_000)
    assert tells.empty


@pytest.mark.parametrize(("y", "p"), [([1, 0, 1, 0], [0.9, 0.1, 0.6, 0.4])])
def test_score(y: list[int], p: list[float]) -> None:
    s = pr.score(pd.Series(y), pd.Series(p))
    assert s.accuracy == 1.0 and s.n == 4 and 0 < s.log_loss < 0.5


def test_poisson_binomial_matches_binomial_when_odds_are_equal() -> None:
    from scipy.stats import binom

    pmf = pr.poisson_binomial_pmf(np.full(20, 0.3))
    assert np.allclose(pmf, binom.pmf(np.arange(21), 20, 0.3))
    assert np.isclose(pmf.sum(), 1.0)


def test_chance_is_two_sided_and_small_for_extremes() -> None:
    p = np.full(25, 0.6)
    assert pr.chance(p, 15) == 1.0  # exactly what the league expects
    assert pr.chance(p, 25) < 0.001 and pr.chance(p, 4) < 0.001
    assert np.isclose(pr.chance(p, 22), 2 * pr.poisson_binomial_pmf(p)[22:].sum())


def test_holm_adjustment() -> None:
    raw = pd.Series([0.01, 0.04, 0.03, 0.5], index=list("abcd"))
    adj = pr.holm(raw)
    # Sorted 0.01, 0.03, 0.04, 0.5 times 4, 3, 2, 1, kept monotone.
    assert adj.round(4).to_dict() == {"a": 0.04, "b": 0.09, "c": 0.09, "d": 0.5}


def test_a_strong_habit_is_a_tell_and_noise_is_not() -> None:
    habit = pr.tells(_run_with_habit(), "JAX", 2025, min_snaps=10)
    assert habit.iloc[0]["status"] == "tell" and habit.iloc[0]["p_adjusted"] < pr.TELL_ALPHA
    # The same offense with calls drawn at exactly the league's odds: nothing survives.
    run = _run_with_habit()
    rng = np.random.default_rng(1)
    calm = run.snaps.assign(y=(rng.random(len(run.snaps)) < 0.3).astype(int))
    noise = pr.tells(pr.ModelRun(calm, run.k, {}, 2025), "JAX", 2025, min_snaps=10)
    assert (noise["status"] != "tell").all()


def test_finished_seasons_do_not_move_as_the_current_one_is_played() -> None:
    df = _snaps()  # 2023-2025; 2025 is in progress
    before = pr.fit_loso(df, f.FEATURES, in_progress=2025)
    more_games = df.copy()
    current = more_games["season"] == 2025
    more_games.loc[current, "y"] = 1 - more_games.loc[current, "y"]
    after = pr.fit_loso(more_games, f.FEATURES, in_progress=2025)
    finished = df["season"] < 2025
    pd.testing.assert_series_equal(before[finished], after[finished])
