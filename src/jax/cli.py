"""Command line entry point: ``jax``."""

from __future__ import annotations

from typing import Annotated

import nflreadpy as nfl
import typer
from rich.console import Console
from rich.table import Table

from jax import __version__
from jax.config import FIRST_CHARTED_SEASON, TEAM, get_settings
from jax.db.load import season_counts
from jax.db.session import make_engine
from jax.ingest.sources import DATASETS, Fetched

app = typer.Typer(
    name="jax",
    help="Jaguars Analytics - nflverse ingestion, self-scout and tendency reports.",
    no_args_is_help=True,
    add_completion=False,
)
db_app = typer.Typer(help="Manage the local database.")
app.add_typer(db_app, name="db")

console = Console()


@app.command()
def info() -> None:
    """Show the version and where data lives."""
    settings = get_settings()
    console.print(f"jaguars-analytics {__version__}  team={TEAM}")
    console.print(f"database  {settings.database_url}")
    console.print(f"cache     {settings.resolve(settings.cache_dir)}")
    console.print(f"export    {settings.resolve(settings.export_dir)}")


@db_app.command("upgrade")
def db_upgrade() -> None:
    """Apply all migrations."""
    from jax.db.migrate import upgrade

    upgrade()
    console.print("[green]Database is up to date.[/green]")


ingest_app = typer.Typer(help="Archive nflverse data and load it into the database.")
app.add_typer(ingest_app, name="ingest")

SeasonsOpt = Annotated[
    str, typer.Option("--seasons", help="A season or range, e.g. 2025 or 2022-2026.")
]


def parse_seasons(text: str) -> list[int]:
    """``"2022-2026"`` -> ``[2022, ..., 2026]``; ``"2025"`` -> ``[2025]``."""
    lo, _, hi = text.partition("-")
    first, last = int(lo), int(hi or lo)
    if last < first:
        raise typer.BadParameter(f"{text}: range runs backwards")
    if first < FIRST_CHARTED_SEASON:
        raise typer.BadParameter(f"{text}: FTN charting starts in {FIRST_CHARTED_SEASON}")
    return list(range(first, last + 1))


def _default_seasons() -> str:
    return f"{FIRST_CHARTED_SEASON}-{nfl.get_current_season()}"


@ingest_app.command("fetch")
def ingest_fetch(
    seasons: SeasonsOpt = "",
    refresh: Annotated[bool, typer.Option(help="Re-download finished seasons too.")] = False,
) -> None:
    """Download each dataset per season into data/cache (the current season always)."""
    from jax import pipeline

    wanted = parse_seasons(seasons or _default_seasons())
    results = pipeline.fetch_seasons(get_settings(), wanted, refresh=refresh)
    table = Table("dataset", *[str(s) for s in wanted])
    for dataset in DATASETS:
        cells = [
            "-" if r.outcome is Fetched.UNAVAILABLE else f"{r.rows:,} {r.outcome.value}"
            for r in results
            if r.dataset == dataset
        ]
        table.add_row(dataset, *cells)
    console.print(table)


@ingest_app.command("load")
def ingest_load(seasons: SeasonsOpt = "") -> None:
    """Normalize the archived seasons and replace them in the database."""
    from jax import pipeline

    engine = make_engine()
    try:
        loaded = pipeline.load_seasons(
            engine, get_settings(), parse_seasons(seasons or _default_seasons())
        )
    except LookupError as exc:
        console.print(f"[red]{exc}: run `jax ingest fetch` first.[/red]")
        raise typer.Exit(code=1) from exc
    for season, (games, plays) in loaded.items():
        console.print(f"{season}: {games} games, {plays:,} plays")
    table = Table("season", "games", "plays", "FTN charted", "participation")
    for row in season_counts(engine):
        table.add_row(*[f"{v:,}" if i else str(v) for i, v in enumerate(row)])
    console.print(table)


@app.command()
def audit() -> None:
    """Reconcile the loaded data (M2). Exits 1 if any error-level check fails."""
    from jax import pipeline
    from jax.audit.checks import Status

    results = pipeline.run_audit(make_engine(), get_settings())
    colour = {Status.OK: "green", Status.WARN: "yellow", Status.FAIL: "red"}
    table = Table("check", "status", "finding")
    for r in results:
        table.add_row(r.name, f"[{colour[r.status]}]{r.status.value}[/]", r.summary)
    console.print(table)
    failed = [r.name for r in results if r.status is Status.FAIL]
    if failed:
        console.print(f"[red]Audit failed: {', '.join(failed)}[/red]")
        raise typer.Exit(code=1)
    warnings = sum(r.status is Status.WARN for r in results)
    console.print(f"[green]Audit passed[/green] ({warnings} known limits)")


model_app = typer.Typer(help="The pre-snap predictability model (M3).")
app.add_typer(model_app, name="model")


@model_app.command("build")
def model_build(
    team: Annotated[str, typer.Option(help="Whose tells to print.")] = TEAM,
) -> None:
    """Fit the league model and team layer, save predictions, print validation and tells."""
    from jax import pipeline
    from jax.analytics import predictability

    run = pipeline.build_model(make_engine(), get_settings())
    snaps = run.snaps
    console.print(f"{len(snaps):,} snaps, seasons {snaps['season'].min()}-{snaps['season'].max()}")

    report = predictability.validation(run)
    table = Table("model", "log-loss", "Brier", "accuracy", title="Out-of-season validation")
    for m in report["models"]:  # type: ignore[attr-defined]
        o = m["overall"]
        table.add_row(
            m["name"], f"{o['log_loss']:.4f}", f"{o['brier']:.4f}", f"{o['accuracy']:.1%}"
        )
    console.print(table)
    console.print(f"team-layer prior weight k = {run.k:g} (about {run.k / 0.24:.0f} snaps of film)")

    teams = predictability.team_table(run)
    mine = teams[teams["team"] == team]
    table = Table(
        "season", "readable by league habits", "readable with film", "film gain", title=team
    )
    for r in mine.itertuples():
        table.add_row(
            str(r.season), f"#{r.rank_league} of 32", f"#{r.rank_film} of 32", f"{r.film_gain:+.4f}"
        )
    console.print(table)

    found = predictability.tells(run, team, run.current_season)
    table = Table(
        "down",
        "look",
        "snaps",
        "pass rate",
        "estimate (80%)",
        "league expects",
        title=f"{team} {run.current_season}: strongest tendencies (neutral snaps)",
    )
    for r in found.head(12).itertuples():
        mark = {"tell": "  TELL", "watch": "  watch", "none": ""}[r.status]
        table.add_row(
            r.down_group,
            r.look,
            str(r.snaps),
            f"{r.observed:.0%}",
            f"{r.estimate:.0%} ({r.low:.0%}-{r.high:.0%})",
            f"{r.expected:.0%}{mark}",
        )
    console.print(table)
    console.print(
        "TELL survives the chance test across every bucket; watch is outside the 80% interval only"
    )


export_app = typer.Typer(help="Export page data for the static site (M4+).")
app.add_typer(export_app, name="export")


@export_app.command("static")
def export_static_cmd(
    team: Annotated[str, typer.Option(help="Whose pages to build.")] = TEAM,
) -> None:
    """Write web/public/data from the last saved model run (no refit)."""
    from datetime import UTC, datetime

    from jax import pipeline

    try:
        index, notes = pipeline.export(make_engine(), get_settings(), team, datetime.now(UTC))
    except LookupError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    for note in notes:
        console.print(f"[yellow]{note}[/yellow]")
    nxt = index.next_opponent
    console.print(
        f"Exported {team} {index.current_season} (data through {index.data_through}): self-scout "
        f"and {len(index.opponents)} opponent pages"
        + (f"; next: week {nxt.week} {'vs' if nxt.jax_home else 'at'} {nxt.team}" if nxt else "")
    )


@export_app.command("schema")
def export_schema() -> None:
    """Write the pages' JSON schemas for the web app (then: cd web && npm run gen:types)."""
    from jax.config import PROJECT_ROOT
    from jax.export import write_schemas

    for path in write_schemas(PROJECT_ROOT / "web" / "src" / "types"):
        console.print(f"wrote {path}")


decisions_app = typer.Typer(help="The 4th-down decision audit (M6).")
app.add_typer(decisions_app, name="decisions")


@decisions_app.command("build")
def decisions_build() -> None:
    """Fit the win-probability and supporting models, grade every 4th down, save the results."""
    from jax import pipeline
    from jax.analytics import decisions

    audit = pipeline.build_decisions(make_engine(), get_settings())
    v = decisions.validation(audit)
    console.print(
        f"{v['decisions']:,} 4th downs graded {v['verdicts']}; WP log-loss {v['log_loss']} "
        f"(nflverse {v['log_loss_nflverse']})"
    )
    f = audit.fourth
    mine = f[(f["posteam"] == TEAM) & (f["season"] == audit.in_progress)]
    against = int((mine["verdict"] == "disagree").sum())
    console.print(
        f"{TEAM} {audit.in_progress}: {len(mine)} decisions, {against} against the model, "
        f"{mine['cost'].sum():.2f} wins of win probability given up"
    )


@app.command()
def nightly(
    deploy: Annotated[
        bool, typer.Option("--deploy/--no-deploy", help="Deploy to Vercel after a clean rebuild.")
    ] = False,
) -> None:
    """Refresh the season, rebuild every page, and optionally deploy (M8). Logs to data/logs.

    Exit codes: 0 rebuilt, 1 a step failed, 3 the audit blocked the rebuild.
    """
    import logging
    from datetime import date

    from jax import nightly as nightly_run
    from jax.config import PROJECT_ROOT

    logs = PROJECT_ROOT / "data" / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(logs / f"nightly-{date.today().isoformat()}.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
    engine = make_engine()
    hooks = nightly_run.Hooks(
        db_ready=nightly_run.db_ready(engine),
        start_db=nightly_run.start_db,
        deploy=nightly_run.vercel_deploy,
    )
    try:
        run = nightly_run.run_nightly(engine, get_settings(), hooks, deploy=deploy)
    except RuntimeError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    colour = {"ok": "green", "blocked": "yellow", "failed": "red"}.get(run.status, "white")
    console.print(f"[{colour}]run {run.run_id}: {run.status}[/] (stopped at {run.stage})")
    console.print(run.detail or "")
    raise typer.Exit(code={"ok": 0, "blocked": 3}.get(run.status, 1))


if __name__ == "__main__":
    app()
