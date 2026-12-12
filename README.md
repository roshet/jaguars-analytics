# Jaguars Analytics

**Weekly self-scout and opponent reports for the Jacksonville Jaguars, built the way an NFL quality-control
staff would use them.** Live at **[jaguars-analytics.vercel.app](https://jaguars-analytics.vercel.app)**,
rebuilt from fresh data every morning. One-page sample: **[docs/sample-report.pdf](docs/sample-report.pdf)**.

Public stats sites already rank offenses by EPA. A coaching staff doesn't need another ranking. It needs to know
**what its own offense gives away before the snap**, and **how this week's opponent tends to defend**. This
project answers both questions, and checks each answer against luck before it reports anything.

## What's on the site

| Page | The question it answers |
|---|---|
| **[Self-scout](https://jaguars-analytics.vercel.app/)** | Where are the Jaguars tipping their hand? A model predicts pass or run from what a defense sees before the snap, then flags the spots where the Jaguars depart from what the league would expect. |
| **[Opponent report](https://jaguars-analytics.vercel.app/?view=opponent)** | How does the next opponent defend: blitz rate, box counts and EPA allowed by down, and how it has defended each of the Jaguars' favourite looks. Two printable pages, for each of the 31 opponents. |
| **[Game management](https://jaguars-analytics.vercel.app/?view=decisions)** | Was each 4th-down call the one that gave the best chance to win? Every go, kick and punt is graded with a win-probability model. |
| **[Method](https://jaguars-analytics.vercel.app/?view=method)** | How every number is made and how far to trust it, with each technical term explained in plain words and a worked example. |

## Headline results

Every figure below is **out of sample**: each season is predicted by models that never saw it.

- **Predicting the play call before the snap: 76% accuracy**, against 71% for nflverse's public expected-pass
  model and 64% for down and distance alone (157,316 snaps, 2022–2026). The gain comes from what the offense shows
  before the snap: QB alignment, backs, motion, tempo and box count.
- **Tells are tested against luck.** Each one gets an exact chance test with a correction for the number of spots
  checked. On a simulated offense with no habits at all, the check catches false tells: without the test **54%** of
  seasons showed one, with it **4%**. The simulation reruns with every build.
- **The 4th-down audit's win-probability model beats nflverse's own** on log-loss (0.475 vs 0.502), and is
  calibrated across the range: when it says a team has a 70% chance to win, those teams win about 70% of the time.
- **Every morning the data goes through 12 automated checks before anything is rebuilt.** For example, the
  play-by-play must add up to every game's final score. Seven are hard checks: if one fails, the update stops
  rather than publishing bad numbers. The other five are warnings about known limits of the data, such as personnel
  not yet being published for 2026.

*As of week 13 of 2026, the Jaguars are the 3rd-hardest offense in the league to read, with one confirmed tell:
1st & 10 from shotgun with one back and no motion is 86% pass, where the league would expect 61%.*

## Decisions worth a look

The interesting parts are often what was left out, and why. Each of these is written up on the
[Method](https://jaguars-analytics.vercel.app/?view=method) page.

- **No answers leak in.** The play-call model sees only what a defense sees before the snap. Play-action, RPOs and
  blitzes happen at the snap and would give the answer away, so they're excluded. Personnel and formation are excluded
  too, because nflverse publishes them only after the season, and a model that needs them couldn't run in-season.
- **Past numbers don't drift.** The season in progress never trains the models for finished seasons, so a published
  2023 figure doesn't change because 2026's week 13 was played.
- **Small samples are pulled toward the league average**, so a spot seen 20 times can't claim 100%.
- **Two win-probability models, handed over by the clock.** Tree models gave jumpy answers between nearly identical game
  states. One valued going for two when up 6 in the first half at +4.8 points of win chance, where it should be about
  zero. A smooth spline model fixed that, but missed late-game clock-killing. So the spline model runs most of the game
  and hands over to a tree model in the last eight minutes.
- **Not graded: two-point tries and timeouts.** The model couldn't learn late-game key numbers reliably: given them
  directly, it ranked a 7-point lead below a 6-point one. Timeouts have no credible "what if". Leaving them ungraded is
  better than grading them badly.

## How it works

```mermaid
flowchart LR
  A[nflverse play-by-play<br/>+ FTN charting] --> B[(Postgres)]
  B --> C{12 data checks}
  C -- pass --> D[Play-call model<br/>LightGBM]
  C -- pass --> E[4th-down audit<br/>win probability]
  D --> F[Static JSON]
  E --> F
  F --> G[React site<br/>on Vercel]
  C -- fail --> H[Stop: live site<br/>left as it was]
```

- **Pipeline** (Python): `nflreadpy` → Postgres (SQLAlchemy and Alembic) → audit → models (LightGBM, scikit-learn)
  → JSON validated by Pydantic. The TypeScript types for the site are generated from the same Pydantic models.
- **Site** (TypeScript): React, Vite, Tailwind and Recharts, fully static. Every report also prints cleanly on US Letter.
- **Automation:** `jax nightly` runs every step in order and deploys only after the checks pass, on a 7:00 AM Windows
  scheduled task.
- **Tests:** 82 Python tests (including that no season can see its own answers) and 30 web tests, plus `ruff` and
  `mypy` type checks.

## Run it yourself

Needs Python 3.11, Node 24 and Docker.

```bash
git clone https://github.com/roshet/jaguars-analytics && cd jaguars-analytics
docker compose up -d                       # Postgres on port 5434
python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"   # .venv/bin on macOS/Linux
.venv/Scripts/jax db upgrade
.venv/Scripts/jax nightly                  # fetch, load, audit, both models, export (a few minutes)
cd web && npm install && npm run dev       # http://localhost:5174
```

`.venv/Scripts/jax --help` lists each step as its own command. `python -m pytest` and `cd web && npm test` run the tests.

## Limits

- FTN's charting is done by people, so motion, box and blitz calls carry some human error.
- Personnel, meaning how many backs and tight ends are on the field, is the biggest input missing during the season.
- A season is 17 games: most down-and-look spots never reach the 15 snaps a tell needs.
- Win probability doesn't know about injuries or weather, and field-goal odds are the league's by distance, not a given
  kicker's range.

## Data, credits and license

The code is [MIT licensed](LICENSE).

- Play-by-play and participation data: [nflverse](https://github.com/nflverse/nflverse-data), licensed
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Charting data: FTN Data via nflverse, licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- The statistics on the site are derived from these sources and shared under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

Independent student project, not affiliated with or endorsed by the Jacksonville Jaguars or the NFL. No team logos or
marks are used.
