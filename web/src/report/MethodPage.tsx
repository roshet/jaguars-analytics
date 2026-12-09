import { useEffect } from "react";
import { CartesianGrid, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import { pct, shortDate } from "../data";
import { GLOSSARY, Term } from "../glossary";
import type { MethodReport } from "../types/method";
import { Section, Stat } from "./parts";

type Bin = MethodReport["predictability"]["calibration"][number];
type Check = MethodReport["audit"][number];

const muted = { color: "var(--muted)" };
const AXIS = { stroke: "var(--axis)", tick: { fill: "var(--ink-2)", fontSize: 11 } };

/** What the model said against what happened, one dot per tenth of the range. Dots on the line: honest odds. */
export function CalibrationChart({ bins, what }: { bins: Bin[]; what: string }) {
  const data = bins.map((b) => ({ x: b.predicted, y: b.observed, n: b.n }));
  return (
    <div className="keep">
      <div className="mb-1 flex flex-wrap gap-4 text-xs" style={{ color: "var(--ink-2)" }}>
        <span className="flex items-center gap-1.5">
          <svg width="10" height="10" aria-hidden><circle cx="5" cy="5" r="4" style={{ fill: "var(--chart-team)" }} /></svg>
          {what}
        </span>
        <span className="flex items-center gap-1.5">
          <svg width="20" height="8" aria-hidden><line x1="0" y1="4" x2="20" y2="4" strokeDasharray="4 3" style={{ stroke: "var(--chart-league)", strokeWidth: 2 }} /></svg>
          Where honest odds would sit
        </span>
      </div>
      <div className="h-56 w-full">
        <ResponsiveContainer>
          <ScatterChart margin={{ top: 8, right: 12, bottom: 22, left: 8 }}>
            <CartesianGrid stroke="var(--hairline)" />
            <XAxis type="number" dataKey="x" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={pct} {...AXIS}
                   label={{ value: "what the model said", position: "insideBottom", offset: -12, fill: "var(--muted)", fontSize: 10 }} />
            <YAxis type="number" dataKey="y" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={pct} width={44} {...AXIS}
                   label={{ value: "what happened", angle: -90, position: "insideLeft", offset: 4, fill: "var(--muted)", fontSize: 10 }} />
            <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} strokeDasharray="4 3" stroke="var(--chart-league)" strokeWidth={2} />
            <Tooltip cursor={false}
                     contentStyle={{ background: "var(--surface)", border: "1px solid var(--axis)", fontSize: 12, color: "var(--ink)" }}
                     content={({ payload }) => {
                       const b = payload?.[0]?.payload as { x: number; y: number; n: number } | undefined;
                       return b ? (
                         <div className="rounded px-2 py-1 text-xs" style={{ background: "var(--surface)", border: "1px solid var(--axis)", color: "var(--ink)" }}>
                           Said about {pct(b.x)} · happened {pct(b.y)} · {b.n.toLocaleString()} plays
                         </div>
                       ) : null;
                     }} />
            <Scatter data={data} isAnimationActive={false}
                     shape={(p: { cx?: number; cy?: number }) => (
                       <circle cx={p.cx} cy={p.cy} r={5} style={{ fill: "var(--chart-team)", stroke: "var(--surface)", strokeWidth: 2 }} />
                     )} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

interface BarRow {
  label: string;
  value: number;
  ours?: boolean;
}

/** Labelled horizontal bars from zero; the site's own row in teal, the rest grey. */
export function HBars({ title, rows, fmt = pct }: { title: string; rows: BarRow[]; fmt?: (x: number) => string }) {
  return (
    <figure className="keep">
      <figcaption className="mb-1 text-xs font-semibold">{title}</figcaption>
      <div className="space-y-1.5">
        {rows.map((r) => (
          <div key={r.label} className="text-xs" title={`${r.label}: ${fmt(r.value)}`}>
            <div className={r.ours ? "font-semibold" : undefined} style={r.ours ? undefined : { color: "var(--ink-2)" }}>{r.label}</div>
            <div className="mt-0.5 flex items-center gap-2">
              <span className="h-3 flex-1 rounded-sm" style={{ background: "var(--hairline)" }}>
                <span className="block h-3 rounded-sm"
                      style={{ width: `${r.value * 100}%`, background: r.ours ? "var(--chart-team)" : "var(--chart-league)" }} />
              </span>
              <span className={`num w-12 text-right ${r.ours ? "font-semibold" : ""}`}>{fmt(r.value)}</span>
            </div>
          </div>
        ))}
      </div>
    </figure>
  );
}

/** The one-sentence answer a section opens with. */
function Answer({ children }: { children: React.ReactNode }) {
  return <p className="text-sm">{children}</p>;
}

function Question({ children }: { children: React.ReactNode }) {
  return <h3 className="mt-4 text-sm font-bold">{children}</h3>;
}

/** The method in full, every term linked to its explanation. Always shown, and printed. */
function HowItsDone({ children }: { children: React.ReactNode }) {
  return (
    <div className="how mt-3 space-y-2 rounded px-3 py-2 text-xs" style={{ background: "var(--page)", color: "var(--ink-2)" }}>
      <p className="font-semibold" style={{ color: "var(--ink)" }}>How it's done</p>
      {children}
    </div>
  );
}

/** Every term the site uses, each with what it is, an example, and why it's used. */
function Glossary() {
  return (
    <dl className="space-y-4">
      {GLOSSARY.map((e) => (
        <div key={e.id} id={`term-${e.id}`} className="glossary-entry keep">
          <dt className="text-sm font-bold">{e.term}</dt>
          <dd className="mt-1 space-y-1 text-xs" style={{ color: "var(--ink-2)" }}>
            <p><span className="font-semibold" style={{ color: "var(--ink)" }}>What it is. </span>{e.what}</p>
            <div><span className="font-semibold" style={{ color: "var(--ink)" }}>Example. </span>{e.example}</div>
            <p><span className="font-semibold" style={{ color: "var(--ink)" }}>Why it's used. </span>{e.why}</p>
          </dd>
        </div>
      ))}
    </dl>
  );
}

const PLAIN: Record<string, { label: string; ours?: boolean }> = {
  "Down & distance": { label: "Down and distance only" },
  Situation: { label: "Full game situation: down, distance, field, score, clock" },
  "nflverse xpass": { label: "nflverse's public expected-pass model" },
  "Situation + look (league model)": { label: "This site: the situation plus what the offense shows", ours: true },
  "+ team film (team layer)": { label: "…plus that team's own earlier games, as an opposing scout would add" },
};

type Worked = NonNullable<NonNullable<MethodReport["decisions"]>["example"]>;
const OPTION = { go: "Go for it", fg: "Kick the field goal", punt: "Punt" } as const;
const p1 = (x: number) => `${(x * 100).toFixed(1)}%`;

/** "opp 42" -> "the HOU 42"; "own 32" -> "the Jaguars' 32"; "midfield" -> "midfield". */
export function spot(field: string, opponent: string): string {
  if (field === "midfield") return "midfield";
  const [side, yards] = field.split(" ");
  return side === "opp" ? `the ${opponent} ${yards}` : `the Jaguars' ${yards}`;
}

/** A margin in words from one side: 3 -> "up 3", -3 -> "down 3", 0 -> "tied". */
export function margin(m: number): string {
  return m === 0 ? "tied" : m > 0 ? `up ${m}` : `down ${-m}`;
}

/** What a made field goal does to a margin: -3 -> "tying the game", -1 -> "taking the lead", 4 -> "going up 7". */
export function afterKick(m: number): string {
  const next = m + 3;
  if (next === 0) return "tying the game";
  if (m < 0 && next > 0) return "taking the lead";
  return next > 0 ? `going up ${next}` : `pulling within ${-next}`;
}

function Step({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <div className="keep mt-3 grid grid-cols-[22px_1fr] gap-2">
      <span className="flex h-5 w-5 items-center justify-center rounded-full text-[11px] font-bold"
            style={{ background: "var(--band)", color: "var(--band-ink)" }}>{n}</span>
      <div>
        <p className="text-xs font-semibold">{title}</p>
        <div className="mt-1 text-xs" style={{ color: "var(--ink-2)" }}>{children}</div>
      </div>
    </div>
  );
}

/** One option's arithmetic, written out: chance it works × what that leaves + chance it doesn't × what that leaves. */
function OptionMath({ label, works, fails, b }: { label: string; works: string; fails: string; b: Worked["go"] }) {
  if (b.chance === null || b.win_if_yes === null || b.win_if_no === null) return null;
  return (
    <div className="mt-2">
      <p className="font-semibold" style={{ color: "var(--ink)" }}>{label}: {p1(b.total)} chance to win</p>
      <ul className="list-disc pl-5">
        <li>{pct(b.chance)} chance it works. {works}, the Jaguars' chance to win the game is {p1(b.win_if_yes)}.</li>
        <li>{pct(1 - b.chance)} chance it doesn't. {fails}, it's {p1(b.win_if_no)}.</li>
      </ul>
      <p className="num mt-0.5">
        {b.chance.toFixed(2)} × {p1(b.win_if_yes)} + {(1 - b.chance).toFixed(2)} × {p1(b.win_if_no)} = <strong>{p1(b.total)}</strong>
      </p>
    </div>
  );
}

export function WorkedExample({ ex }: { ex: Worked }) {
  const opts = [
    { id: "go" as const, total: ex.go.total },
    ...(ex.fg ? [{ id: "fg" as const, total: ex.fg.total }] : []),
    ...(ex.punt ? [{ id: "punt" as const, total: ex.punt.total }] : []),
  ];
  return (
    <div className="mt-2 rounded px-3 py-2" style={{ border: "1px solid var(--hairline)" }}>
      <Step n={1} title="The situation">
        Week {ex.week} vs {ex.opponent}: 4th &amp; {ex.ydstogo} at {spot(ex.field, ex.opponent)}, {margin(ex.margin)}, {ex.clock}{" "}
        left in quarter {ex.qtr}. The options: {opts.map((o) => OPTION[o.id].toLowerCase()).join(", ")}.
      </Step>
      <Step n={2} title="Each option's chance to win the game">
        <OptionMath label="Go for it" b={ex.go} works="Convert, and with a new set of downs"
                    fails={`Fail, and ${ex.opponent} takes over right there`} />
        {ex.fg && (
          <OptionMath label={`Kick the field goal${ex.kick_yards ? ` (about ${ex.kick_yards} yards)` : ""}`} b={ex.fg}
                      works={`Make it (${afterKick(ex.margin)}), and after the kickoff`}
                      fails={`Miss, and ${ex.opponent} takes over near the spot of the kick`} />
        )}
        {ex.punt && (
          <div className="mt-2">
            <p className="font-semibold" style={{ color: "var(--ink)" }}>Punt: {p1(ex.punt.total)} chance to win</p>
            <p>{ex.opponent} usually takes over around its {ex.punt.lands}, {margin(-ex.margin)}, which leaves the Jaguars{" "}
              {p1(ex.punt.total)}.</p>
          </div>
        )}
      </Step>
      <Step n={3} title="The grade">
        <HBars title="Chance to win the game, by option" fmt={p1} rows={opts.map((o) => ({
          label: `${OPTION[o.id]}${o.id === ex.best ? " (best)" : ""}${o.id === ex.choice ? " (chosen)" : ""}`,
          value: o.total, ours: o.id === ex.best,
        }))} />
        <p className="mt-2">
          {OPTION[ex.best]} was best. They chose to {OPTION[ex.choice].toLowerCase()}, which cost{" "}
          <strong>{(ex.cost * 100).toFixed(1)} <Term id="points-of-win-chance">points of win chance</Term></strong>. What
          happened: {ex.description} The grade judges the decision with what was known before the snap, not the result.
        </p>
      </Step>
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
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (id) document.getElementById(id)?.scrollIntoView({ block: "start" });
  }, []);
  const p = report.predictability;
  const byName = Object.fromEntries(p.models.map((m) => [m.name, m]));
  const league = byName["Situation + look (league model)"];
  const xpass = byName["nflverse xpass"];
  const plays = report.coverage.reduce((a, s) => a + s.plays, 0);
  const passed = report.audit.filter((c) => c.status === "ok").length;
  const d = report.decisions;
  const ex = d?.example ?? null;
  const seasons = `${p.seasons[0]}–${p.seasons[p.seasons.length - 1]}`;

  return (
    <article className="sheet mx-auto max-w-[8.5in] px-4 py-5 sm:px-6" style={{ background: "var(--surface)" }}>
      <header className="-mx-4 -mt-5 mb-4 px-4 py-3 sm:-mx-6 sm:px-6" style={{ background: "var(--band)", color: "var(--band-ink)" }}>
        <div className="text-xs uppercase tracking-wide opacity-80">Method</div>
        <h1 className="text-xl font-bold leading-tight">How the numbers on this site are made, and how far to trust them</h1>
        <div className="mt-0.5 text-xs opacity-80">Rebuilt with the data · updated {shortDate(report.built_at)}</div>
      </header>
      <p className="mb-3 text-xs" style={{ color: "var(--ink-2)" }}>
        Every technical term on this site is <Term id="accuracy">underlined like this</Term> and explained, with an example, under{" "}
        <a href="#key-terms" className="term">Key terms</a> at the end of this page.
      </p>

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
          <li><strong>FTN charting.</strong> FTN Data, a sports data company, has people chart every NFL snap by hand from
            video, recording what the official play-by-play doesn't: what the offense showed before the snap (QB alignment,
            backs, motion, box count) and what happened at it (play-action, blitzers). nflverse publishes it free from 2022,
            which is why the analysis starts there. It's the source of the play-call model's edge over situation alone.</li>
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

      <Section split title="Can you tell pass or run before the snap?">
        {league && xpass && (
          <Answer>
            Yes: the model calls it right <strong>{pct(league.accuracy)}</strong> of the time,{" "}
            {Math.round((league.accuracy - xpass.accuracy) * 100)} points better than nflverse's public expected-pass model. Every
            one of those {p.snaps.toLocaleString()} calls was made on a season the model had never seen.
          </Answer>
        )}
        <div className="mt-3 grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
          <HBars title="How often each approach calls it right"
                 rows={p.models.map((m) => ({ label: PLAIN[m.name]?.label ?? m.name, value: m.accuracy, ours: PLAIN[m.name]?.ours }))} />
          <div className="text-xs" style={{ color: "var(--ink-2)" }}>
            <p className="font-semibold" style={{ color: "var(--ink)" }}>What the model gets to see</p>
            <p>Only what a defense sees before the snap: down, distance, field position, score, clock, timeouts, and the offense's
              look (QB alignment, number of backs, motion, tempo, defenders in the box).</p>
            <p className="mt-2 font-semibold" style={{ color: "var(--ink)" }}>What it doesn't</p>
            <p>Play-action, RPOs, screens and blitzes: they happen at the snap and would give the answer away. Personnel and
              formation: they aren't published during the season, so a model that needed them couldn't run in-season.</p>
          </div>
        </div>

        <Question>When it says 70%, is it a pass 70% of the time?</Question>
        <p className="mb-2 text-xs" style={{ color: "var(--ink-2)" }}>
          Yes. Each dot groups plays by what the model said beforehand, and the dots sit on the line, so its percentages can
          be taken at face value. That matters because the self-scout's "league expects" figures are these percentages.
        </p>
        <CalibrationChart bins={p.calibration} what="Groups of plays" />

        <Question>Does it hold up every season?</Question>
        <p className="mb-2 text-xs" style={{ color: "var(--ink-2)" }}>
          Yes: {pct(Math.min(...p.by_season.map((s) => s.league_accuracy)))}–{pct(Math.max(...p.by_season.map((s) => s.league_accuracy)))} in
          every season, against {pct(Math.min(...p.by_season.map((s) => s.baseline_accuracy)))}–{pct(Math.max(...p.by_season.map((s) => s.baseline_accuracy)))} for
          down and distance alone.
        </p>
        <table className="data max-w-sm">
          <thead><tr><th scope="col">Season</th><th scope="col" className="r">Down & distance only</th><th scope="col" className="r">This site</th></tr></thead>
          <tbody>
            {p.by_season.map((s) => (
              <tr key={s.season}><td>{s.season}</td><td className="r">{pct(s.baseline_accuracy)}</td><td className="r font-semibold">{pct(s.league_accuracy)}</td></tr>
            ))}
          </tbody>
        </table>

        <HowItsDone>
          <p>The model is a gradient-boosted tree model (many small decision trees, each one correcting the last), trained on every
            regular-season designed run and dropback since 2022. It's scored two ways, by <Term id="accuracy">accuracy</Term> and
            by <Term id="log-loss">log-loss</Term> (lower is better; guessing 50/50 on every play scores 0.69):</p>
          <table className="data" style={{ width: "auto" }}>
            <thead><tr><th scope="col">Approach</th><th scope="col" className="r">Accuracy</th><th scope="col" className="r">Log-loss</th></tr></thead>
            <tbody>
              {p.models.map((m) => (
                <tr key={m.name}><td>{PLAIN[m.name]?.label ?? m.name}</td><td className="r">{pct(m.accuracy)}</td><td className="r">{m.log_loss.toFixed(3)}</td></tr>
              ))}
            </tbody>
          </table>
          <p>Every prediction is <Term id="out-of-sample">out of sample</Term>, and the percentages are{" "}
            <Term id="calibration">calibrated</Term>, as the chart shows. The{" "}
            <Term id="readability">readability rank</Term> on the self-scout uses log-loss, because it counts how confidently the
            model was wrong.</p>
          <p>The last bar adds each team's own earlier games that season, learned week by week the way an opposing scout would,
            with small samples <Term id="shrinkage">pulled toward the league</Term> (about {Math.round(p.k / 0.24)} snaps' worth).
            The tells don't use it: they compare the Jaguars with the league, which is the yardstick a defense starts from.</p>
        </HowItsDone>
      </Section>

      <Section split title="How do we know a tell isn't luck?">
        {p.false_tells ? (
          <Answer>
            Every tell is tested against luck. An offense with <em>no</em> habits would still show a false tell in{" "}
            <strong>{pct(p.false_tells.uncorrected)}</strong> of seasons without the test, and in{" "}
            <strong>{pct(p.false_tells.corrected)}</strong> with it.
          </Answer>
        ) : (
          <Answer>Every tell is tested against luck before the page calls it one.</Answer>
        )}
        <div className="mt-3 grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
          {p.false_tells && (
            <HBars title="Seasons showing a false tell, for an offense with no real habits"
                   rows={[
                     { label: "Without the luck test", value: p.false_tells.uncorrected },
                     { label: "With it (what this site does)", value: p.false_tells.corrected, ours: true },
                   ]} />
          )}
          <div className="space-y-2 text-xs" style={{ color: "var(--ink-2)" }}>
            <p><strong style={{ color: "var(--ink)" }}>Small samples are pulled toward the league.</strong> A spot the Jaguars
              have run 20 times can't claim 100%: its rate is nudged toward what the league would expect until there's enough
              film to say otherwise.</p>
            <p><strong style={{ color: "var(--ink)" }}>Then each spot is checked against chance.</strong> Look at enough spots and
              some will look unusual by luck alone, so the bar rises with the number of spots checked. A <strong>Tell</strong> clears
              it; a spot that looks unusual but could still be luck is marked <strong>Watch</strong>.</p>
          </div>
        </div>
        <HowItsDone>
          <p>Tells are found on <Term id="neutral">neutral snaps</Term>, grouped by down and distance and by{" "}
            <Term id="look">look</Term>; a spot needs at least 15 snaps. Each spot's rate is compared with what the{" "}
            <Term id="league-expects">league expects</Term> for those exact snaps, after{" "}
            <Term id="shrinkage">shrinkage</Term> (about {Math.round(p.k / 0.24)} snaps' worth of league added).</p>
          <p><Term id="luck-test">The luck test</Term> takes each snap's own league odds and works out exactly how likely a pass
            count this far from the league would be by chance, doubled because a departure in either direction counts. Those chances
            are then corrected for the number of spots checked (Holm–Bonferroni). A <Term id="tell-watch">Tell</Term> must come out
            under 5% after the correction; a Watch only falls outside the 80% likely range.</p>
          {p.false_tells && (
            <p>The bars come from replaying the Jaguars' neutral snaps {p.false_tells.sims} times with every call drawn at the
              league's odds, so any tell found is luck by construction. The simulation reruns with every model build.</p>
          )}
        </HowItsDone>
      </Section>

      {d && (
        <Section split title="How is a 4th-down call graded?">
          <Answer>
            By working out each option's <Term id="win-probability">chance to win the game</Term>, then comparing the option the
            coach chose with the best one. {ex ? "Here is the Jaguars' costliest call this season, step by step." : ""}
          </Answer>

          {ex && <WorkedExample ex={ex} />}

          <Question>Can those pieces be trusted?</Question>
          <p className="mb-2 text-xs" style={{ color: "var(--ink-2)" }}>
            Every number in the steps above comes from one of three models, each trained only on seasons other than the one it
            judges. Each can be checked against what really happened.
          </p>
          <p className="text-xs font-semibold">The odds of converting and of making the kick</p>
          <p className="mb-2 text-xs" style={{ color: "var(--ink-2)" }}>
            They should match football common sense, and they do:
          </p>
          <div className="flex flex-wrap gap-x-8 gap-y-3">
            <table className="data" style={{ width: "auto" }}>
              <thead><tr><th scope="col">Field goal from</th>{Object.keys(d.fg_make).map((k) => <th key={k} scope="col" className="r">{k} yd</th>)}</tr></thead>
              <tbody><tr><td>Good</td>{Object.values(d.fg_make).map((v, i) => <td key={i} className="r">{pct(v)}</td>)}</tr></tbody>
            </table>
            <table className="data" style={{ width: "auto" }}>
              <thead><tr><th scope="col">4th &amp; …, at midfield</th>{Object.keys(d.fourth_and_convert).map((k) => <th key={k} scope="col" className="r">{k}</th>)}</tr></thead>
              <tbody><tr><td>Converted</td>{Object.values(d.fourth_and_convert).map((v, i) => <td key={i} className="r">{pct(v)}</td>)}</tr></tbody>
            </table>
          </div>
          <p className="mt-3 text-xs font-semibold">The chance to win the game after each outcome</p>
          <p className="mb-2 text-xs" style={{ color: "var(--ink-2)" }}>
            When the model says a team has a 70% chance to win the game, does that team go on to win 70% of the time? Plays are
            grouped by what the model said and checked against how the games ended. The dots sit on the line, so its chances can
            be taken at face value.
          </p>
          <CalibrationChart bins={d.calibration} what="Groups of plays, by the chance to win the game" />

          <Question>What isn't graded, and why</Question>
          <ul className="list-disc space-y-1 pl-5 text-xs" style={{ color: "var(--ink-2)" }}>
            <li><strong>Close calls.</strong> When the options are within {(d.close_call * 100).toFixed(0)} point of win chance,
              it's a <Term id="toss-up">toss-up</Term> and isn't counted against anyone.</li>
            <li><strong>Two-point tries.</strong> They depend on exact late-game scores (down 6 wins with a touchdown, down 7 only
              ties, down 8 needs two scores), and five seasons aren't enough for this model to learn those reliably.</li>
            <li><strong>Timeouts.</strong> There's no trustworthy way to know what would have happened without one.</li>
          </ul>

          <HowItsDone>
            <p>The three models: win probability (from score, clock, field position, down and distance, timeouts and the pregame
              spread); the odds of converting, learned from every 3rd and 4th down; and field-goal odds by distance. Where a punt
              lands comes from where drives actually started after punts from each spot. All are{" "}
              <Term id="out-of-sample">out of sample</Term>. Each option is scored as in the steps above; gaps are in{" "}
              <Term id="points-of-win-chance">points of win chance</Term>.</p>
            <p>The win-probability model scores {d.log_loss.toFixed(3)} on <Term id="log-loss">log-loss</Term>, against{" "}
              {d.log_loss_nflverse.toFixed(3)} for nflverse's own on the same {Math.round(d.plays / 1000)}k plays. It is really two
              models handed over by the clock. For most of the game, a smooth curve (a spline logistic regression), because tree
              models gave jumpy answers between nearly identical game states: one valued going for two when up 6 in the first half
              at +4.8 points of win chance, where it should be about zero. Over the last {Math.round(d.handover_seconds[0] / 60)}
              {" "}minutes, it hands over to a tree model, fully by {Math.round(d.handover_seconds[1] / 60)}:00 left, because the
              smooth curve missed how the team with the ball can run out the clock (it once preferred punting, down 3 with 2:00 left).</p>
            <p>Two-point tries: given exact late-game scores to learn from, the model came out ranking a 7-point lead below a
              6-point one, so tries are left ungraded rather than graded badly. Across the league, teams went for it{" "}
              {pct(d.league_go_rate_when_go)} of the time the model favoured going by a point or more.</p>
          </HowItsDone>
        </Section>
      )}

      <Section split title="Limits">
        <ul className="list-disc space-y-1 pl-5 text-xs" style={{ color: "var(--ink-2)" }}>
          <li>Charting is done by people: FTN's motion, box and blitz calls carry some human error. Two sources disagree on QB
            alignment on about 1% of snaps.</li>
          <li>Personnel, meaning how many running backs and tight ends are on the field ("11 personnel" is one of each), is the
            biggest missing input during the season. When nflverse publishes it, it can be added.</li>
          <li>A season is 17 games. Most down-and-look spots never reach the 15 snaps a tell needs, and two good games or two bad
            ones move a team several places in the readability ranks.</li>
          <li>Win probability doesn't know who's injured or the weather, and field-goal odds are the league's by distance, not a given kicker's range.</li>
        </ul>
      </Section>

      <section id="key-terms" className="split mt-6">
        <h2 className="text-base font-bold">Key terms, explained</h2>
        <p className="mt-0.5 mb-3 text-xs" style={{ color: "var(--ink-2)" }}>
          Every technical term used on this site: what it is, an example, and why it's used.
        </p>
        <Glossary />
      </section>

      <footer className="mt-6 border-t pt-2 text-[10px]" style={{ borderColor: "var(--hairline)", color: "var(--muted)" }}>
        Independent student project, not affiliated with or endorsed by the Jacksonville Jaguars or the NFL.
        Data: nflverse (CC-BY 4.0) and FTN Data.
      </footer>
    </article>
  );
}
