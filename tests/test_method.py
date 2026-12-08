"""The methodology page is assembled from saved outputs; nothing is recomputed for it."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import frames
from sqlalchemy import create_engine
from test_predictability import _run_with_habit

from jax.analytics import predictability as pr
from jax.db.load import replace_season
from jax.db.migrate import upgrade
from jax.ingest.normalize import build_games, build_plays
from jax.reports import method

G = "2025_01_CAR_JAX"
NOW = datetime(2026, 12, 8, tzinfo=UTC)


def _score(acc: float) -> dict[str, float]:
    return {"log_loss": 0.5, "brier": 0.2, "accuracy": acc, "n": 100}


def _models_dir(tmp_path: Path, *, with_decisions: bool) -> Path:
    d = tmp_path / "models"
    d.mkdir()
    names = ["Down & distance", "Situation", "nflverse xpass", "Situation + look (league model)"]
    (d / "validation.json").write_text(
        json.dumps(
            {
                "snaps": 100,
                "seasons": [2024, 2025],
                "pass_rate": 0.6,
                "k": 5.0,
                "k_scores": {},
                "models": [
                    {
                        "name": n,
                        "overall": _score(0.6 + i / 100),
                        "by_season": {
                            "2024": _score(0.6 + i / 100),
                            "2025": _score(0.61 + i / 100),
                        },
                    }
                    for i, n in enumerate(names)
                ],
                "calibration": [{"predicted": 0.1, "observed": 0.12, "n": 50}],
                "false_tells": {"sims": 200.0, "uncorrected": 0.54, "corrected": 0.04},
            }
        ),
        encoding="utf-8",
    )
    if with_decisions:
        (d / "decisions_validation.json").write_text(
            json.dumps(
                {
                    "plays": 10,
                    "log_loss": 0.47,
                    "log_loss_nflverse": 0.5,
                    "calibration": [{"predicted": 0.5, "observed": 0.5, "n": 10}],
                    "fg_make": {"40": 0.9},
                    "fourth_and_convert": {"1": 0.7},
                    "kickoff_start_own": 25.0,
                    "decisions": 5,
                    "verdicts": {"agree": 5},
                    "league_go_rate_when_go": 0.37,
                    "close_call": 0.01,
                    "handover_seconds": [480, 120],
                }
            ),
            encoding="utf-8",
        )
    return d


def _audit(tmp_path: Path) -> Path:
    path = tmp_path / "audit.json"
    path.write_text(
        json.dumps(
            [
                {
                    "name": "final_scores_match",
                    "severity": "error",
                    "status": "ok",
                    "summary": "no games off",
                    "why": "scores must add up",
                    "by_season": {},
                },
                {
                    "name": "participation_published",
                    "severity": "warn",
                    "status": "warn",
                    "summary": "not published for 2026",
                    "why": "published after the season",
                    "by_season": {},
                },
            ]
        ),
        encoding="utf-8",
    )
    return path


def _engine(tmp_path: Path):  # type: ignore[no-untyped-def]
    url = f"sqlite:///{tmp_path / 'm.db'}"
    upgrade(url)
    engine = create_engine(url)
    plays = build_plays(frames.pbp([{"game_id": G, "play_id": 1.0}]), None, None)
    replace_season(engine, 2025, build_games(frames.schedules(G)), plays)
    return engine


def test_report_reads_every_saved_stage(tmp_path: Path) -> None:
    page = method.build(
        _engine(tmp_path), _models_dir(tmp_path, with_decisions=True), _audit(tmp_path), NOW
    )
    assert [c.season for c in page.coverage] == [2025]
    assert page.audit[0].title == "Play-by-play adds up to the final score"
    assert page.audit[1].status == "warn"
    assert page.predictability.false_tells and page.predictability.false_tells.corrected == 0.04
    first = page.predictability.by_season[0]
    assert (first.season, first.baseline_accuracy, first.league_accuracy) == (2024, 0.6, 0.63)
    assert page.decisions and page.decisions.handover_seconds == [480, 120]


def test_page_builds_before_any_decision_audit(tmp_path: Path) -> None:
    page = method.build(
        _engine(tmp_path), _models_dir(tmp_path, with_decisions=False), _audit(tmp_path), NOW
    )
    assert page.decisions is None


def test_false_tell_simulation_is_a_rate_and_the_test_only_helps() -> None:
    result = pr.false_tell_rate(_run_with_habit(), "JAX", 2025, sims=20)
    assert result["sims"] == 20
    assert 0 <= result["corrected"] <= result["uncorrected"] <= 1
