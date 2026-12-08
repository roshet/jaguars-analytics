from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from test_predictability import _run_with_habit

from jax.export import export_static, schemas
from jax.reports import self_scout as ss

NOW = datetime(2026, 11, 26, tzinfo=UTC)


def test_sentence_reads_like_a_coach_would_say_it() -> None:
    row = pd.Series(
        {
            "down_group": "1st & 10",
            "look": "Shotgun, 1 back, no motion",
            "observed": 0.88,
            "snaps": 25,
            "expected": 0.6,
        }
    )
    assert ss.sentence(row) == (
        "1st & 10, shotgun, 1 back, no motion: 88% pass on 25 snaps (league expects 60%)."
    )


def test_report_leads_with_the_habit() -> None:
    report = ss.build(_run_with_habit(), "JAX", 2025, NOW)
    assert report.tells[0].look == "Under center, 1 back, motion" and report.tells[0].departs
    assert report.down_groups == [d for d in ss.DOWN_ORDER if d in report.down_groups]
    assert set(c.look for c in report.heatmap) <= set(report.looks)
    assert [g.week for g in report.by_game] == sorted(g.week for g in report.by_game)
    assert sum(g.snaps for g in report.by_game) == report.neutral_snaps
    assert [r.season for r in report.readability] == [2024, 2025]


def test_export_swaps_in_a_complete_set(tmp_path: Path) -> None:
    out = tmp_path / "data"
    (out / "stale").mkdir(parents=True)
    index = export_static(_run_with_habit(), "JAX", out, NOW)
    assert index.current_season == 2025 and not (out / "stale").exists()
    page = json.loads((out / "2025" / "self-scout.json").read_text(encoding="utf-8"))
    assert page["team"] == "JAX" and page["tells"]
    assert not (tmp_path / "data.new").exists() and not (tmp_path / "data.old").exists()


def test_schemas_cover_every_page() -> None:
    assert set(schemas()) == {"index", "self-scout", "opponent", "decisions", "method"}


def test_heatmap_and_tells_shrink_alike() -> None:
    report = ss.build(_run_with_habit(), "JAX", 2025, NOW)
    tell = report.tells[0]
    cell = next(c for c in report.heatmap if (c.down_group, c.look) == (tell.down_group, tell.look))
    assert cell.snaps == tell.snaps and cell.observed == tell.observed
    assert abs(cell.estimate - tell.estimate) < 1e-3
