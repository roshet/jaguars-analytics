"""The decision audit's arithmetic, against a fake WP model whose answers are known."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pandas as pd
import pytest

from jax.analytics import decisions as d
from jax.reports import decisions as report


class FlatWP:
    """WP that depends only on the margin: 0.5 + 0.02 per point, so values are hand-checkable."""

    def predict(self, states: pd.DataFrame) -> np.ndarray:
        return np.clip(0.5 + 0.02 * states["score_differential"].to_numpy(dtype=float), 0, 1)


class Always:
    def __init__(self, p: float) -> None:
        self.p = p

    def predict_proba(self, x: pd.DataFrame) -> np.ndarray:
        return np.column_stack([np.full(len(x), 1 - self.p), np.full(len(x), self.p)])


def _sub(p_convert: float, p_make: float) -> d.Submodels:
    return d.Submodels(
        convert=Always(p_convert),  # type: ignore[arg-type]
        fg=Always(p_make),  # type: ignore[arg-type]
        punt_start=pd.Series(70.0, index=range(1, 100)),
        kickoff_start=75.0,
        extra_gain=4.0,
    )


def _fourth(**over: float) -> pd.DataFrame:
    row = {
        "score_differential": 0.0,
        "game_seconds_remaining": 1800.0, "half_seconds_remaining": 1800.0,
        "qtr": 3.0, "yardline_100": 40.0, "down": 4.0, "ydstogo": 2.0,
        "posteam_timeouts_remaining": 3.0, "defteam_timeouts_remaining": 3.0, "posteam_spread": 0.0,
    }  # fmt: skip
    return pd.DataFrame([{**row, **over}])


def test_values_follow_the_formulas() -> None:
    v = d.value_fourth_downs(_fourth(), FlatWP(), _sub(p_convert=0.6, p_make=0.5))  # type: ignore[arg-type]
    # Go: success keeps the ball at margin 0 (WP .5); failure hands over a tie game (1 - .5).
    assert v["wp_go"].iloc[0] == pytest.approx(0.5)
    # Field goal (57 yards, allowed): make -> opponent down 3 -> 1 - (.5 - .06) = .56; miss -> .5.
    assert v["wp_fg"].iloc[0] == pytest.approx(0.5 * 0.56 + 0.5 * 0.5)
    assert v["wp_punt"].iloc[0] == pytest.approx(0.5)


def test_touchdown_when_the_line_to_gain_is_the_goal_line() -> None:
    v = d.value_fourth_downs(_fourth(yardline_100=2.0, ydstogo=2.0), FlatWP(), _sub(1.0, 0.0))  # type: ignore[arg-type]
    # A sure conversion from the 2 is a touchdown: opponent down 6.94 -> 1 - (.5 - .1388).
    assert v["wp_go"].iloc[0] == pytest.approx(0.6388)


def test_options_that_do_not_exist_are_missing() -> None:
    deep = d.value_fourth_downs(_fourth(yardline_100=80.0), FlatWP(), _sub(0.5, 0.5))  # type: ignore[arg-type]
    assert np.isnan(deep["wp_fg"].iloc[0])  # a 97-yard kick is not an option
    close = d.value_fourth_downs(_fourth(yardline_100=10.0), FlatWP(), _sub(0.5, 0.5))  # type: ignore[arg-type]
    assert np.isnan(close["wp_punt"].iloc[0])  # nobody punts from the 10


@pytest.mark.parametrize(
    ("options", "chose", "verdict", "cost"),
    [
        ({"go": 0.60, "fg": 0.55, "punt": 0.50}, "go", "agree", 0.0),
        ({"go": 0.60, "fg": 0.595, "punt": 0.50}, "fg", "close", 0.005),
        ({"go": 0.60, "fg": 0.55, "punt": 0.50}, "punt", "disagree", 0.10),
        ({"go": 0.60, "fg": np.nan, "punt": 0.62}, "punt", "agree", 0.0),
    ],
)
def test_grade(options: dict[str, float], chose: str, verdict: str, cost: float) -> None:
    g = d.grade(pd.Series(dtype=float), options, chose)
    assert g["verdict"] == verdict and g["cost"] == pytest.approx(cost)


def test_handover_from_smooth_to_tree_in_the_last_minutes() -> None:
    w = d.handover(pd.Series([3600.0, 480.0, 300.0, 120.0, 30.0]))
    assert list(w) == [0.0, 0.0, 0.5, 1.0, 1.0]


def test_wp_features_late_buckets_only_matter_late() -> None:
    early = d.wp_features(_fourth(score_differential=5.0, game_seconds_remaining=3500.0))
    late = d.wp_features(_fourth(score_differential=5.0, game_seconds_remaining=60.0))
    assert early["late_4_8"].iloc[0] < 0.01 < 0.9 < late["late_4_8"].iloc[0]
    assert late["late_9_99"].iloc[0] == 0.0


def _saved() -> pd.DataFrame:
    rows = []
    for i, (team, choice, best, cost, verdict) in enumerate(
        [
            ("JAX", "punt", "go", 0.05, "disagree"),
            ("JAX", "go", "go", 0.0, "agree"),
            ("JAX", "field_goal", "go", 0.004, "close"),
            ("TEN", "punt", "punt", 0.0, "agree"),
        ]
    ):
        rows.append(
            {
                "game_id": "g", "play_id": i, "season": 2026, "week": 1 + i % 2,
                "gameday": "2026-09-13",
                "posteam": team, "defteam": "TEN" if team == "JAX" else "JAX", "home_team": "JAX",
                "qtr": 4, "game_seconds_remaining": 120.0 + i, "half_seconds_remaining": 120.0,
                "score_differential": -3, "down": 4, "ydstogo": 4, "yardline_100": 42,
                "choice": choice, "description": "play", "p_convert": 0.55, "p_make": 0.55,
                "wp_go": 0.45, "wp_fg": 0.3, "wp_punt": np.nan, "best": best, "edge": 0.15,
                "cost": cost, "verdict": verdict,
            }
        )  # fmt: skip
    return pd.DataFrame(rows)


def test_report_totals_and_wording() -> None:
    r = report.build(_saved(), "JAX", 2026, datetime(2026, 11, 29, tzinfo=UTC))
    assert (r.decisions, r.agree, r.close, r.against) == (3, 1, 1, 1)
    assert r.cost == pytest.approx(0.054)
    assert r.biggest[0].choice == "punt" and r.biggest[0].best == "go"
    worst = r.biggest[0]  # the 2:00 punt
    assert worst.clock == "2:00" and worst.field == "opp 42"
    assert worst.wp_punt is None  # a missing option stays missing, not 0
    assert r.go_rate_when_go == pytest.approx(1 / 3, abs=1e-4)  # went once in three strong-go spots
    assert r.rank_cost == 2 and r.teams_in_league == 2  # TEN gave up nothing


def test_field_and_clock_labels() -> None:
    assert [report._field(y) for y in (75, 50, 42)] == ["own 25", "midfield", "opp 42"]
    assert report._clock(4, 120) == "2:00" and report._clock(1, 3540) == "14:00"


def test_the_pieces_add_up_to_each_option() -> None:
    v = d.value_fourth_downs(_fourth(), FlatWP(), _sub(p_convert=0.6, p_make=0.5)).iloc[0]  # type: ignore[arg-type]
    assert v["wp_go"] == pytest.approx(
        v["p_convert"] * v["win_convert"] + (1 - v["p_convert"]) * v["win_fail"]
    )
    assert v["wp_fg"] == pytest.approx(
        v["p_make"] * v["win_made"] + (1 - v["p_make"]) * v["win_missed"]
    )
    assert v["punt_to"] == 70.0  # where the receiving team takes over
