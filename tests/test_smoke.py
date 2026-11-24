from typer.testing import CliRunner

from jax.cli import app
from jax.config import TEAM, Settings


def test_info_runs() -> None:
    result = CliRunner().invoke(app, ["info"])
    assert result.exit_code == 0
    assert "team=JAX" in result.output


def test_defaults_point_at_local_port() -> None:
    assert TEAM == "JAX"
    assert ":5434/" in Settings().database_url


def test_migrations_apply_on_sqlite(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from sqlalchemy import create_engine, inspect

    from jax.db.migrate import upgrade

    url = f"sqlite:///{tmp_path / 'm.db'}"
    upgrade(url)
    assert "pipeline_runs" in inspect(create_engine(url)).get_table_names()
