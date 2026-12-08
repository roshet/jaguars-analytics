import { CartesianGrid, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import { pct, shortDate } from "../data";
import type { MethodReport } from "../types/method";
import { Section, Stat } from "./parts";

type Bin = MethodReport["predictability"]["calibration"][number];
type Check = MethodReport["audit"][number];

const muted = { color: "var(--muted)" };
const AXIS = { stroke: "var(--axis)", tick: { fill: "var(--ink-2)", fontSize: 11 } };

/** Predicted against observed, one dot per tenth of the range; on the dashed line is perfect. */
export function CalibrationChart({ bins, what }: { bins: Bin[]; what: string }) {
  const data = bins.map((b) => ({ x: b.predicted, y: b.observed, n: b.n }));
  return (
    <div className="keep">
      <div className="mb-1 flex flex-wrap gap-4 text-xs" style={{ color: "var(--ink-2)" }}>
        <span className="flex items-center gap-1.5">
          <svg width="10" height="10" aria-hidden><circle cx="5" cy="5" r="4" style={{ fill: "var(--chart-team)" }} /></svg>
          {what}, grouped by predicted chance
        </span>
        <span className="flex items-center gap-1.5">
          <svg width="20" height="8" aria-hidden><line x1="0" y1="4" x2="20" y2="4" strokeDasharray="4 3" style={{ stroke: "var(--chart-league)", strokeWidth: 2 }} /></svg>
          Perfect calibration
        </span>
      </div>
      <div className="h-56 w-full">
        <ResponsiveContainer>
          <ScatterChart margin={{ top: 8, right: 12, bottom: 18, left: 4 }}>
            <CartesianGrid stroke="var(--hairline)" />
            <XAxis type="number" dataKey="x" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={pct} {...AXIS}
                   label={{ value: "predicted", position: "insideBottom", offset: -10, fill: "var(--muted)", fontSize: 10 }} />
            <YAxis type="number" dataKey="y" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={pct} width={40} {...AXIS} />
            <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} strokeDasharray="4 3" stroke="var(--chart-league)" strokeWidth={2} />
            <Tooltip cursor={false}
                     contentStyle={{ background: "var(--surface)", border: "1px solid var(--axis)", fontSize: 12, color: "var(--ink)" }}
                     formatter={(v: number, name: string) => [pct(v), name === "x" ? "Predicted" : "Happened"]}
                     labelFormatter={() => ""} />
            <Scatter data={data} isAnimationActive={false}
                     shape={(p: { cx?: number; cy?: number }) => (
                       <circle cx={p.cx} cy={p.cy} r={5} style={{ fill: "var(--chart-team)", stroke: "var(--surface)", strokeWidth: 2 }} />
                     )} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <table className="data mt-1">
        <thead><tr><th scope="col">Predicted</th>{bins.map((b) => <td key={b.predicted} className="r">{pct(b.predicted)}</td>)}</tr></thead>
        <tbody>
          <tr><th scope="row">Happened</th>{bins.map((b) => <td key={b.predicted} className="r">{pct(b.observed)}</td>)}</tr>
          <tr><th scope="row" style={muted}>Plays</th>{bins.map((b) => <td key={b.predicted} className="r" style={muted}>{(b.n / 1000).toFixed(0)}k</td>)}</tr>
        </tbody>
      </table>
    </div>
  );
}

/** Status in words and a symbol, never colour alone. */
function CheckStatus({ c }: { c: Check }) {
  const [mark, word, style] =
    c.status === "ok" ? ["✓", "Pass", { color: "var(--ink)" }]
      : c.status === "warn" ? ["!", "Known limit", { color: "var(--notice-ink)", background: "var(--notice)" }]
        : ["✗", "Fail", { color: "#fff", background: "var(--accent)" }];
  return <span className="whitespace-nowrap rounded px-1.5 text-xs font-semibold" style={style}>{mark} {word}</span>;
}

export function MethodPage({ report }: { report: MethodReport }) {
  const p = report.predictability;
  const byName = Object.fromEntries(p.models.map((m) => [m.name, m]));
  const league = byName["Situation + look (league model)"];
  const xpass = byName["nflverse xpass"];
  const plays = report.coverage.reduce((a, s) => a + s.plays, 0);
  const passed = report.audit.filter((c) => c.status === "ok").length;
  const d = report.decisions;
  const seasons = `${p.seasons[0]}–${p.seasons[p.seasons.length - 1]}`;

  return (
    <article className="sheet mx-auto max-w-[8.5in] px-4 py-5 sm:px-6" style={{ background: "var(--surface)" }}>
      <header className="-mx-4 -mt-5 mb-4 px-4 py-3 sm:-mx-6 sm:px-6" style={{ background: "var(--band)", color: "var(--band-ink)" }}>
        <div className="text-xs uppercase tracking-wide opacity-80">Method</div>
        <h1 className="text-xl font-bold leading-tight">How the numbers on this site are made, and how far to trust them</h1>
        <div className="mt-0.5 text-xs opacity-80">Rebuilt with the data · updated {shortDate(report.built_at)}</div>
      </header>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {league && <Stat value={pct(league.accuracy)} label="of play calls predicted before the snap"
                         sub={xpass ? `nflverse's expected-pass model: ${pct(xpass.accuracy)}` : undefined} />}
        <Stat value={`${Math.round(p.snaps / 1000)}k`} label="snaps, every one predicted out of sample" sub={`${seasons} regular seasons`} />
        <Stat value={`${passed} of ${report.audit.length}`} label="data checks passed" sub="the rest are known limits, stated below" />
        {d && <Stat value={`${(d.decisions / 1000).toFixed(1)}k`} label="4th downs graded" sub="league-wide, to rank every team" />}
      </div>

      <Section split title="The data" note={`${plays.toLocaleString()} plays from nflverse play-by-play, joined to FTN's charting of every snap and nflverse participation data.`}>
        <div className="overflow-x-auto">
          <table className="data">
            <thead><tr><th scope="col">Season</th><th scope="col" className="r">Games</th><th scope="col" className="r">Plays</th>
              <th scope="col" className="r">FTN charted</th><th scope="col" className="r">Personnel & coverage</th></tr></thead>
            <tbody>
              {report.coverage.map((s) => (
                <tr key={s.season}>
                  <td>{s.season}</td><td className="r">{s.games}</td><td className="r">{s.plays.toLocaleString()}</td>
                  <td className="r">{s.ftn_charted.toLocaleString()}</td>
                  <td className="r">{s.participation ? s.participation.toLocaleString() : <span style={muted}>not published yet</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs" style={{ color: "var(--ink-2)" }}>
          <li><strong>FTN charting</strong> (from 2022) says what each snap looked like before it happened: QB alignment, backs,
            motion, box count, and at the snap play-action and blitzers.</li>
          <li><strong>Personnel and coverage</strong> come from nflverse participation, which is published after the season. So
            the current season's models use only what is available during it, and coverage on the opponent report is from the
            last published season, with a warning when that team's head coach has changed since.</li>
        </ul>
      </Section>

      <Section split title="Checks the data must pass" note="Run before any model sees the data. A failed check stops the nightly update; a known limit is reported here and designed around.">
        <div className="overflow-x-auto">
          <table className="data">
            <thead><tr><th scope="col">Check</th><th scope="col">Result</th><th scope="col">Finding</th></tr></thead>
            <tbody>
              {report.audit.map((c) => (
                <tr key={c.name} title={c.why}>
                  <td><div className="font-semibold">{c.title}</div><div className="text-[11px]" style={muted}>{c.why}</div></td>
                  <td><CheckStatus c={c} /></td>
                  <td className="text-xs">{c.summary}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section split title="Predicting the call"
               note={`A gradient-boosted model of P(dropback) on ${p.snaps.toLocaleString()} snaps. Each season is predicted by a model trained only on the other seasons, and the season in progress never trains a finished one, so published past numbers don't move.`}>
        <div className="grid grid-cols-1 gap-x-6 sm:grid-cols-2">
          <div className="text-xs" style={{ color: "var(--ink-2)" }}>
            <p className="font-semibold" style={{ color: "var(--ink)" }}>What the model may use</p>
            <p>What a defense sees before the snap: down, distance, field position, score, clock, timeouts, win probability, QB
              alignment, number of backs, motion, tempo, box count.</p>
            <p className="mt-2 font-semibold" style={{ color: "var(--ink)" }}>What it may not</p>
            <p>Play-action, RPOs, screens and blitzes happen at the snap and would give the answer away. Personnel and formation
              aren't published during the season, so a model that used them couldn't be run in-season.</p>
          </div>
          <table className="data mt-2 sm:mt-0">
            <thead><tr><th scope="col">Model</th><th scope="col" className="r">Accuracy</th><th scope="col" className="r">Log-loss</th></tr></thead>
            <tbody>
              {p.models.map((m) => (
                <tr key={m.name} style={m === league ? { fontWeight: 600 } : undefined}>
                  <td>{m.name}</td><td className="r">{pct(m.accuracy)}</td><td className="r">{m.log_loss.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs" style={{ color: "var(--ink-2)" }}>
          Log-loss rewards being confidently right and punishes being confidently wrong (lower is better); it's what the
          readability ranks use. The team layer adds each offense's own earlier games that season, the film a defense would
          study; it helps a little on average and a lot for teams with strong habits.
        </p>
        <div className="mt-3 grid grid-cols-1 gap-x-6 sm:grid-cols-[1fr_auto]">
          <CalibrationChart bins={p.calibration} what="How often it was a pass" />
          <table className="data mt-2 self-start sm:mt-0">
            <thead><tr><th scope="col">Season</th><th scope="col" className="r">Down & distance</th><th scope="col" className="r">This model</th></tr></thead>
            <tbody>
              {p.by_season.map((s) => (
                <tr key={s.season}><td>{s.season}</td><td className="r">{pct(s.baseline_accuracy)}</td><td className="r font-semibold">{pct(s.league_accuracy)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section split title="Finding tells without fooling ourselves">
        <div className="space-y-2 text-xs" style={{ color: "var(--ink-2)" }}>
          <p>Each down-and-look spot's pass rate is pulled toward what the league model expected for those same snaps, by about
            {" "}{Math.round(p.k / 0.24)} snaps' worth of weight, so a small sample can't claim 100%.</p>
          <p>Test enough spots and some will look unusual by luck. So each spot gets an exact chance test (how often calls at the
            league's odds would stray this far), corrected for the number of spots tested (Holm–Bonferroni). A <strong>Tell</strong> must
            clear 5% after that; one that only falls outside the 80% range is shown as <strong>Watch</strong>.</p>
          {p.false_tells && (
            <p>
              The check on the check: replaying the Jaguars' season {p.false_tells.sims} times with every call drawn at the league's
              odds, so any tell is luck by construction, <strong>{pct(p.false_tells.uncorrected)}</strong> of seasons showed at least
              one spot outside the 80% range, and <strong>{pct(p.false_tells.corrected)}</strong> showed a Tell. Without the test,
              the page would cry wolf about half the time.
            </p>
          )}
        </div>
      </Section>

      {d && (
        <Section split title="Grading 4th downs"
                 note="Each option's chance to win = a win-probability model combined with the odds of converting, of making the kick, and of where a punt lands. All are trained only on seasons other than the one they judge.">
          <div className="grid grid-cols-1 gap-x-6 sm:grid-cols-[1fr_auto]">
            <div>
              <CalibrationChart bins={d.calibration} what="How often the team with the ball won" />
              <p className="mt-1 text-xs" style={{ color: "var(--ink-2)" }}>
                Log-loss {d.log_loss.toFixed(3)} against {d.log_loss_nflverse.toFixed(3)} for nflverse's own win probability on
                the same {Math.round(d.plays / 1000)}k plays.
              </p>
            </div>
            <div className="mt-2 space-y-3 sm:mt-0">
              <table className="data w-auto">
                <thead><tr><th scope="col">Field goal</th>{Object.keys(d.fg_make).map((k) => <th key={k} scope="col" className="r">{k} yd</th>)}</tr></thead>
                <tbody><tr><td>Made</td>{Object.values(d.fg_make).map((v, i) => <td key={i} className="r">{pct(v)}</td>)}</tr></tbody>
              </table>
              <table className="data w-auto">
                <thead><tr><th scope="col">4th &amp; …</th>{Object.keys(d.fourth_and_convert).map((k) => <th key={k} scope="col" className="r">{k}</th>)}</tr></thead>
                <tbody><tr><td>Converted</td>{Object.values(d.fourth_and_convert).map((v, i) => <td key={i} className="r">{pct(v)}</td>)}</tr></tbody>
              </table>
              <p className="text-[11px]" style={muted}>At midfield. League teams went for it {pct(d.league_go_rate_when_go)} of the time the model clearly said go.</p>
            </div>
          </div>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-xs" style={{ color: "var(--ink-2)" }}>
            <li><strong>Two models, handed over by the clock.</strong> A grading audit compares nearby game states, and tree models
              put steps between them: one valued going for two when up 6 in the first half at +4.8 points of win chance, where
              expected points say about zero. A smooth spline model fixed that but missed the end of games, once rating a punt,
              down 3 with 2:00 left, above going for it. So the smooth model runs the game and hands over to a clock-aware tree
              between {Math.round(d.handover_seconds[0] / 60)}:00 and {Math.round(d.handover_seconds[1] / 60)}:00 left.</li>
            <li><strong>Toss-ups aren't mistakes.</strong> When the options are within {(d.close_call * 100).toFixed(0)} point of win
              chance, the call is a toss-up and isn't counted against anyone.</li>
            <li><strong>Not graded.</strong> Two-point tries turn on football's key numbers late in games (down 6 wins with a touchdown,
              down 7 ties, down 8 needs two scores), which this model can't learn reliably from five seasons: taught them directly,
              it valued a 7-point lead below a 6-point one. Timeouts have no credible what-if.</li>
          </ul>
        </Section>
      )}

      <Section split title="Limits">
        <ul className="list-disc space-y-1 pl-5 text-xs" style={{ color: "var(--ink-2)" }}>
          <li>Charting is done by people: FTN's motion, box and blitz calls carry some human error. Two sources disagree on QB
            alignment on about 1% of snaps.</li>
          <li>Personnel (11, 12, 21…) is the biggest missing input during the season. When nflverse publishes it, it can be added.</li>
          <li>A season is 17 games. Most down-and-look spots never reach the 15 snaps a tell needs, and two good games or two bad
            ones move a team several places in the readability ranks.</li>
          <li>Win probability doesn't know who's injured or the weather, and field-goal odds are the league's by distance, not a given kicker's range.</li>
        </ul>
      </Section>

      <footer className="mt-6 border-t pt-2 text-[10px]" style={{ borderColor: "var(--hairline)", color: "var(--muted)" }}>
        Independent student project, not affiliated with or endorsed by the Jacksonville Jaguars or the NFL.
        Data: nflverse (CC-BY 4.0) and FTN Data.
      </footer>
    </article>
  );
}
