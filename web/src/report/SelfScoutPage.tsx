import { Term } from "../glossary";
import { pct, readability, shortDate } from "../data";
import type { SelfScoutReport } from "../types/self-scout";
import { GameChart, Heatmap, LegendTells, ReadabilityChart, TellRows } from "./charts";
import { Section, Stat } from "./parts";

export function SelfScoutPage({ report, freshness }: { report: SelfScoutReport; freshness?: string }) {
  const now = report.readability.find((r) => r.season === report.season);
  const before = report.readability.filter((r) => r.season < report.season);
  // The season the offense was easiest to read: the contrast the headline needs.
  const easiest = before.length ? before.reduce((a, b) => (b.rank_league < a.rank_league ? b : a)) : null;
  const tells = report.tells.filter((t) => t.status === "tell");
  const watch = report.tells.filter((t) => t.status === "watch");
  const n = report.teams_in_league;

  return (
    <article className="sheet mx-auto max-w-[8.5in] px-4 py-5 sm:px-6" style={{ background: "var(--surface)" }}>
      <header className="-mx-4 -mt-5 mb-4 px-4 py-3 sm:-mx-6 sm:px-6" style={{ background: "var(--band)", color: "var(--band-ink)" }}>
        <div className="text-xs uppercase tracking-wide opacity-80">Self-scout · {report.season} season</div>
        <h1 className="text-xl font-bold leading-tight">Where are the Jaguars tipping their hand?</h1>
        <div className="mt-0.5 text-xs opacity-80">
          {report.games} games · {report.snaps.toLocaleString()} snaps · {freshness ?? `Data through ${shortDate(report.data_through)}`}
        </div>
      </header>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {now && <Stat value={readability(now.rank_league, n)} label={`offense to read, of ${n}`}
                      title="Ranked by how costly the misses are: being wrong when the model is sure counts most (log-loss)"
                      sub={easiest ? `was ${readability(easiest.rank_league, n)} in ${easiest.season}` : undefined} />}
        {now && <Stat value={pct(now.accuracy_league)} label="calls predicted pre-snap"
                      sub={`league average ${pct(report.league_median_accuracy)}`} />}
        <Stat value={String(tells.length)} label={tells.length === 1 ? "clear tell" : "clear tells"}
              sub={watch.length ? `+ ${watch.length} to watch · checked against chance` : "checked against chance"} />
        <Stat value={report.neutral_snaps.toLocaleString()} label="neutral snaps read"
              sub="not 2-minute, not garbage time" />
      </div>

      <Section title="The tells"
               note={<>Pass rate by down and pre-snap <Term id="look">look</Term> on <Term id="neutral">neutral snaps</Term>,{" "}
                 <Term id="shrinkage">pulled toward</Term> what the <Term id="league-expects">league expects</Term> so a small
                 sample can't claim 100%. <Term id="tell-watch"><strong>Tell</strong></Term>: the Jaguars depart from
                 the league's odds by more than chance explains, even after testing all {report.buckets_tested} spots
                 with enough snaps. <strong>Watch</strong>: the league's odds fall outside the 80% range, but with
                 that many spots tested it could still be luck.</>}>
        <LegendTells />
        <TellRows tells={report.tells} tested={report.buckets_tested} />
      </Section>

      <Section title="How to read this">
        <ul className="list-disc space-y-1 pl-5 text-xs" style={{ color: "var(--ink-2)" }}>
          <li>Each snap's league expectation comes from a model trained only on <Term id="out-of-sample"><em>other</em> seasons</Term>, using what a defense
            sees before the snap: down, distance, field position, score, clock, timeouts, QB alignment, backs, motion,
            tempo and box count.</li>
          <li>Play-action, RPOs, screens and blitzes are left out: they happen at the snap and would give the answer away.
            Personnel and formation are left out because they are not published during the season.</li>
          <li>Test enough spots and one will look unusual by luck (<Term id="luck-test">the luck test</Term>). Each spot's chance of straying this far at the
            league's odds is computed exactly, then corrected for the number of spots tested (Holm–Bonferroni); a Tell
            must clear 5% after that correction.</li>
          <li><Term id="neutral">Neutral snaps</Term> exclude the last two minutes of each half and win probability outside 5–95%, where the call
            is forced rather than chosen.</li>
        </ul>
      </Section>

      <Section title="Pass rate by down and look"
               note={`The Jaguars' ${report.looks.length} most-used looks. Tint shows how far the Jaguars depart from what the league model expected for the same snaps.`}>
        <Heatmap report={report} />
      </Section>

      {/* No forced break: the heatmap moves to page 2 on its own (sections never split), and the charts
          follow it there. A forced break here left page 1 half empty and spilled onto a third page. */}
      <div className="grid grid-cols-1 gap-x-6 sm:grid-cols-2">
        <Section title="Readability by season"
                 note={<><Term id="readability">Rank of {n}</Term> by how costly the model's misses are (<Term id="log-loss">log-loss</Term>):
                   a miss when the model was sure counts far more than a coin flip. Higher on the chart = easier for a defense to read.</>}>
          <ReadabilityChart rows={report.readability} teams={n} />
        </Section>
        <Section title="Game by game"
                 note="Neutral-snap pass rate against what the league would call in the same spots.">
          <GameChart games={report.by_game} />
        </Section>
      </div>


      <footer className="mt-6 border-t pt-2 text-[10px]" style={{ borderColor: "var(--hairline)", color: "var(--muted)" }}>
        Independent student project, not affiliated with or endorsed by the Jacksonville Jaguars or the NFL.
        Data: nflverse (CC-BY 4.0) and FTN Data.
      </footer>
    </article>
  );
}
