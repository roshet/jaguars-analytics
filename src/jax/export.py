"""The static export: every page's data as files the web app reads directly.

The deployed site is plain files, no server and no database. The new set is
written beside the old one and swapped in only once complete, so a failure
mid-way leaves the previous export untouched.

Layout, under ``out``:

- ``index.json``: team, current season, the seasons with pages, when built, data through;
- ``<season>/self-scout.json``;
- ``<season>/opponent/<TEAM>.json`` for every other team, and ``next_opponent`` in the index;
- ``<season>/decisions.json`` when a decision audit has been saved;
- ``method.json``, the methodology page (not tied to a season).
"""

from __future__ import annotations

import json
import shutil
import time
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from pydantic import BaseModel
from sqlalchemy import Engine

from jax.analytics import defense
from jax.analytics.predictability import ModelRun
from jax.reports import decisions as decisions_report
from jax.reports import method as method_report
from jax.reports import opponent, self_scout

#: Windows refuses to rename a folder another process holds for a moment: retry ~5 s.
RETRIES, RETRY_DELAY = 25, 0.2


class NextGame(BaseModel):
    team: str
    week: int
    gameday: date
    jax_home: bool


class TeamRef(BaseModel):
    team: str
    name: str


class DataIndex(BaseModel):
    team: str
    pages: list[str]
    current_season: int
    seasons: list[int]
    built_at: datetime
    data_through: date
    next_opponent: NextGame | None
    opponents: list[TeamRef]


def _write(path: Path, model: BaseModel) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(model.model_dump_json(), encoding="utf-8")


def _rename(src: Path, dst: Path) -> None:
    for attempt in range(RETRIES):
        try:
            src.replace(dst)
            return
        except PermissionError:
            if attempt == RETRIES - 1:
                raise
            time.sleep(RETRY_DELAY)


def export_static(
    run: ModelRun,
    team: str,
    out: Path,
    built_at: datetime,
    engine: Engine | None = None,
    decisions: pd.DataFrame | None = None,
    method: method_report.MethodReport | None = None,
) -> DataIndex:
    """Write the site's data to ``out``, replacing what was there in one step.

    Without ``engine`` only the self-scout is written (the opponent pages read the database).
    """
    staging = out.with_name(out.name + ".new")
    shutil.rmtree(staging, ignore_errors=True)
    # Only the current season gets pages for now; earlier seasons appear in its history.
    season = run.current_season
    report = self_scout.build(run, team, season, built_at)
    _write(staging / str(season) / "self-scout.json", report)

    next_game: NextGame | None = None
    opponents: list[TeamRef] = []
    if engine is not None:
        df = defense.load(engine, season)
        tell_looks = {t.look for t in report.tells if t.status == "tell"}
        for opp in sorted(set(df["defteam"]) - {team}):
            page = opponent.build(
                engine, df, team, opp, season, built_at,
                jax_looks=report.looks, tell_looks=tell_looks,
            )  # fmt: skip
            _write(staging / str(season) / "opponent" / f"{opp}.json", page)
            opponents.append(TeamRef(team=opp, name=page.name))
        found = opponent.next_opponent(engine, team, season)
        if found:
            opp, game = found
            next_game = NextGame(team=opp, **game.model_dump())

    pages = ["self-scout"]
    if (
        decisions is not None
        and ((decisions["season"] == season) & (decisions["posteam"] == team)).any()
    ):
        _write(
            staging / str(season) / "decisions.json",
            decisions_report.build(decisions, team, season, built_at),
        )
        pages.append("decisions")
    if engine is not None:
        pages.append("opponent")
    if method is not None:
        _write(staging / "method.json", method)
        pages.append("method")

    index = DataIndex(
        team=team,
        pages=pages,
        current_season=season,
        seasons=[season],
        built_at=built_at,
        data_through=report.data_through,
        next_opponent=next_game,
        opponents=opponents,
    )
    _write(staging / "index.json", index)

    old = out.with_name(out.name + ".old")
    shutil.rmtree(old, ignore_errors=True)
    if out.exists():
        _rename(out, old)
    _rename(staging, out)
    shutil.rmtree(old, ignore_errors=True)
    return index


def schemas() -> dict[str, dict[str, object]]:
    """The JSON schemas the web app's TypeScript types are generated from."""
    return {
        "index": DataIndex.model_json_schema(),
        "self-scout": self_scout.SelfScoutReport.model_json_schema(),
        "opponent": opponent.OpponentReport.model_json_schema(),
        "decisions": decisions_report.DecisionReport.model_json_schema(),
        "method": method_report.MethodReport.model_json_schema(),
    }


def write_schemas(types_dir: Path) -> list[Path]:
    types_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, schema in schemas().items():
        path = types_dir / f"{name}.schema.json"
        path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
        written.append(path)
    return written
