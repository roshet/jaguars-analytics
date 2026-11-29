import {
  CartesianGrid, LabelList, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { pct, readability } from "../data";
import type { SelfScoutReport } from "../types/self-scout";
import { useHoverTip } from "./parts";

type Tell = SelfScoutReport["tells"][number];
type Readability = SelfScoutReport["readability"][number];
type Game = SelfScoutReport["by_game"][number];
type Cell = SelfScoutReport["heatmap"][number];

const AXIS = { stroke: "var(--axis)", tick: { fill: "var(--ink-2)", fontSize: 11 } };
const TIP_STYLE = {
  contentStyle: { background: "var(--surface)", border: "1px solid var(--axis)", fontSize: 12, color: "var(--ink)" },
  labelStyle: { color: "var(--ink)", fontWeight: 600 },
  itemStyle: { color: "var(--ink)" },
};

/* --- tells: estimate, 80% interval, and the league's expectation on one 0-100% scale ---- */

export function LegendTells() {
  return (
    <div className="flex flex-wrap items-center gap-4 text-xs" style={{ color: "var(--ink-2)" }}>
      <span className="flex items-center gap-1.5">
        <svg width="28" height="10" aria-hidden><rect x="0" y="3" width="28" height="4" rx="2" style={{ fill: "var(--chart-team)", opacity: 0.35 }} />
          <circle cx="14" cy="5" r="4" style={{ fill: "var(--chart-team)", stroke: "var(--surface)", strokeWidth: 2 }} /></svg>
        Jaguars estimate, 80% range
      </span>
      <span className="flex items-center gap-1.5">
        <svg width="10" height="14" aria-hidden><line x1="5" y1="0" x2="5" y2="14" strokeDasharray="3 2" style={{ stroke: "var(--ink-2)", strokeWidth: 2 }} /></svg>
        League expects
      </span>
    </div>
  );
}

/** "0.3%" / "<0.1%" / "59%": a probability as a reader would say it. */
export const chancePct = (p: number) => (p < 0.001 ? "<0.1%" : p < 0.1 ? `${(p * 100).toFixed(1)}%` : pct(p));

function Badge({ status }: { status: Tell["status"] }) {
  if (status === "none") return null;
  const tell = status === "tell";
  return (
    <span className="mr-1.5 rounded px-1.5 py-0.5 text-xs font-semibold"
          style={tell
            ? { background: "var(--accent)", color: "#fff", border: "1px solid var(--accent)" }
            : { color: "var(--accent)", border: "1px solid var(--accent)" }}>
      {tell ? "Tell" : "Watch"}
    </span>
  );
}

export function TellRows({ tells, tested }: { tells: Tell[]; tested: number }) {
  const { ref, show, hide, layer } = useHoverTip();
  return (
    <div ref={ref} className="relative">
      <ol className="divide-y" style={{ borderColor: "var(--hairline)" }}>
        {tells.map((t) => {
          const detail = (
            <>
              <div className="font-semibold">{t.down_group} · {t.look}</div>
              <div>Observed {pct(t.observed)} pass ({t.passes} of {t.snaps})</div>
              <div>Estimate {pct(t.estimate)}, 80% range {pct(t.low)}–{pct(t.high)}</div>
              <div>League expects {pct(t.expected)} on these snaps</div>
              <div>Chance alone: {chancePct(t.p_chance)}; after testing {tested} spots: {chancePct(t.p_adjusted)}</div>
            </>
          );
          return (
            <li key={`${t.down_group}|${t.look}`} className="keep grid grid-cols-1 gap-1 py-2 sm:grid-cols-[1fr_200px] sm:items-center sm:gap-4"
                style={{ borderColor: "var(--hairline)" }}>
              <p className="text-sm">
                <Badge status={t.status} />
                {t.sentence}
              </p>
              <svg viewBox="0 0 200 22" className="h-6 w-full" role="img" tabIndex={0}
                   aria-label={`Estimate ${pct(t.estimate)} pass, range ${pct(t.low)} to ${pct(t.high)}; league expects ${pct(t.expected)}`}
                   onPointerEnter={(e) => show(e, detail)} onPointerMove={(e) => show(e, detail)}
                   onPointerLeave={hide} onFocus={(e) => show(e, detail)} onBlur={hide}>
                <line x1="0" x2="200" y1="11" y2="11" style={{ stroke: "var(--hairline)", strokeWidth: 1 }} />
                <line x1="100" x2="100" y1="6" y2="16" style={{ stroke: "var(--axis)", strokeWidth: 1 }} />
                <rect x={t.low * 200} y="8" width={Math.max((t.high - t.low) * 200, 2)} height="6" rx="3"
                      style={{ fill: "var(--chart-team)", opacity: 0.35 }} />
                <line x1={t.expected * 200} x2={t.expected * 200} y1="2" y2="20" strokeDasharray="3 2"
                      style={{ stroke: "var(--ink-2)", strokeWidth: 2 }} />
                <circle cx={t.estimate * 200} cy="11" r="5"
                        style={{ fill: "var(--chart-team)", stroke: "var(--surface)", strokeWidth: 2 }} />
              </svg>
            </li>
          );
        })}
      </ol>
      <div className="mt-1 flex justify-end text-[10px] sm:pl-[calc(100%-200px)]" style={{ color: "var(--muted)" }}>
        <span className="flex w-[200px] justify-between"><span>0% pass</span><span>50%</span><span>100%</span></span>
      </div>
      {layer}
    </div>
  );
}

/* --- heatmap: pass rate by down group (rows) and look (columns), tinted by departure ------ */

export const THIN = 8;
/** A 20-point (shrunk) departure from the league is the full tint. */
const FULL_TINT = 0.2;

/** Tint by the shrunk estimate, as the tells are judged: 8 snaps can't shout like 40. */
export function heatStyle(c: Cell): React.CSSProperties {
  const gap = c.estimate - c.expected;
  return {
    ["--heat-pole" as string]: gap >= 0 ? "var(--div-pass)" : "var(--div-run)",
    ["--heat-amt" as string]: `${Math.round(Math.min(Math.abs(gap) / FULL_TINT, 1) * 100)}%`,
  };
}

export function Heatmap({ report }: { report: SelfScoutReport }) {
  const { ref, show, hide, layer } = useHoverTip();
  const byKey = new Map(report.heatmap.map((c) => [`${c.down_group}|${c.look}`, c]));
  return (
    <div ref={ref} className="relative">
      <div className="overflow-x-auto">
        <table className="data heatmap min-w-[560px]">
          <thead>
            <tr>
              <th scope="col">Down</th>
              {report.looks.map((look) => <th key={look} scope="col" className="!whitespace-normal text-center">{look}</th>)}
            </tr>
          </thead>
          <tbody>
            {report.down_groups.map((down) => (
              <tr key={down}>
                <th scope="row" className="font-semibold">{down}</th>
                {report.looks.map((look) => {
                  const c = byKey.get(`${down}|${look}`);
                  if (!c) return <td key={look} className="text-center" style={{ color: "var(--muted)" }}>–</td>;
                  const thin = c.snaps < THIN;
                  const detail = (
                    <>
                      <div className="font-semibold">{down} · {look}</div>
                      <div>Jaguars {pct(c.observed)} pass on {c.snaps} plays</div>
                      <div>League expects {pct(c.expected)}</div>
                      {!thin && <div>Estimate after small-sample shrinkage: {pct(c.estimate)}</div>}
                      {thin && <div style={{ color: "var(--muted)" }}>Fewer than {THIN} plays: not tinted</div>}
                    </>
                  );
                  return (
                    <td key={look} className={`heat text-center ${thin ? "thin" : ""}`} style={thin ? undefined : heatStyle(c)}
                        tabIndex={0} onPointerEnter={(e) => show(e, detail)} onPointerMove={(e) => show(e, detail)}
                        onPointerLeave={hide} onFocus={(e) => show(e, detail)} onBlur={hide}>
                      <div className="num font-semibold">{pct(c.observed)}</div>
                      <div className="num text-[10px]" style={{ color: thin ? "var(--muted)" : "var(--ink-2)" }}>
                        <div>{c.snaps} {c.snaps === 1 ? "play" : "plays"}</div>
                        <div>league {pct(c.expected)}</div>
                      </div>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs" style={{ color: "var(--ink-2)" }}>
        <span>More run than the league</span>
        <span className="h-3 w-40 rounded" aria-hidden
              style={{ background: "linear-gradient(to right, var(--div-run), var(--div-mid), var(--div-pass))" }} />
        <span>More pass than the league</span>
        <span className="ml-2" style={{ color: "var(--muted)" }}>Each cell: Jaguars pass rate, plays run, and what the league would expect. Tint is shrunk for small samples; under {THIN} plays, none.</span>
      </div>
      {layer}
    </div>
  );
}

/* --- readability by season: rank of 32, 1 at the top -------------------------------------- */

export function ReadabilityChart({ rows, teams }: { rows: Readability[]; teams: number }) {
  const data = rows.map((r) => ({ season: String(r.season), rank: r.rank_league, label: `#${r.rank_league}`, r }));
  return (
    <div className="h-48 w-full">
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 18, right: 24, bottom: 4, left: 4 }}>
          <CartesianGrid vertical={false} stroke="var(--hairline)" />
          <XAxis dataKey="season" {...AXIS} tickLine={false} padding={{ left: 24, right: 24 }} />
          <YAxis reversed domain={[1, teams]} ticks={[1, 8, 16, 24, teams]} width={30} {...AXIS} tickLine={false} />
          <Tooltip {...TIP_STYLE} formatter={(v: number) => [`${readability(v, teams)} of ${teams}`, "Offense to read"]}
                   labelFormatter={(s: string) => `${s} season`} />
          <Line type="linear" dataKey="rank" strokeWidth={2} isAnimationActive={false}
                stroke="var(--chart-team)" dot={{ r: 4, fill: "var(--chart-team)", stroke: "var(--surface)", strokeWidth: 2 }}
                activeDot={{ r: 6 }}>
            <LabelList dataKey="label" position="top" style={{ fill: "var(--ink)", fontSize: 11, fontWeight: 600 }} />
          </Line>
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

/* --- game by game: the Jaguars' pass rate against what the league would expect ------------ */

export function GameChart({ games }: { games: Game[] }) {
  const data = games.map((g) => ({ ...g, x: `W${g.week} ${g.home ? "" : "@"}${g.opponent}` }));
  const last = data.length - 1;
  // Direct labels at the right end of each line (Recharts wants an element, never null).
  const endLabel = (name: string) => (props: { x?: number; y?: number; index?: number }) => (
    <text x={(props.x ?? 0) + 8} y={(props.y ?? 0) + 4} fontSize={11} fill="var(--ink-2)">
      {props.index === last ? name : ""}
    </text>
  );
  return (
    <>
      <div className="mb-1 flex flex-wrap gap-4 text-xs" style={{ color: "var(--ink-2)" }}>
        <span className="flex items-center gap-1.5">
          <svg width="20" height="8" aria-hidden><line x1="0" y1="4" x2="20" y2="4" style={{ stroke: "var(--chart-team)", strokeWidth: 2 }} /></svg>
          Jaguars pass rate
        </span>
        <span className="flex items-center gap-1.5">
          <svg width="20" height="8" aria-hidden><line x1="0" y1="4" x2="20" y2="4" strokeDasharray="4 3" style={{ stroke: "var(--chart-league)", strokeWidth: 2 }} /></svg>
          League expectation for the same snaps
        </span>
      </div>
      <div className="h-56 w-full">
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 8, right: 70, bottom: 4, left: 4 }}>
            <CartesianGrid vertical={false} stroke="var(--hairline)" />
            <XAxis dataKey="x" {...AXIS} tickLine={false} interval="preserveStartEnd" />
            <YAxis domain={[0.2, 0.9]} ticks={[0.2, 0.4, 0.6, 0.8]} tickFormatter={pct} width={36} {...AXIS} tickLine={false} />
            <Tooltip {...TIP_STYLE} formatter={(v: number, name: string) => [pct(v), name]}
                     labelFormatter={(_: string, p) => {
                       const g = p?.[0]?.payload as Game | undefined;
                       return g ? `Week ${g.week} ${g.home ? "vs" : "at"} ${g.opponent} · ${g.snaps} neutral snaps` : "";
                     }} />
            <Line name="League expects" dataKey="expected" type="linear" strokeWidth={2} strokeDasharray="4 3"
                  stroke="var(--chart-league)" dot={false} isAnimationActive={false} label={endLabel("League")} />
            <Line name="Jaguars" dataKey="pass_rate" type="linear" strokeWidth={2} stroke="var(--chart-team)"
                  dot={{ r: 4, fill: "var(--chart-team)", stroke: "var(--surface)", strokeWidth: 2 }}
                  activeDot={{ r: 6 }} isAnimationActive={false} label={endLabel("Jaguars")} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </>
  );
}
