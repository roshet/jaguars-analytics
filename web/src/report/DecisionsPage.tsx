import { Term } from "../glossary";
import { ordinal, pct, shortDate } from "../data";
import type { DecisionReport } from "../types/decisions";
import { Section, Stat, useHoverTip } from "./parts";

type Decision = DecisionReport["all"][number];
type Choice = Decision["choice"];

const NAME: Record<Choice, string> = { go: "go for it", fg: "kick a field goal", punt: "punt" };
const LABEL: Record<Choice, string> = { go: "Go for it", fg: "Field goal", punt: "Punt" };
const muted = { color: "var(--muted)" };

/** "Down 3", "Up 7", "Tied". */
export function score(margin: number): string {
  return margin === 0 ? "Tied" : margin > 0 ? `Up ${margin}` : `Down ${-margin}`;
}

/** Rank 1 gave up the least: (10, 32) -> "10th-fewest", (30, 32) -> "3rd-most". */
export function fewest(rank: number, teams: number): string {
  return rank <= teams / 2 ? `${ordinal(rank)}-fewest` : `${ordinal(teams - rank + 1)}-most`;
}

/**
 * The page's one unit: points of win chance (percentage points). 0.156 -> "15.6". A season total
 * reads better whole: 0.4307 -> "43". Every 100 points is about one game.
 */
export const pts = (x: number) => (x * 100).toFixed(1);
export const total = (x: number) => String(Math.round(x * 100));
/** 0.4307 -> "about 0.4 games". */
export const games = (x: number) => `about ${x.toFixed(1)} games`;

function options(d: Decision): [Choice, number][] {
  return (["go", "fg", "punt"] as Choice[])
    .map((c): [Choice, number | null] => [c, d[`wp_${c}`]])
    .filter((o): o is [Choice, number] => o[1] !== null);
}

/** Each option's win probability as a bar; the call made in teal, the model's pick labelled. */
function OptionBars({ d }: { d: Decision }) {
  return (
    <div className="mt-2 space-y-1">
      {options(d).map(([c, wp]) => {
        const chosen = c === d.choice;
        return (
          <div key={c} className="grid grid-cols-[88px_1fr_auto] items-center gap-2 text-xs">
            <span className={chosen ? "font-semibold" : ""}>{LABEL[c]}</span>
            <span className="h-3 rounded-sm" style={{ background: "var(--hairline)" }}>
              <span className="block h-3 rounded-sm"
                    style={{ width: `${wp * 100}%`, background: chosen ? "var(--chart-team)" : "var(--chart-league)" }} />
            </span>
            <span className="num w-28 text-right">
              {pts(wp)}%{c === d.best && <span className="ml-1 font-semibold">· best</span>}
              {chosen && <span className="ml-1" style={muted}>· chosen</span>}
            </span>
          </div>
        );
      })}
    </div>
  );
}

function Call({ d }: { d: Decision }) {
  const odds = d.choice === "go" || d.best === "go"
    ? `Conversion odds ${d.p_convert !== null ? pct(d.p_convert) : "—"}`
    : null;
  const kick = d.p_make !== null && (d.choice === "fg" || d.best === "fg") ? `kick odds ${pct(d.p_make)}` : null;
  return (
    <article className="keep rounded p-3" style={{ border: "1px solid var(--hairline)" }}>
      <div className="text-sm font-semibold">
        Week {d.week} vs {d.opponent} · Q{d.qtr} {d.clock} · {score(d.margin)} · 4th &amp; {d.ydstogo} at {d.field}
      </div>
      <p className="mt-1 text-sm">
        They chose to <strong>{NAME[d.choice]}</strong>; the model preferred to <strong>{NAME[d.best]}</strong>,
        costing <strong>{pts(d.cost)} points</strong> of win chance.
      </p>
      <OptionBars d={d} />
      <p className="mt-2 text-[11px]" style={muted}>
        {[odds, kick].filter(Boolean).join(", ")}{odds || kick ? ". " : ""}What happened: {d.description}
      </p>
    </article>
  );
}

/** Every team's season total as a dot on one scale; the Jaguars' dot in teal, the rest grey. */
function LeagueStrip({ report }: { report: DecisionReport }) {
  const { ref, show, hide, layer } = useHoverTip();
  const costs = report.league.map((t) => t.cost);
  // Fit the scale to the data (to the nearest 0.1 win) so the 32 dots spread across it.
  const lo = Math.floor(Math.min(...costs) * 10) / 10;
  const hi = Math.ceil(Math.max(...costs) * 10) / 10;
  const x = (v: number) => 8 + ((v - lo) / (hi - lo || 1)) * 384;
  // Sorted by cost, neighbours alternate above and below the line so close dots don't hide each other.
  const lane = new Map([...report.league].sort((a, b) => a.cost - b.cost).map((t, i) => [t.team, i % 2 ? 26 : 14]));
  return (
    <div ref={ref} className="relative">
      <svg viewBox="0 0 400 54" className="h-16 w-full" role="img"
           aria-label={`Points of win chance lost on 4th downs by each team; ${report.team} ${total(report.cost)}, ${ordinal(report.rank_cost)}-fewest`}>
        <line x1="8" x2="392" y1="20" y2="20" style={{ stroke: "var(--hairline)" }} />
        {report.league.map((t) => {
          const me = t.team === report.team;
          const tip = (
            <>
              <div className="font-semibold">{t.team}: {total(t.cost)} points of win chance lost</div>
              <div>{t.decisions} decisions · {ordinal(t.rank_cost)}-fewest</div>
              {t.go_rate_when_go !== null && <div>Went for it {pct(t.go_rate_when_go)} when the model said go</div>}
            </>
          );
          return (
            <circle key={t.team} cx={x(t.cost)} cy={me ? 20 : lane.get(t.team)} r={me ? 6 : 4} tabIndex={0}
                    style={me
                      ? { fill: "var(--chart-team)", stroke: "var(--surface)", strokeWidth: 2 }
                      : { fill: "var(--chart-league)", stroke: "var(--surface)", strokeWidth: 1, opacity: 0.8 }}
                    onPointerEnter={(e) => show(e, tip)} onPointerMove={(e) => show(e, tip)} onPointerLeave={hide}
                    onFocus={(e) => show(e, tip)} onBlur={hide} />
          );
        })}
        <text x={x(report.cost)} y="42" textAnchor="middle" fontSize="10" fill="var(--ink)" fontWeight={600}>{report.team}</text>
        <text x="8" y="52" fontSize="9" fill="var(--muted)">{total(lo)} points (fewest)</text>
        <text x="392" y="52" textAnchor="end" fontSize="9" fill="var(--muted)">{total(hi)} points</text>
      </svg>
      {layer}
    </div>
  );
}

/** How to read the page, worked through on this season's costliest call so the example is always real. */
export function Explainer({ report }: { report: DecisionReport }) {
  const d = report.biggest[0];
  const chosen = d ? d[`wp_${d.choice}`] : null;
  const best = d ? d[`wp_${d.best}`] : null;
  return (
    <aside className="keep mt-3 rounded px-3 py-2 text-xs" style={{ background: "var(--page)", color: "var(--ink-2)" }}>
      <strong style={{ color: "var(--ink)" }}>How to read the numbers.</strong> Before every 4th down, the model gives each
      option a <Term id="win-probability">chance to win the game</Term>.{" "}
      {d && chosen !== null && best !== null && (
        // One decimal on both chances so the reader's own subtraction gives the points shown.
        <>In Week {d.week} vs {d.opponent}, {LABEL[d.best].toLowerCase()} gave a {pts(best)}% chance and{" "}
          {LABEL[d.choice].toLowerCase()} {pts(chosen)}%: choosing to {NAME[d.choice]} lost {pts(best - chosen)}{" "}
          <Term id="points-of-win-chance"><em>points of win chance</em></Term>.{" "}</>
      )}
      Add those up over a season and every 100 points is about one game, so {total(report.cost)} points is{" "}
      {games(report.cost)} next to always making the model's best call.
    </aside>
  );
}

export function DecisionsPage({ report }: { report: DecisionReport }) {
  const n = report.teams_in_league;
  const costs = report.league.map((t) => t.cost).sort((a, b) => a - b);
  const median = costs[Math.floor(costs.length / 2)];
  const verdictStyle = (v: Decision["verdict"]) =>
    v === "disagree" ? { color: "var(--accent)", fontWeight: 600 } : v === "close" ? muted : undefined;

  return (
    <article className="sheet mx-auto max-w-[8.5in] px-4 py-5 sm:px-6" style={{ background: "var(--surface)" }}>
      <header className="-mx-4 -mt-5 mb-4 px-4 py-3 sm:-mx-6 sm:px-6" style={{ background: "var(--band)", color: "var(--band-ink)" }}>
        <div className="text-xs uppercase tracking-wide opacity-80">Game management · {report.season} season</div>
        <h1 className="text-xl font-bold leading-tight">Did the Jaguars make the right 4th-down calls?</h1>
        <div className="mt-0.5 text-xs opacity-80">
          {report.decisions} fourth downs · data through {shortDate(report.data_through)} · updated {shortDate(report.built_at)}
        </div>
      </header>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat value={total(report.cost)} label="points of win chance lost on 4th downs"
              sub={`${games(report.cost)} · ${fewest(report.rank_cost, n)} of ${n} · league ${total(median)}`} />
        <Stat value={String(report.against)} label={report.against === 1 ? "call against the model" : "calls against the model"}
              sub={`of ${report.decisions} · ${report.close} more were toss-ups`} />
        <Stat value={report.go_rate_when_go !== null ? pct(report.go_rate_when_go) : "—"}
              label="went for it when the model said go"
              sub={`league ${report.league_go_rate_when_go !== null ? pct(report.league_go_rate_when_go) : "—"}${report.rank_go_rate ? ` · ${ordinal(report.rank_go_rate)} of ${n}` : ""}`} />
        <Stat value={String(report.agree)} label="calls that matched the model" sub={`of ${report.decisions}`} />
      </div>

<Explainer report={report} />

      <Section title="The costliest calls"
               note={<>Each call is judged on what was known before the snap, not on how it turned out: a 60-yard kick that
                 goes in can still have been the wrong call. Gaps under {pts(report.close_call)} point are <Term id="toss-up">toss-ups</Term> and aren't counted.</>}>
        <div className="space-y-2">
          {report.biggest.slice(0, 5).map((d) => <Call key={`${d.week}-${d.qtr}-${d.clock}`} d={d} />)}
          {report.biggest.length === 0 && <p className="text-sm">Every call matched the model or was a toss-up.</p>}
        </div>
      </Section>

      <div className="grid grid-cols-1 gap-x-6 sm:grid-cols-2">
        <Section title="Game by game">
          <table className="data">
            <thead><tr><th scope="col">Week</th><th scope="col">Opponent</th><th scope="col" className="r">4th downs</th>
              <th scope="col" className="r">Against</th><th scope="col" className="r">Win chance lost</th></tr></thead>
            <tbody>
              {report.by_game.map((g) => (
                <tr key={g.week}>
                  <td>{g.week}</td><td>{g.opponent}</td><td className="r">{g.decisions}</td>
                  <td className="r">{g.against}</td><td className="r">{pts(g.cost)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
        <Section title="Against the league"
                 note="Points of win chance each team has lost on 4th downs this season. Fewer is better.">
          <LeagueStrip report={report} />
        </Section>
      </div>

      {/* Screen only: the full log is a collapsed list, so printed it would be a heading with nothing under it. */}
      <div className="no-print">
      <Section title="Every 4th down">
        <details>
          <summary className="no-print cursor-pointer text-sm">Show all {report.decisions}</summary>
          <div className="mt-2 overflow-x-auto">
            <table className="data min-w-[640px]">
              <thead>
                <tr><th scope="col">Wk</th><th scope="col">Opp</th><th scope="col">Clock</th><th scope="col">Score</th>
                  <th scope="col">Situation</th><th scope="col">Call</th><th scope="col">Model</th>
                  <th scope="col" className="r">Win chance: go / FG / punt</th><th scope="col" className="r">Points lost</th></tr>
              </thead>
              <tbody>
                {report.all.map((d) => (
                  <tr key={`${d.week}-${d.qtr}-${d.clock}`}>
                    <td>{d.week}</td><td>{d.opponent}</td><td className="num">Q{d.qtr} {d.clock}</td><td>{score(d.margin)}</td>
                    <td>4th &amp; {d.ydstogo}, {d.field}</td><td>{LABEL[d.choice]}</td>
                    <td style={verdictStyle(d.verdict)}>{d.verdict === "agree" ? "agrees" : d.verdict === "close" ? "toss-up" : LABEL[d.best]}</td>
                    <td className="r">{[d.wp_go, d.wp_fg, d.wp_punt].map((v) => (v === null ? "—" : pct(v))).join(" / ")}</td>
                    <td className="r">{d.cost > 0 ? pts(d.cost) : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </Section>
      </div>

      <Section title="How this works">
        <ul className="list-disc space-y-1 pl-5 text-xs" style={{ color: "var(--ink-2)" }}>
          <li>Each option's chance to win combines a win-probability model with the odds of converting, of making the kick,
            and where a punt usually lands. All four are trained only on seasons other than the one they judge.</li>
          <li>The win-probability model is smooth for most of the game and hands over to a clock-aware model in the last
            eight minutes, where who has the ball matters most.</li>
          <li>Not graded: two-point tries, which turn on late-game key numbers this model can't learn reliably, and timeouts,
            which have no credible what-if. Penalties and fake punts count as what was run.</li>
        </ul>
      </Section>

      <footer className="mt-6 border-t pt-2 text-[10px]" style={{ borderColor: "var(--hairline)", color: "var(--muted)" }}>
        Independent student project, not affiliated with or endorsed by the Jacksonville Jaguars or the NFL.
        Data: nflverse (CC-BY 4.0) and FTN Data.
      </footer>
    </article>
  );
}
