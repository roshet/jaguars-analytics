# Jaguars Analytics

Public portfolio project: pre-snap predictability ("self-scout") and opponent tendency reports for the
Jacksonville Jaguars, built from nflverse data. Same architecture as the Bearcats hockey project
(`../BearcatHockeyAnalytics`): Python pipeline → Postgres → static JSON → React/Vite/Recharts on Vercel.

## Key facts
- Team `JAX` (nflverse abbreviation). Current season 2026.
- Data: `nflreadpy` (pbp, schedules, FTN charting, participation). Use Python for HTTP; `curl` has no network in this shell.
- **2026 participation (personnel, formation, man/zone, coverage) is not published.** In-season models use pbp + FTN
  features only (shotgun, no_huddle, qb_location, n_offense_backfield, is_motion, n_defense_box, n_blitzers).
  Personnel and coverage are history-only (2022–2025). Re-check each week; nflverse may publish it.
- FTN charting starts in 2022 (`FIRST_CHARTED_SEASON`). 2022 FTN skips kickoffs and extra points but covers 99.7%
  of scrimmage snaps, so it is fine for the model.
- 2022 participation is from a different source: formation agrees with FTN only 90% (100% from 2023) and coverage
  is charted on 84% of passes. **Do not use 2022 `offense_formation` as a feature**; show 2022 coverage with its n.
- `plays.ftn_charted` / `plays.has_participation` mark which enrichments exist: never read a null as "no".
- No NFL or Jaguars logos or wordmarks anywhere. Credit nflverse (CC-BY 4.0) and FTN on every page.

## Commands
- `docker compose up -d`: Postgres on **5434** (hockey uses 5433).
- `.venv/Scripts/jax db upgrade`, `.venv/Scripts/jax info`
- `.venv/Scripts/jax ingest fetch [--seasons 2022-2026] [--refresh]` then `.venv/Scripts/jax ingest load`
  (finished seasons are cached in `data/cache/<dataset>/<season>.parquet`; the current season always refetches)
- `.venv/Scripts/jax audit`: 12 checks; exits 1 on an error-level failure, writes `data/audit/latest.json`
- `.venv/Scripts/python -m pytest`, `.venv/Scripts/ruff check .`, `.venv/Scripts/mypy`
- `cd web && npm test && npm run build && npm run dev` (dev server on 5174)

## Milestones
- [x] M0 scaffold
- [x] M1 ingest (pbp, participation, FTN, schedules) + DB
- [x] M2 audit
- [ ] M3 predictability model + validation
- [ ] M4 self-scout view
- [ ] M5 opponent tendencies + weekly report
- [ ] M6 game-management audit
- [ ] M7 methodology page
- [ ] M8 nightly + Vercel deploy
- [ ] M9 README for recruiters, public GitHub, 1-page PDF sample report
