"""Persist a model run: predictions to the database, summaries to data/models."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import Engine, delete

from jax.analytics.predictability import ModelRun, false_tell_rate, team_table, validation
from jax.config import TEAM
from jax.db.schema import PlayPrediction

_COLUMNS = ["game_id", "play_id", "p_baseline", "p_situation", "p_league", "p_team"]
_CHUNK = 5_000


def save(engine: Engine, run: ModelRun, models_dir: Path, *, team: str = TEAM) -> None:
    rows = run.snaps[_COLUMNS].to_dict("records")
    with engine.begin() as conn:
        conn.execute(delete(PlayPrediction))
        for start in range(0, len(rows), _CHUNK):
            conn.execute(PlayPrediction.__table__.insert(), rows[start : start + _CHUNK])  # type: ignore[attr-defined]
    models_dir.mkdir(parents=True, exist_ok=True)
    report = validation(run)
    # Reproducible evidence for the methodology page: why tells need the chance test.
    report["false_tells"] = false_tell_rate(run, team, run.current_season)
    (models_dir / "validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    team_table(run).to_json(models_dir / "team_predictability.json", orient="records", indent=2)


def load(engine: Engine, models_dir: Path) -> ModelRun:
    """The last saved run, without refitting: snaps joined to their stored predictions."""
    import pandas as pd

    from jax.analytics.features import load_snaps

    snaps = load_snaps(engine)
    preds = pd.read_sql(f"SELECT {', '.join(_COLUMNS)} FROM play_predictions", engine)
    if preds.empty:
        raise LookupError("no saved predictions: run `jax model build` first")
    merged = snaps.merge(preds, on=["game_id", "play_id"], how="inner", validate="one_to_one")
    if len(merged) != len(snaps):
        raise LookupError(
            f"{len(snaps) - len(merged):,} snaps have no prediction: the data changed since "
            "the model was built; run `jax model build` again"
        )
    meta = json.loads((models_dir / "validation.json").read_text(encoding="utf-8"))
    k_scores = {float(k): v for k, v in meta["k_scores"].items()}
    return ModelRun(merged, float(meta["k"]), k_scores, int(merged["season"].max()))
