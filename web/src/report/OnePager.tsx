import { pct, readability, shortDate } from "../data";
import type { MethodReport } from "../types/method";
import type { SelfScoutReport } from "../types/self-scout";
import { GameChart, LegendTells, ReadabilityChart, TellRows } from "./charts";
import { Credit, REPO, Stat } from "./parts";

const SITE = "https://jaguars-analytics.vercel.app";
/** How many tells fit on the page next to everything else. */
const TELLS_SHOWN = 6;

/**
 * The sample report: one US Letter page to attach to an application. The self-scout's headline,
 * its strongest tendencies and both charts, then three lines on why the numbers hold up and where
 * the rest lives. Built only from data the site already exports, so it updates with it.
 */
export function OnePager({ report, method }: { report: SelfScoutReport; method: MethodReport }) {
  const n = report.teams_in_league;
  const now = report.readability.find((r) => r.season === report.season);
  const before = report.readability.filter((r) => r.season < report.season);
  const easiest = before.length ? before.reduce((a, b) => (b.rank_league < a.rank_league ? b : a)) : null;
  const tells = report.tells.filter((t) => t.status === "tell");
  const watch = report.tells.filter((t) => t.status === "watch");
  const p = method.predictability;
  const byName = Object.fromEntries(p.models.map((m) => [m.name, m]));
  const ours = byName["Situation + look (league model)"];
  const xpass = byName["nflverse xpass"];
  const ink2 = { color: "var(--ink-2)" };

  return (
    <article className="sheet one-pager mx-auto max-w-[8.5in] px-4 py-4 sm:px-6" style={{ background: "var(--surface)" }}>
      <header className="-mx-4 -mt-4 mb-3 px-4 py-2.5 sm:-mx-6 sm:px-6" style={{ background: "var(--band)", color: "var(--band-ink)" }}>
        <div className="text-[11px] uppercase tracking-wide opacity-80">Self-scout · Jacksonville Jaguars · {report.season} season</div>
        <h1 className="text-lg font-bold leading-tight">Where are the Jaguars tipping their hand before the snap?</h1>
        <div className="mt-0.5 text-[11px] opacity-80">
          {report.games} games through {shortDate(report.data_through)} · {report.snaps.toLocaleString()} snaps · live, updated
          daily: {SITE.replace("https://", "")}
        </div>
      </header>

      <div className="grid grid-cols-4 gap-2">
        {now && <Stat value={readability(now.rank_league, n)} label={`offense to read, of ${n}`}
                      sub={easiest ? `was ${readability(easiest.rank_league, n)} in ${easiest.season}` : undefined} />}
        {now && <Stat value={pct(now.accuracy_league)} label="calls predicted pre-snap"
                      sub={`league average ${pct(report.league_median_accuracy)}`} />}
        <Stat value={String(tells.length)} label={tells.length === 1 ? "confirmed tell" : "confirmed tells"}
              sub={watch.length ? `+ ${watch.length} to watch · tested against luck` : "tested against luck"} />
        <Stat value={report.neutral_snaps.toLocaleString()} label="neutral snaps read" sub="not 2-minute, not garbage time" />
      </div>

      <section className="mt-3">
        <h2 className="text-sm font-bold">The strongest tendencies</h2>
        <p className="text-[11px]" style={ink2}>
          Pass rate by down and pre-snap look, against what the league would expect on the same snaps. <strong>Tell</strong>:
          beyond what luck explains. <strong>Watch</strong>: unusual, but could still be luck.
        </p>
        <div className="mt-1"><LegendTells /></div>
        <TellRows tells={report.tells.slice(0, TELLS_SHOWN)} tested={report.buckets_tested} />
      </section>

      <div className="mt-2 grid grid-cols-2 gap-x-6">
        <section>
          <h2 className="text-sm font-bold">Readability by season</h2>
          <p className="text-[11px]" style={ink2}>Rank of {n}; higher = easier for a defense to read.</p>
          <ReadabilityChart rows={report.readability} teams={n} />
        </section>
        <section>
          <h2 className="text-sm font-bold">Game by game</h2>
          <p className="text-[11px]" style={ink2}>Neutral-snap pass rate against the league's expectation.</p>
          <GameChart games={report.by_game} />
        </section>
      </div>

      <section className="mt-2 rounded px-3 py-2 text-[11px]" style={{ background: "var(--page)", ...ink2 }}>
        <p className="font-semibold" style={{ color: "var(--ink)" }}>Why the numbers hold up</p>
        <ul className="mt-0.5 list-disc space-y-0.5 pl-4">
          {ours && xpass && (
            <li>The model calls pass or run correctly <strong>{pct(ours.accuracy)}</strong> of the time before the snap, against{" "}
              {pct(xpass.accuracy)} for nflverse's public model, on {p.snaps.toLocaleString()} snaps, each predicted by a model
              that never saw that season.</li>
          )}
          {p.false_tells && (
            <li>Every tell is tested against luck: on a simulated offense with no habits, false tells drop from{" "}
              {pct(p.false_tells.uncorrected)} of seasons to {pct(p.false_tells.corrected)}.</li>
          )}
          <li>The data passes {method.audit.filter((c) => c.severity === "error").length} hard checks every morning before
            anything is rebuilt. Also on the site: a weekly opponent report, a 4th-down decision audit and the full method.
            Code: {REPO.replace("https://", "")}.</li>
        </ul>
      </section>

      <Credit />
    </article>
  );
}
