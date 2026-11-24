"""Command line entry point: ``jax``."""

from __future__ import annotations

import typer
from rich.console import Console

from jax import __version__
from jax.config import TEAM, get_settings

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
