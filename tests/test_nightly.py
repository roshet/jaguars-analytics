"""The nightly run's order and stopping rules, with every step faked."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session

from jax import nightly
from jax.audit.checks import Result, Status
from jax.config import Settings
from jax.db.migrate import upgrade
from jax.db.schema import PipelineRun
from jax.ingest.sources import Fetched
from jax.pipeline import FetchResult

NOW = datetime(2026, 12, 12, 7, tzinfo=UTC)


@pytest.fixture
def engine(tmp_path: Path) -> Engine:
    url = f"sqlite:///{tmp_path / 'n.db'}"
    upgrade(url)
    return create_engine(url)


class Fakes:
    """Stand-ins for every pipeline step, recording the order they ran in."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *, audit_fails: bool = False,
                 participation: int = 0, raise_in: str | None = None) -> None:  # fmt: skip
        self.calls: list[str] = []
        self.audit_fails, self.participation, self.raise_in = audit_fails, participation, raise_in
        p = nightly.pipeline
        monkeypatch.setattr(p, "current_season", lambda: 2026)
        monkeypatch.setattr(p, "fetch_seasons", self.step("fetch", self.fetched))
        monkeypatch.setattr(p, "load_seasons", self.step("load", lambda *a: {2026: (272, 33605)}))
        monkeypatch.setattr(p, "run_audit", self.step("audit", self.audit))
        monkeypatch.setattr(
            p, "build_model", self.step("model", lambda *a: SimpleNamespace(snaps=[0] * 5))
        )
        monkeypatch.setattr(
            p, "build_decisions", self.step("decisions", lambda *a: SimpleNamespace(fourth=[0] * 3))
        )
        monkeypatch.setattr(p, "export", self.step("export", self.exported))

    def step(self, name: str, result: Any) -> Any:
        def run(*args: Any, **kwargs: Any) -> Any:
            self.calls.append(name)
            if self.raise_in == name:
                raise RuntimeError(f"{name} broke")
            return result(*args, **kwargs)

        return run

    def fetched(self, *a: Any, **k: Any) -> list[FetchResult]:
        part = Fetched.DOWNLOADED if self.participation else Fetched.UNAVAILABLE
        return [
            FetchResult("pbp", 2026, Fetched.DOWNLOADED, 33605),
            FetchResult("participation", 2026, part, self.participation),
        ]

    def audit(self, *a: Any) -> list[Result]:
        status = Status.FAIL if self.audit_fails else Status.OK
        return [
            Result("final_scores_match", "error", status, "s", "w"),
            Result("participation_published", "warn", Status.WARN, "s", "w"),
        ]

    def exported(self, *a: Any) -> tuple[Any, list[str]]:
        index = SimpleNamespace(
            data_through=date(2026, 12, 6), next_opponent=SimpleNamespace(team="PIT")
        )
        return index, []


def hooks(*, ready: list[bool] | None = None, deployed: list[str] | None = None) -> nightly.Hooks:
    states = iter(ready or [True])
    log = deployed if deployed is not None else []
    return nightly.Hooks(
        db_ready=lambda: next(states, True),
        start_db=lambda: log.append("start_db"),
        deploy=lambda: (log.append("deploy"), "deployed https://x.vercel.app")[1],
        sleep=lambda s: None,
    )


def _recorded(engine: Engine) -> PipelineRun:
    with Session(engine) as s:
        return s.scalars(select(PipelineRun)).one()


def test_every_step_runs_in_order_and_is_recorded(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    fakes = Fakes(monkeypatch)
    run = nightly.run_nightly(engine, Settings(), hooks(), now=NOW)
    assert fakes.calls == ["fetch", "load", "audit", "model", "decisions", "export"]
    assert (run.status, run.stage) == ("ok", "deploy")
    assert "skipped (run with --deploy)" in run.detail and "next PIT" in run.detail
    assert _recorded(engine).status == "ok"


def test_deploys_only_when_asked(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    Fakes(monkeypatch)
    log: list[str] = []
    nightly.run_nightly(engine, Settings(), hooks(deployed=log), now=NOW)
    assert log == []
    run = nightly.run_nightly(engine, Settings(), hooks(deployed=log), deploy=True, now=NOW)
    assert log == ["deploy"] and "deployed https://x.vercel.app" in run.detail


def test_a_failed_audit_blocks_the_rebuild_and_the_deploy(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    fakes = Fakes(monkeypatch, audit_fails=True)
    log: list[str] = []
    run = nightly.run_nightly(engine, Settings(), hooks(deployed=log), deploy=True, now=NOW)
    assert fakes.calls == ["fetch", "load", "audit"]
    assert (run.status, run.stage) == ("blocked", "audit") and log == []
    assert "final_scores_match" in run.detail


def test_a_failing_step_stops_the_run_and_says_which(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    fakes = Fakes(monkeypatch, raise_in="model")
    run = nightly.run_nightly(engine, Settings(), hooks(), deploy=True, now=NOW)
    assert fakes.calls == ["fetch", "load", "audit", "model"]
    assert (run.status, run.stage) == ("failed", "model") and "model broke" in run.detail


def test_starts_the_database_and_waits_for_it(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    Fakes(monkeypatch)
    log: list[str] = []
    run = nightly.run_nightly(
        engine, Settings(), hooks(ready=[False, False, True], deployed=log), now=NOW
    )
    assert log == ["start_db"] and run.status == "ok"


def test_gives_up_on_a_database_that_never_starts(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    Fakes(monkeypatch)
    never = nightly.Hooks(
        db_ready=lambda: False, start_db=lambda: None, deploy=lambda: "", sleep=lambda s: None
    )
    with pytest.raises(RuntimeError, match="not reachable"):
        nightly.run_nightly(engine, Settings(), never, now=NOW)


def test_published_participation_is_a_notice_not_a_failure(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    Fakes(monkeypatch, participation=30000)
    run = nightly.run_nightly(engine, Settings(), hooks(), now=NOW)
    assert run.status == "ok" and "NOTICE: nflverse has published 2026 participation" in run.detail


@pytest.mark.parametrize(
    ("branch", "changes", "refused"),
    [("master", "", False), ("m8-nightly", "", True), ("master", " M web/src/App.tsx\n", True)],
)
def test_deploy_refuses_feature_work(branch: str, changes: str, refused: bool) -> None:
    assert (nightly.deploy_refusal(branch, changes) is not None) is refused


def test_deployment_url_is_the_last_vercel_app_address() -> None:
    out = "Vercel CLI 54.5.0\nInspect: https://vercel.com/x\nhttps://jaguars-analytics-abc.vercel.app\n"
    assert nightly.deployment_url(out) == "https://jaguars-analytics-abc.vercel.app"
    assert nightly.deployment_url("nothing") == "(no URL printed)"
    url = "https://jaguars-analytics-9665j634o-roshets-projects.vercel.app"
    prefixed = f"Inspect: https://vercel.com/roshets-projects/x [1s]\nProduction: {url} [2s]\n"
    assert nightly.deployment_url(prefixed) == url
