"""The normalized schema: run bookkeeping, games, and plays."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, MetaData, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class PipelineRun(Base):
    """One nightly run: when, how far it got, and why it stopped."""

    __tablename__ = "pipeline_runs"

    run_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16))  # running | ok | failed | blocked
    stage: Mapped[str | None] = mapped_column(String(32))
    detail: Mapped[str | None] = mapped_column(Text)


class Game(Base):
    """One game, from the nflverse schedule. Future games have null scores."""

    __tablename__ = "games"

    game_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    season: Mapped[int] = mapped_column(Integer, index=True)
    game_type: Mapped[str] = mapped_column(String(8))  # REG, WC, DIV, CON, SB
    week: Mapped[int] = mapped_column(Integer)
    gameday: Mapped[date] = mapped_column(Date)
    home_team: Mapped[str] = mapped_column(String(4))
    away_team: Mapped[str] = mapped_column(String(4))
    home_score: Mapped[int | None] = mapped_column(Integer)
    away_score: Mapped[int | None] = mapped_column(Integer)
    spread_line: Mapped[float | None] = mapped_column(Float)
    total_line: Mapped[float | None] = mapped_column(Float)
    roof: Mapped[str | None] = mapped_column(String(16))
    home_coach: Mapped[str | None] = mapped_column(String(64))
    away_coach: Mapped[str | None] = mapped_column(String(64))


class Play(Base):
    """One play-by-play row, with its FTN charting and (2016-2025 only) participation.

    ``ftn_charted`` and ``has_participation`` say which enrichments exist, so the
    model never mistakes "not charted" for "no motion" or "no blitz".
    """

    __tablename__ = "plays"

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.game_id", ondelete="CASCADE"), primary_key=True
    )
    play_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    season: Mapped[int] = mapped_column(Integer, index=True)
    week: Mapped[int] = mapped_column(Integer)
    season_type: Mapped[str] = mapped_column(String(4))
    posteam: Mapped[str | None] = mapped_column(String(4), index=True)
    defteam: Mapped[str | None] = mapped_column(String(4), index=True)
    qtr: Mapped[int | None] = mapped_column(Integer)
    down: Mapped[int | None] = mapped_column(Integer)
    ydstogo: Mapped[int | None] = mapped_column(Integer)
    yardline_100: Mapped[int | None] = mapped_column(Integer)
    goal_to_go: Mapped[bool | None] = mapped_column(Boolean)
    half_seconds_remaining: Mapped[int | None] = mapped_column(Integer)
    game_seconds_remaining: Mapped[int | None] = mapped_column(Integer)
    score_differential: Mapped[int | None] = mapped_column(Integer)
    total_home_score: Mapped[int | None] = mapped_column(Integer)
    total_away_score: Mapped[int | None] = mapped_column(Integer)
    posteam_timeouts_remaining: Mapped[int | None] = mapped_column(Integer)
    defteam_timeouts_remaining: Mapped[int | None] = mapped_column(Integer)
    play_type: Mapped[str | None] = mapped_column(String(16))
    is_pass: Mapped[bool | None] = mapped_column(Boolean)
    is_rush: Mapped[bool | None] = mapped_column(Boolean)
    qb_dropback: Mapped[bool | None] = mapped_column(Boolean)
    shotgun: Mapped[bool | None] = mapped_column(Boolean)
    no_huddle: Mapped[bool | None] = mapped_column(Boolean)
    penalty: Mapped[bool | None] = mapped_column(Boolean)
    two_point_attempt: Mapped[bool | None] = mapped_column(Boolean)
    timeout: Mapped[bool | None] = mapped_column(Boolean)
    timeout_team: Mapped[str | None] = mapped_column(String(4))
    yards_gained: Mapped[int | None] = mapped_column(Integer)
    ep: Mapped[float | None] = mapped_column(Float)
    epa: Mapped[float | None] = mapped_column(Float)
    success: Mapped[bool | None] = mapped_column(Boolean)
    wp: Mapped[float | None] = mapped_column(Float)
    wpa: Mapped[float | None] = mapped_column(Float)
    xpass: Mapped[float | None] = mapped_column(Float)
    field_goal_result: Mapped[str | None] = mapped_column(String(16))
    kick_distance: Mapped[int | None] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(Text)
    # FTN charting (2022+)
    ftn_charted: Mapped[bool] = mapped_column(Boolean)
    qb_location: Mapped[str | None] = mapped_column(String(2))  # S, U, P
    n_offense_backfield: Mapped[int | None] = mapped_column(Integer)
    n_defense_box: Mapped[int | None] = mapped_column(Integer)
    is_motion: Mapped[bool | None] = mapped_column(Boolean)
    is_play_action: Mapped[bool | None] = mapped_column(Boolean)
    is_rpo: Mapped[bool | None] = mapped_column(Boolean)
    is_screen_pass: Mapped[bool | None] = mapped_column(Boolean)
    n_blitzers: Mapped[int | None] = mapped_column(Integer)
    n_pass_rushers: Mapped[int | None] = mapped_column(Integer)
    # nflverse participation (not published in-season)
    has_participation: Mapped[bool] = mapped_column(Boolean)
    offense_personnel: Mapped[str | None] = mapped_column(String(4))  # "11", "12", ...
    offense_formation: Mapped[str | None] = mapped_column(String(16))
    defense_man_zone: Mapped[str | None] = mapped_column(String(8))  # MAN, ZONE
    defense_coverage: Mapped[str | None] = mapped_column(String(12))
    was_pressure: Mapped[bool | None] = mapped_column(Boolean)


class PlayPrediction(Base):
    """The predictability model's out-of-sample P(dropback) for one snap (M3)."""

    __tablename__ = "play_predictions"

    game_id: Mapped[str] = mapped_column(
        ForeignKey("games.game_id", ondelete="CASCADE"), primary_key=True
    )
    play_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    p_baseline: Mapped[float] = mapped_column(Float)
    p_situation: Mapped[float] = mapped_column(Float)
    p_league: Mapped[float] = mapped_column(Float)
    p_team: Mapped[float] = mapped_column(Float)
