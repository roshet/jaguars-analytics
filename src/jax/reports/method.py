"""M7: the methodology page, assembled from what each stage already saved.

Nothing here is computed for the page: the data coverage comes from the
database, the checks from ``jax audit``, the predictability results from
``jax model build`` and the decision-model results from ``jax decisions build``.
Every number on the page is one a rerun of the pipeline reproduces.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import Engine

from jax.db.load import season_counts


class SeasonCoverage(BaseModel):
    season: int
    games: int
    plays: int
    ftn_charted: int
    participation: int


class AuditCheck(BaseModel):
    name: str
    title: str
    severity: Literal["error", "warn"]
    status: Literal["ok", "warn", "fail"]
    summary: str
    why: str


class ModelScore(BaseModel):
    name: str
    log_loss: float
    brier: float
    accuracy: float


class SeasonScore(BaseModel):
    season: int
    baseline_accuracy: float
    league_accuracy: float
    league_log_loss: float


class CalibrationBin(BaseModel):
    predicted: float
    observed: float
    n: int


class FalseTells(BaseModel):
    sims: int
    uncorrected: float = Field(
        description="Share of no-habit seasons with a bucket outside the 80% range"
    )
    corrected: float = Field(description="Share with a bucket that also passes the chance test")


class Predictability(BaseModel):
    snaps: int
    seasons: list[int]
    pass_rate: float
    k: float
    models: list[ModelScore]
    by_season: list[SeasonScore]
    calibration: list[CalibrationBin]
    false_tells: FalseTells | None


class Decisions(BaseModel):
    plays: int
    log_loss: float
    log_loss_nflverse: float
    calibration: list[CalibrationBin]
    fg_make: dict[str, float]
    fourth_and_convert: dict[str, float]
    decisions: int
    verdicts: dict[str, int]
    league_go_rate_when_go: float
    close_call: float
    handover_seconds: list[int]


class MethodReport(BaseModel):
    built_at: datetime
    coverage: list[SeasonCoverage]
    audit: list[AuditCheck]
    predictability: Predictability
    decisions: Decisions | None


#: The audit's check names, as a reader would put them.
_TITLES = {
    "completed_games_have_plays": "Every finished game has its plays",
    "final_scores_match": "Play-by-play adds up to the final score",
    "play_teams_belong_to_game": "Every play belongs to a team in that game",
    "jaguars_schedule_complete": "Every Jaguars game is present",
    "scrimmage_epa_present": "EPA present on runs and passes",
    "situation_valid": "Down, distance and field position are valid",
    "ftn_scrimmage_coverage": "FTN charted almost every snap",
    "shotgun_agrees_with_ftn": "Two sources agree on QB alignment",
    "play_action_only_on_passes": "No play-action on designed runs",
    "participation_published": "Personnel and coverage published",
    "formation_agrees_with_ftn": "Formation agrees with FTN",
    "coverage_charted_on_passes": "Coverage charted on passes",
}


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def build(engine: Engine, models_dir: Path, audit_path: Path, built_at: datetime) -> MethodReport:
    v = _read(models_dir / "validation.json")
    models = {m["name"]: m for m in v["models"]}
    baseline, league = models["Down & distance"], models["Situation + look (league model)"]

    decisions_path = models_dir / "decisions_validation.json"
    decisions = None
    if decisions_path.exists():
        dv = _read(decisions_path)
        decisions = Decisions(
            **{k: dv[k] for k in Decisions.model_fields if k != "calibration"},
            calibration=[CalibrationBin(**b) for b in dv["calibration"]],
        )

    return MethodReport(
        built_at=built_at,
        coverage=[
            SeasonCoverage(season=s, games=g, plays=n, ftn_charted=f, participation=p)
            for s, g, n, f, p in season_counts(engine)
        ],
        audit=[
            AuditCheck(
                name=c["name"],
                title=_TITLES.get(c["name"], c["name"].replace("_", " ")),
                severity=c["severity"],
                status=c["status"],
                summary=c["summary"],
                why=c["why"],
            )
            for c in _read(audit_path)
        ],
        predictability=Predictability(
            snaps=v["snaps"],
            seasons=v["seasons"],
            pass_rate=v["pass_rate"],
            k=v["k"],
            models=[
                ModelScore(
                    name=m["name"],
                    log_loss=m["overall"]["log_loss"],
                    brier=m["overall"]["brier"],
                    accuracy=m["overall"]["accuracy"],
                )
                for m in v["models"]
            ],
            by_season=[
                SeasonScore(
                    season=int(season),
                    baseline_accuracy=baseline["by_season"][season]["accuracy"],
                    league_accuracy=score["accuracy"],
                    league_log_loss=score["log_loss"],
                )
                for season, score in league["by_season"].items()
            ],
            calibration=[CalibrationBin(**b) for b in v["calibration"]],
            false_tells=FalseTells(**v["false_tells"]) if "false_tells" in v else None,
        ),
        decisions=decisions,
    )
