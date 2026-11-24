"""Write normalized frames into the database, one season at a time.

A season is replaced whole: its games are deleted (plays cascade) and reinserted
in one transaction, so a reload is idempotent and a failure leaves the old data.
"""

from __future__ import annotations

import polars as pl
from sqlalchemy import Engine, Integer, Table, cast, delete, func, select

from jax.db.schema import Game, Play

_CHUNK = 5_000


def replace_season(engine: Engine, season: int, games: pl.DataFrame, plays: pl.DataFrame) -> None:
    game_ids = set(games["game_id"].to_list())
    orphans = plays.filter(~pl.col("game_id").is_in(game_ids))
    if orphans.height:
        raise ValueError(
            f"{season}: {orphans.height} plays belong to games missing from the schedule, "
            f"e.g. {orphans['game_id'][0]}"
        )
    with engine.begin() as conn:
        # Plays first: SQLite's cascade needs PRAGMA foreign_keys, which a caller may not set.
        conn.execute(delete(Play).where(Play.season == season))
        conn.execute(delete(Game).where(Game.season == season))
        tables: list[tuple[Table, pl.DataFrame]] = [
            (Game.__table__, games),  # type: ignore[list-item]
            (Play.__table__, plays),  # type: ignore[list-item]
        ]
        for table, frame in tables:
            columns = [c.name for c in table.columns]
            rows = frame.select(columns).to_dicts()
            for start in range(0, len(rows), _CHUNK):
                conn.execute(table.insert(), rows[start : start + _CHUNK])


def season_counts(engine: Engine) -> list[tuple[int, int, int, int, int]]:
    """(season, games, plays, FTN-charted plays, plays with participation) per season."""
    with engine.connect() as conn:
        games = dict(conn.execute(select(Game.season, func.count()).group_by(Game.season)).all())
        rows = conn.execute(
            select(
                Play.season,
                func.count(),
                func.sum(cast(Play.ftn_charted, Integer)),
                func.sum(cast(Play.has_participation, Integer)),
            )
            .group_by(Play.season)
            .order_by(Play.season)
        ).all()
    return [(s, games.get(s, 0), n, int(f or 0), int(p or 0)) for s, n, f, p in rows]
