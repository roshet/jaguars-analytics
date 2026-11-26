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

## Model (M3, `src/jax/analytics/`)
- Label: `qb_dropback` (called pass) on REG pass/run snaps, no 2-pt. Features: situation + look only (pre-snap).
  Never add play-action/RPO/screen/blitz (post-snap leak) or personnel/formation (missing in-season).
- League model: LightGBM, leave-one-season-out, so every prediction is out-of-sample.
- Team layer: logit offset from the same team's *earlier* games that season per (down group, look) bucket, with
  k in p(1-p) units (k=5 is about 21 snaps), tuned on finished seasons. Tests guard both no-leakage properties.
- Tells: neutral snaps (wp 5-95%, not the last 2 min of a half), Beta posterior centred on the league expectation,
  ranked by departure from league, not raw certainty.
- 2026 result: league model 76.5% accuracy vs 71.0% for nflverse xpass. JAX 2026 is 28th of 32 in readability by
  league habits. Top tells: 1st & 10 shotgun, 1 back, no motion is 88% pass (league 60%); under center + motion is 31%.

## Commands
- `docker compose up -d`: Postgres on **5434** (hockey uses 5433).
- `.venv/Scripts/jax db upgrade`, `.venv/Scripts/jax info`
- `.venv/Scripts/jax ingest fetch [--seasons 2022-2026] [--refresh]` then `.venv/Scripts/jax ingest load`
  (finished seasons are cached in `data/cache/<dataset>/<season>.parquet`; the current season always refetches)
- `.venv/Scripts/jax audit`: 12 checks; exits 1 on an error-level failure, writes `data/audit/latest.json`
- `.venv/Scripts/jax model build`: league model + team layer, saves `play_predictions`, writes
  `data/models/validation.json` and `team_predictability.json`, prints JAX tells (~1 min)
- `.venv/Scripts/python -m pytest`, `.venv/Scripts/ruff check .`, `.venv/Scripts/mypy`
- `cd web && npm test && npm run build && npm run dev` (dev server on 5174)

## Milestones
- [x] M0 scaffold
- [x] M1 ingest (pbp, participation, FTN, schedules) + DB
- [x] M2 audit
- [x] M3 predictability model + validation
- [ ] M4 self-scout view
- [ ] M5 opponent tendencies + weekly report
- [ ] M6 game-management audit
- [ ] M7 methodology page
- [ ] M8 nightly + Vercel deploy
- [ ] M9 README for recruiters, public GitHub, 1-page PDF sample report
