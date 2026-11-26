"""Persist a model run: predictions to the database, summaries to data/models."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import Engine, delete

from jax.analytics.predictability import ModelRun, team_table, validation
from jax.db.schema import PlayPrediction

_COLUMNS = ["game_id", "play_id", "p_baseline", "p_situation", "p_league", "p_team"]
_CHUNK = 5_000


def save(engine: Engine, run: ModelRun, models_dir: Path) -> None:
    rows = run.snaps[_COLUMNS].to_dict("records")
    with engine.begin() as conn:
        conn.execute(delete(PlayPrediction))
        for start in range(0, len(rows), _CHUNK):
            conn.execute(PlayPrediction.__table__.insert(), rows[start : start + _CHUNK])  # type: ignore[attr-defined]
    models_dir.mkdir(parents=True, exist_ok=True)
    (models_dir / "validation.json").write_text(
        json.dumps(validation(run), indent=2), encoding="utf-8"
    )
    team_table(run).to_json(models_dir / "team_predictability.json", orient="records", indent=2)
