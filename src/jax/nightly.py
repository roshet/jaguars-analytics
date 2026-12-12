"""M8: the nightly run. Refresh the season, rebuild every page, and (when asked) deploy.

One command, ``jax nightly``, so the scheduled task stays trivial. Steps run in order
and each either completes or stops the run; nothing is deployed unless every step
before it succeeded. Each run is one row in ``pipeline_runs``:

- ``ok``: rebuilt (and deployed, with ``--deploy``);
- ``blocked``: the data audit found an error-level problem (scores that don't add up,
  a missing Jaguars game...). The pages are left as they were: rebuilding them from
  bad data would publish it;
- ``failed``: a step raised; ``stage`` says which.

The outside world (nflverse, Docker, Vercel, git) comes in through ``Hooks`` so the
order and the stopping rules are tested without it.
"""

from __future__ import annotations

import logging
import re
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from jax import pipeline
from jax.audit.checks import Status
from jax.config import TEAM, Settings
from jax.db.schema import PipelineRun

logger = logging.getLogger("jax.nightly")

STEPS = ("preflight", "fetch", "load", "audit", "model", "decisions", "export", "deploy")
REPO = Path(__file__).resolve().parents[2]
WEB = REPO / "web"
#: Docker Desktop can take a minute or two to accept connections after sign-in.
DB_START_SECONDS = 300
DB_START_PAUSE = 5
#: The only branch whose web code a nightly run deploys.
DEPLOY_BRANCH = "master"


@dataclass
class Hooks:
    db_ready: Callable[[], bool]
    start_db: Callable[[], None]
    deploy: Callable[[], str]
    sleep: Callable[[float], None] = time.sleep


class _Blocked(Exception):
    pass


def run_nightly(
    engine: Engine,
    settings: Settings,
    hooks: Hooks,
    *,
    deploy: bool = False,
    team: str = TEAM,
    now: datetime | None = None,
) -> PipelineRun:
    """Run every step in order; record and return the run.

    A failing step never raises: it is recorded. The one exception is a database that
    can't be started, since then there is nowhere to record the run.
    """
    started = now or datetime.now(UTC)
    notes: list[str] = []

    def note(step: str, began: float, detail: str) -> None:
        line = f"{step}: {detail} ({time.monotonic() - began:.0f}s)"
        notes.append(line)
        logger.info(line)

    began = time.monotonic()
    if not hooks.db_ready():
        logger.info("preflight: database not reachable; starting it")
        hooks.start_db()
        waited = 0.0
        while not hooks.db_ready():
            if waited >= DB_START_SECONDS:
                raise RuntimeError(f"database still not reachable after {DB_START_SECONDS}s")
            hooks.sleep(DB_START_PAUSE)
            waited += DB_START_PAUSE
    note("preflight", began, "database ready")

    with Session(engine) as session, session.begin():
        run = PipelineRun(started_at=started, status="running", stage="preflight", detail="")
        session.add(run)
        session.flush()
        run_id = run.run_id

    status, step = "running", "preflight"
    try:
        season = pipeline.current_season()

        step, began = "fetch", time.monotonic()
        fetched = pipeline.fetch_seasons(settings, [season])
        pbp = next(r for r in fetched if r.dataset == "pbp")
        note(step, began, f"{season}: {pbp.rows:,} plays ({pbp.outcome.value})")
        part = next(r for r in fetched if r.dataset == "participation")
        if part.rows:
            # Not a failure: a reminder that personnel and coverage can now be used in-season.
            notes.append(
                f"NOTICE: nflverse has published {season} participation (personnel, coverage). "
                "The models still use FTN features only; see CLAUDE.md."
            )

        step, began = "load", time.monotonic()
        games, plays = pipeline.load_seasons(engine, settings, [season])[season]
        note(step, began, f"{games} games, {plays:,} plays")

        step, began = "audit", time.monotonic()
        results = pipeline.run_audit(engine, settings)
        failed = [r.name for r in results if r.status is Status.FAIL]
        if failed:
            raise _Blocked(f"audit failed: {', '.join(failed)}; pages left as they were")
        limits = sum(r.status is Status.WARN for r in results)
        note(step, began, f"{len(results)} checks, {limits} known limits")

        step, began = "model", time.monotonic()
        run_model = pipeline.build_model(engine, settings)
        note(step, began, f"{len(run_model.snaps):,} snaps")

        step, began = "decisions", time.monotonic()
        graded = pipeline.build_decisions(engine, settings)
        note(step, began, f"{len(graded.fourth):,} 4th downs graded")

        step, began = "export", time.monotonic()
        index, skipped = pipeline.export(engine, settings, team, started)
        notes.extend(skipped)
        nxt = f", next {index.next_opponent.team}" if index.next_opponent else ""
        note(step, began, f"data through {index.data_through}{nxt}")

        step, began = "deploy", time.monotonic()
        note(step, began, hooks.deploy() if deploy else "skipped (run with --deploy)")
        status = "ok"
    except _Blocked as exc:
        status = "blocked"
        notes.append(str(exc))
        logger.error("BLOCKED: %s", exc)
    except Exception as exc:
        status = "failed"
        notes.append(f"{step} failed: {exc}")
        logger.exception("%s failed", step)

    finished = datetime.now(UTC)
    try:
        with Session(engine) as session, session.begin():
            record = session.get(PipelineRun, run_id)
            assert record is not None
            record.status, record.stage, record.finished_at = status, step, finished
            record.detail = "\n".join(notes)
            session.flush()
            session.expunge(record)
        return record
    except Exception as exc:  # the database went away mid-run: still report the run
        notes.append(f"this run could not be recorded in pipeline_runs: {exc}")
        logger.exception("could not record run %s", run_id)
        return PipelineRun(
            run_id=run_id, started_at=started, finished_at=finished, status=status,
            stage=step, detail="\n".join(notes),
        )  # fmt: skip


# --- the real outside world -------------------------------------------------------------


#: Seconds one readiness check may take. Without a limit, a connection to the stopped
#: container hung for 260 s (Docker's port proxy holds it open), nearly the whole start budget.
DB_CHECK_TIMEOUT = 5


def db_ready(engine: Engine) -> Callable[[], bool]:
    """A quick "is Postgres up?" check, on its own short-timeout connection."""
    probe = engine
    if engine.dialect.name == "postgresql":
        probe = create_engine(engine.url, connect_args={"connect_timeout": DB_CHECK_TIMEOUT})

    def check() -> bool:
        try:
            with probe.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    return check


def start_db() -> None:
    subprocess.run(
        ["docker", "compose", "up", "-d"],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


# Every subprocess below reads its output as UTF-8: the Vercel CLI prints symbols (●, ▲) that
# Windows' default code page can't decode, which crashed the reader and lost the output.


def deploy_refusal(branch: str, web_changes: str) -> str | None:
    """Why the web code on disk mustn't be deployed, or None.

    The build ships the working tree, so a morning run during feature work would
    publish half-finished pages.
    """
    if branch != DEPLOY_BRANCH:
        return f"not deploying: the checkout is on {branch!r}, not {DEPLOY_BRANCH!r}"
    if web_changes.strip():
        return "not deploying: web/ has uncommitted changes"
    return None


def deployment_url(output: str) -> str:
    """The deployment URL ``vercel deploy`` printed, wherever it appears on a line.

    The CLI prefixes it ("Production: https://...  [2s]"), so take the last *.vercel.app
    address in the output rather than a line that is only a URL.
    """
    urls = re.findall(r"https://[\w.-]+\.vercel\.app", output)
    return urls[-1] if urls else "(no URL printed)"


def vercel_deploy() -> str:
    """Build and deploy web/ to production with the Vercel CLI, if the checkout allows it."""

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args],
            cwd=REPO,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        ).stdout

    refusal = deploy_refusal(
        git("rev-parse", "--abbrev-ref", "HEAD").strip(), git("status", "--porcelain", "--", "web")
    )
    if refusal:
        return refusal
    subprocess.run(
        ["vercel", "build", "--prod", "--yes"],
        cwd=WEB,
        check=True,
        capture_output=True,
        text=True,
        shell=True,
    )
    out = subprocess.run(
        ["vercel", "deploy", "--prebuilt", "--prod", "--yes"],
        cwd=WEB, check=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
        shell=True,
    )  # fmt: skip
    # The Vercel CLI prints the deployment URL to stderr, its progress to stdout: read both.
    return f"deployed {deployment_url(out.stdout + chr(10) + out.stderr)}"
