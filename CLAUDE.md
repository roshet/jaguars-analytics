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
- No NFL or Jaguars logos or wordmarks anywhere. Every page ends with `<Credit>` (`web/src/report/parts.tsx`), worded
  to the licenses (checked 2026-12-12): nflverse pbp/participation **CC BY 4.0**; FTN charting **CC BY-SA 4.0**, credited
  as "FTN Data via nflverse". Share-alike: the site's derived statistics are stated as CC BY-SA 4.0.

## Model (M3, `src/jax/analytics/`)
- Label: `qb_dropback` (called pass) on REG pass/run snaps, no 2-pt. Features: situation + look only (pre-snap).
  Never add play-action/RPO/screen/blitz (post-snap leak) or personnel/formation (missing in-season).
- League model: LightGBM, leave-one-season-out, so every prediction is out-of-sample. The season in progress is
  left out of finished seasons' training (`fit_loso(in_progress=...)`), so published past-season numbers never drift.
- Team layer: logit offset from the same team's *earlier* games that season per (down group, look) bucket, with
  k in p(1-p) units (k=5 is about 21 snaps), tuned on finished seasons. Tests guard both no-leakage properties.
- Tells: neutral snaps (wp 5-95%, not the last 2 min of a half), Beta posterior centred on the league expectation,
  ranked by departure from league, not raw certainty. Each bucket gets an exact Poisson-binomial chance test
  (two-sided) and Holm correction across all buckets tested: **tell** = adjusted p < 0.05; **watch** = only the
  80% interval excludes the league. Without the correction, ~48% of no-habit seasons showed a false "tell".
- 2026 result: league model 76.5% accuracy vs 71.0% for nflverse xpass. JAX 2026 is 28th of 32 in readability by
  league habits. Tell: 1st & 10 shotgun, 1 back, no motion is 88% pass (league 60%; adjusted p 0.03). Watch: under center + motion
  is 31% (league 45%; adjusted p 0.59).

## Site (M4)
- Chart colours were validated with the dataviz validator: team `#006a7e` / dark `#2aa3b3`; the league grey is a
  reference, always dashed and direct-labelled. Heatmap tints by the *shrunk* estimate (same `shrunk_rate` as tells).
- Generated: `web/src/types/*.ts` from Pydantic (commit them). `web/public/data` is generated (ignored).
- Write generated text files as UTF-8 explicitly: Python stdout here is cp1252 (it once corrupted index.css).

## Opponent report (M5, `analytics/defense.py`, `reports/opponent.py`)
- Blitz = 5+ pass rushers (FTN `n_blitzers` is exactly that). Light box <= 6, heavy >= 8. EPA allowed: higher is worse.
- Coverage comes from the last *published* season, with both seasons' head coaches; `coach_changed` prints a warning.
- One page per opponent (31); `index.json` carries `next_opponent` from the first unplayed JAX game.
- Print check: `chrome --headless=new --print-to-pdf=out.pdf "http://localhost:5174/?view=opponent"`; both
  reports must stay at two pages.

## Decision audit (M6, `analytics/decisions.py`, `reports/decisions.py`)
- `jax decisions build` (~1 min) fits WP + conversion/FG/punt models leave-one-season-out, grades every REG 4th
  down, saves `data/models/decisions.parquet` and `decisions_validation.json`; `jax export static` reads them.
- WP model = spline logistic (Platt-calibrated across seasons) for most of the game, blended to a monotone
  LightGBM over the last 8:00 to 2:00 of the game (`handover`). Why: trees are bumpy between nearby states (they
  valued 2-pt up 6 early at +4.8 WP pts); the spline model can't learn late clock-killing (it valued a punt down 3
  at 2:00 as best). Validation: log-loss 0.475 vs nflverse wp 0.502, calibrated across the range.
- Late-game margin buckets stay coarse: one-bucket-per-key-number made the model non-monotone (up 7 < up 6).
- NOT graded: two-point tries (key-number effects the model can't learn) and timeouts (no counterfactual).
- Verdicts: agree / close (< 1 WP pt, `CLOSE_CALL`) / disagree. Judge the decision, never the outcome.
- nflverse posteam: the *kicking* team on punts, the *receiving* team on kickoffs.

## Methodology page (M7, `reports/method.py`)
- Assembled only from saved outputs: `season_counts`, `data/audit/latest.json`, `data/models/validation.json`,
  `decisions_validation.json`. Every number on it is reproduced by a pipeline rerun; nothing is computed for the page.
- `jax model build` also runs `false_tell_rate` (200 no-habit replays): without the chance test ~54% of seasons show a
  false tell, with it ~4%. Keep it in the build so the page's claim stays current.
- Narrative text that cites development findings (trees +4.8 pts on 2-pt, spline punting at 2:00, non-monotone key-number
  buckets) describes history, not current data: update it if those models change.
- Long reading sections pass `split` to `Section` so print can flow; the two-page reports must not.
- **Every technical term is explained**, never hidden: `web/src/glossary.tsx` holds each term (what it is, a worked
  example, why it's used), rendered as "Key terms, explained" on the Method page. Link mentions on any page with
  `<Term id="…">` (`?view=method#term-…`). The user's rule: the readers are analysts, but nobody should have to already
  know a term to follow the site. New terms get a glossary entry and a link. Examples are illustrative arithmetic or
  verified against the data (EPA values, the up-7 win rate) before use.

## Nightly + deploy (M8, `src/jax/nightly.py`, `src/jax/pipeline.py`)
- `jax nightly [--deploy]`: preflight (starts Docker Postgres) → fetch → load → audit → model → decisions → export →
  deploy. A failed audit blocks the rebuild (exit 3); a failing step exits 1. Runs are rows in `pipeline_runs`; logs in
  `data/logs/nightly-YYYY-MM-DD.log`. Deploy is refused off `master` or with uncommitted `web/` changes.
- Windows task **"Jaguars Analytics nightly"** runs `scripts/nightly.ps1 -Deploy` daily at 7:00 AM (rebuilds and
  redeploys production; the user approved going public on 2026-12-12). Hockey's task runs at 6:00.
- Vercel project `roshets-projects/jaguars-analytics` (Node pinned to 24.x in `web/package.json`; the project default
  of 26.x breaks `vercel build`).
- **Vercel gotchas (2026-12-12):** the first deploy of a new project goes to *production* even without `--prod`, and
  gets the public `jaguars-analytics.vercel.app` alias. On this plan, login protection doesn't cover the production
  domains. Any `--prod` deploy re-attaches them, so a deploy *is* going public.
- Manual deploy: `.venv/Scripts/python -c "from jax import nightly; print(nightly.vercel_deploy())"` (same checks as the
  nightly run). The Vercel CLI prints the deployment URL to **stderr** and uses symbols cp1252 can't decode: every
  subprocess in `nightly.py` reads UTF-8.

## Portfolio pieces (M9)
- `README.md` is written for recruiters; its numbers come from `data/models/*.json`, and weekly figures are dated. Update
  them when the models change.
- Public repo **roshet/jaguars-analytics** (MIT; commits authored as RohanShety1). History was scanned for secrets before
  the first push. Push only what's committed on `master`.
- `docs/sample-report.pdf` is the hidden `?view=one-pager` page printed with headless Chrome. It must stay **one** page:
  `chrome --headless=new --print-to-pdf=docs/sample-report.pdf "http://localhost:5174/?view=one-pager"`. Regenerate
  it before sending applications, so it carries current numbers.

## Commands
- `docker compose up -d`: Postgres on **5434** (hockey uses 5433).
- `.venv/Scripts/jax db upgrade`, `.venv/Scripts/jax info`
- `.venv/Scripts/jax ingest fetch [--seasons 2022-2026] [--refresh]` then `.venv/Scripts/jax ingest load`
  (finished seasons are cached in `data/cache/<dataset>/<season>.parquet`; the current season always refetches)
- `.venv/Scripts/jax audit`: 12 checks; exits 1 on an error-level failure, writes `data/audit/latest.json`
- `.venv/Scripts/jax model build`: league model + team layer, saves `play_predictions`, writes
  `data/models/validation.json` and `team_predictability.json`, prints JAX tells (~1 min)
- `.venv/Scripts/python -m pytest`, `.venv/Scripts/ruff check .`, `.venv/Scripts/mypy`
- `.venv/Scripts/jax decisions build` (M6 audit, ~1 min), then `.venv/Scripts/jax export static` (from the saved model run, no refit) and `jax export schema` → `cd web && npm run gen:types`
- `cd web && npm test && npm run build && npm run dev` (dev server on 5174)

## Milestones
- [x] M0 scaffold
- [x] M1 ingest (pbp, participation, FTN, schedules) + DB
- [x] M2 audit
- [x] M3 predictability model + validation
- [x] M4 self-scout view
- [x] M5 opponent tendencies + weekly report
- [x] M6 game-management audit (4th downs only)
- [x] M7 methodology page
- [x] M8 nightly + Vercel deploy: **public at https://jaguars-analytics.vercel.app** since 2026-12-12
- [x] M9 README for recruiters, public GitHub (https://github.com/roshet/jaguars-analytics, MIT), 1-page PDF sample report
