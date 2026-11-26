"""M2: reconcile the loaded data against itself before any model trusts it.

Each check returns a :class:`Result` with one value per season where that makes
sense. Severity decides what a breach means:

- ``error``: the data is wrong in a way the reports would repeat (scores that
  do not add up, plays on the wrong team). The nightly run stops on one.
- ``warn``: a known limit of the data. The report and the methodology page say
  so, and the model is built around it (see the ``why`` on each check).

The SQL is portable (no Postgres casts) so the test suite runs it on SQLite.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from sqlalchemy import Engine, text

from jax.config import TEAM

SCRIMMAGE = "(p.is_pass OR p.is_rush)"


class Status(Enum):
    OK = "ok"
    WARN = "warn"
    FAIL = "fail"


@dataclass(frozen=True)
class Result:
    name: str
    severity: str  # "error" | "warn"
    status: Status
    summary: str
    why: str
    by_season: dict[int, float] = field(default_factory=dict)


@dataclass(frozen=True)
class Check:
    name: str
    severity: str
    why: str
    run: Callable[[Engine], tuple[bool, str, dict[int, float]]]


def _rows(engine: Engine, sql: str, **params: object) -> list[tuple[Any, ...]]:
    with engine.connect() as conn:
        return [tuple(r) for r in conn.execute(text(sql), params).all()]


def _count_check(sql: str, noun: str) -> Callable[[Engine], tuple[bool, str, dict[int, float]]]:
    """A check that passes when ``sql`` (season, n) finds no offending rows."""

    def run(engine: Engine) -> tuple[bool, str, dict[int, float]]:
        found = {int(s): float(n) for s, n in _rows(engine, sql) if n}
        total = int(sum(found.values()))
        return total == 0, f"{total} {noun}" if total else f"no {noun}", found

    return run


def _rate_check(
    sql: str, *, at_least: float | None = None, at_most: float | None = None, what: str
) -> Callable[[Engine], tuple[bool, str, dict[int, float]]]:
    """A check that every season's rate from ``sql`` (season, rate) is within bounds."""

    def run(engine: Engine) -> tuple[bool, str, dict[int, float]]:
        rates = {int(s): round(float(r), 4) for s, r in _rows(engine, sql) if r is not None}
        bad = {
            s: r
            for s, r in rates.items()
            if (at_least is not None and r < at_least) or (at_most is not None and r > at_most)
        }
        bound = f">= {at_least:.1%}" if at_least is not None else f"<= {at_most:.2%}"
        if not bad:
            return True, f"{what} {bound} every season", rates
        shown = ", ".join(f"{s}: {r:.1%}" for s, r in sorted(bad.items()))
        return False, f"{what} outside {bound} in {shown}", rates

    return run


def _rate(condition: str, where: str) -> str:
    return (
        f"SELECT p.season, AVG(CASE WHEN {condition} THEN 1.0 ELSE 0.0 END) "
        f"FROM plays p WHERE {where} GROUP BY p.season"
    )


def _published_participation(engine: Engine) -> Callable[[], set[int]]:
    def seasons() -> set[int]:
        rows = _rows(engine, "SELECT DISTINCT season FROM plays WHERE has_participation")
        return {int(r[0]) for r in rows}

    return seasons


def _participation_published(engine: Engine) -> tuple[bool, str, dict[int, float]]:
    """Report, don't fail: which seasons nflverse has published participation for."""
    all_seasons = {int(r[0]) for r in _rows(engine, "SELECT DISTINCT season FROM plays")}
    missing = sorted(all_seasons - _published_participation(engine)())
    if not missing:
        return True, "published for every season", {}
    return (
        False,
        f"not published for {', '.join(map(str, missing))}: those seasons use FTN features only",
        {s: 0.0 for s in missing},
    )


def _jax_full_seasons(engine: Engine) -> tuple[bool, str, dict[int, float]]:
    """Every finished regular season has 17 Jaguars games, each with Jaguars plays."""
    rows = _rows(
        engine,
        """
        SELECT g.season,
               COUNT(*) AS games,
               SUM(CASE WHEN EXISTS (SELECT 1 FROM plays p
                                     WHERE p.game_id = g.game_id AND p.posteam = :team)
                        THEN 1 ELSE 0 END) AS with_plays,
               SUM(CASE WHEN g.home_score IS NULL THEN 1 ELSE 0 END) AS unplayed
        FROM games g
        WHERE g.game_type = 'REG' AND (g.home_team = :team OR g.away_team = :team)
        GROUP BY g.season
        """,
        team=TEAM,
    )
    problems = []
    played: dict[int, float] = {}
    for season, games, with_plays, unplayed in rows:
        played[int(season)] = float(with_plays)
        if games != 17:
            problems.append(f"{season}: {games} games scheduled")
        if with_plays != games - unplayed:
            problems.append(f"{season}: {games - unplayed} played, {with_plays} with plays")
    if problems:
        return False, "; ".join(problems), played
    return True, f"17 games a season, every played one has {TEAM} plays", played


CHECKS: list[Check] = [
    Check(
        "completed_games_have_plays",
        "error",
        "A final score with no plays means a game silently missing from every rate.",
        _count_check(
            """
            SELECT g.season, COUNT(*) FROM games g
            WHERE g.home_score IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM plays p WHERE p.game_id = g.game_id)
            GROUP BY g.season
            """,
            "completed games without plays",
        ),
    ),
    Check(
        "final_scores_match",
        "error",
        "The play-by-play's running score must end on the schedule's final score; if not, "
        "plays are missing or duplicated.",
        _count_check(
            """
            SELECT g.season, COUNT(*) FROM games g
            JOIN (SELECT game_id, MAX(total_home_score) AS h, MAX(total_away_score) AS a
                  FROM plays GROUP BY game_id) f ON f.game_id = g.game_id
            WHERE g.home_score IS NOT NULL AND (f.h <> g.home_score OR f.a <> g.away_score)
            GROUP BY g.season
            """,
            "games whose play-by-play score differs from the final",
        ),
    ),
    Check(
        "play_teams_belong_to_game",
        "error",
        "A play credited to a team not in the game would land in the wrong team's tendencies.",
        _count_check(
            """
            SELECT p.season, COUNT(*) FROM plays p JOIN games g ON g.game_id = p.game_id
            WHERE (p.posteam IS NOT NULL AND p.posteam NOT IN (g.home_team, g.away_team))
               OR (p.defteam IS NOT NULL AND p.defteam NOT IN (g.home_team, g.away_team))
               OR p.posteam = p.defteam
            GROUP BY p.season
            """,
            "plays with a team outside the game",
        ),
    ),
    Check(
        "jaguars_schedule_complete",
        "error",
        "Every report is about the Jaguars: a missing Jaguars game is the costliest gap.",
        _jax_full_seasons,
    ),
    Check(
        "scrimmage_epa_present",
        "error",
        "EPA is the outcome measure; it must exist on (nearly) every pass and run.",
        _rate_check(_rate("p.epa IS NOT NULL", SCRIMMAGE), at_least=0.999, what="EPA present on"),
    ),
    Check(
        "situation_valid",
        "error",
        "Down, distance and field position are the model's core inputs.",
        _rate_check(
            _rate(
                "p.down BETWEEN 1 AND 4 AND p.ydstogo >= 1 AND p.yardline_100 BETWEEN 1 AND 99"
                " AND p.ydstogo <= p.yardline_100",
                f"{SCRIMMAGE} AND p.down IS NOT NULL",
            ),
            at_least=0.999,
            what="valid down/distance/yardline on",
        ),
    ),
    Check(
        "ftn_scrimmage_coverage",
        "error",
        "Motion, play-action, box and blitz come only from FTN. 2022 also skips kickoffs and "
        "extra points, which is why this counts snaps only.",
        _rate_check(_rate("p.ftn_charted", SCRIMMAGE), at_least=0.99, what="FTN charted on"),
    ),
    Check(
        "shotgun_agrees_with_ftn",
        "warn",
        "pbp's shotgun flag and FTN's QB alignment describe the same thing from two sources.",
        _rate_check(
            _rate(
                "(p.qb_location IN ('S', 'P') AND p.shotgun) OR (p.qb_location = 'U' "
                "AND NOT p.shotgun)",
                f"{SCRIMMAGE} AND p.qb_location IS NOT NULL",
            ),
            at_least=0.97,
            what="agreement on",
        ),
    ),
    Check(
        "play_action_only_on_passes",
        "warn",
        "Play-action on a designed run is a charting error.",
        _rate_check(
            _rate("p.is_play_action", "p.is_rush AND p.ftn_charted"),
            at_most=0.001,
            what="play-action on runs",
        ),
    ),
    Check(
        "participation_published",
        "warn",
        "Personnel, formation and coverage come from nflverse participation, which is "
        "published after the season. Without it, the in-season model uses FTN features only.",
        _participation_published,
    ),
    Check(
        "formation_agrees_with_ftn",
        "warn",
        "2022 participation came from a different source than 2023+; its formation agrees "
        "with FTN's QB alignment ~90% of the time, so 2022 formation is not used as a feature.",
        _rate_check(
            _rate(
                "(p.offense_formation IN ('SHOTGUN', 'PISTOL')) = (p.qb_location IN ('S', 'P'))",
                f"{SCRIMMAGE} AND p.qb_location IS NOT NULL AND p.offense_formation IS NOT NULL",
            ),
            at_least=0.97,
            what="agreement on",
        ),
    ),
    Check(
        "coverage_charted_on_passes",
        "warn",
        "Coverage shell is charted on ~84% of 2022 passes, 99%+ after: 2022 coverage "
        "tendencies are shown with their smaller sample.",
        _rate_check(
            _rate("p.defense_coverage IS NOT NULL", "p.is_pass AND p.has_participation"),
            at_least=0.95,
            what="coverage charted on",
        ),
    ),
]


def run_all(engine: Engine) -> list[Result]:
    results = []
    for check in CHECKS:
        passed, summary, by_season = check.run(engine)
        breach = Status.FAIL if check.severity == "error" else Status.WARN
        status = Status.OK if passed else breach
        results.append(Result(check.name, check.severity, status, summary, check.why, by_season))
    return results
