"""Command line entry point: ``jax``."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Annotated

import nflreadpy as nfl
import typer
from rich.console import Console
from rich.table import Table

from jax import __version__
from jax.config import FIRST_CHARTED_SEASON, TEAM, get_settings
from jax.db.load import replace_season, season_counts
from jax.db.session import make_engine
from jax.ingest.normalize import build_games, build_plays
from jax.ingest.sources import DATASETS, Fetched, fetch, read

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
    settings = get_settings()
    cache_dir = settings.resolve(settings.cache_dir)
    current = nfl.get_current_season()
    table = Table("dataset", *[str(s) for s in parse_seasons(seasons or _default_seasons())])
    for dataset in DATASETS.values():
        cells = []
        for season in parse_seasons(seasons or _default_seasons()):
            outcome, rows = fetch(dataset, season, cache_dir, refresh=refresh or season == current)
            cells.append("-" if outcome is Fetched.UNAVAILABLE else f"{rows:,} {outcome.value}")
        table.add_row(dataset.name, *cells)
    console.print(table)


@ingest_app.command("load")
def ingest_load(seasons: SeasonsOpt = "") -> None:
    """Normalize the archived seasons and replace them in the database."""
    settings = get_settings()
    cache_dir = settings.resolve(settings.cache_dir)
    engine = make_engine()
    for season in parse_seasons(seasons or _default_seasons()):
        schedules, pbp = read(cache_dir, "schedules", season), read(cache_dir, "pbp", season)
        if schedules is None or pbp is None:
            console.print(f"[red]{season}: not archived; run `jax ingest fetch` first.[/red]")
            raise typer.Exit(code=1)
        games = build_games(schedules)
        plays = build_plays(
            pbp, read(cache_dir, "ftn", season), read(cache_dir, "participation", season)
        )
        replace_season(engine, season, games, plays)
        console.print(f"{season}: {games.height} games, {plays.height:,} plays")
    table = Table("season", "games", "plays", "FTN charted", "participation")
    for row in season_counts(engine):
        table.add_row(*[f"{v:,}" if i else str(v) for i, v in enumerate(row)])
    console.print(table)


@app.command()
def audit() -> None:
    """Reconcile the loaded data (M2). Exits 1 if any error-level check fails."""
    from jax.audit.checks import Status, run_all

    settings = get_settings()
    results = run_all(make_engine())
    colour = {Status.OK: "green", Status.WARN: "yellow", Status.FAIL: "red"}
    table = Table("check", "status", "finding")
    for r in results:
        table.add_row(r.name, f"[{colour[r.status]}]{r.status.value}[/]", r.summary)
    console.print(table)

    out = settings.resolve(settings.audit_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps([{**asdict(r), "status": r.status.value} for r in results], indent=2),
        encoding="utf-8",
    )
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
    from jax.analytics import features, predictability, store

    settings = get_settings()
    engine = make_engine()
    snaps = features.load_snaps(engine)
    console.print(f"{len(snaps):,} snaps, seasons {snaps['season'].min()}-{snaps['season'].max()}")
    run = predictability.build(snaps)
    store.save(engine, run, settings.resolve(settings.models_dir))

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

    from jax.analytics import store
    from jax.export import export_static

    settings = get_settings()
    engine = make_engine()
    try:
        run = store.load(engine, settings.resolve(settings.models_dir))
    except LookupError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    out = settings.resolve(settings.export_dir)
    from jax.analytics import decisions

    try:
        graded = decisions.load_saved(settings.resolve(settings.models_dir))
    except LookupError as exc:
        console.print(f"[yellow]{exc}; skipping the game-management page[/yellow]")
        graded = None
    from jax.reports import method

    now = datetime.now(UTC)
    audit_path = settings.resolve(settings.audit_path)
    page = None
    if audit_path.exists():
        page = method.build(engine, settings.resolve(settings.models_dir), audit_path, now)
    else:
        console.print(
            "[yellow]no audit results: run `jax audit`; skipping the methodology page[/yellow]"
        )
    index = export_static(run, team, out, now, engine, graded, page)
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
    from jax.analytics import decisions

    settings = get_settings()
    audit = decisions.audit(decisions.load(make_engine()))
    decisions.save(audit, settings.resolve(settings.models_dir))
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
