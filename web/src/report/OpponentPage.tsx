import { Term } from "../glossary";
import { epa, pct, rankWord, rate, shortDate } from "../data";
import type { OpponentReport } from "../types/opponent";
import { Section, Stat, useHoverTip } from "./parts";

type Split = OpponentReport["by_down"][number];

/** Below this many dropbacks (or runs), a slice's figure is shown but greyed: too thin to lean on. */
export const THIN_SLICE = 10;

const muted = { color: "var(--muted)" };

/** "+0.29 +0.05": the opponent's figure, then the league's in muted ink. */
function Pair({ value, league, n, fmt }: {
  value: number | null; league: number | null; n: number; fmt: (x: number | null) => string;
}) {
  const thin = n < THIN_SLICE;
  return (
    <td className="r" style={thin ? muted : undefined} title={thin ? `Only ${n} plays: too few to lean on` : undefined}>
      <span className={thin ? "" : "font-semibold"}>{fmt(value)}</span>
      <span className="ml-1 text-[10px]" style={muted}>{fmt(league)}</span>
    </td>
  );
}

function SplitTable({ rows, first, jaguars }: { rows: Split[]; first: string; jaguars?: boolean }) {
  return (
    <div className="overflow-x-auto">
      <table className="data min-w-[560px]">
        <thead>
          <tr>
            <th scope="col">{first}</th>
            {jaguars && <th scope="col" className="r">JAX ran it</th>}
            <th scope="col" className="r">Snaps</th>
            <th scope="col" className="r">Blitz</th>
            <th scope="col" className="r">Light box</th>
            <th scope="col" className="r">EPA / dropback</th>
            <th scope="col" className="r">EPA / run</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.label}>
              <th scope="row" className="font-semibold">
                {r.jax_tell && (
                  <span className="mr-1 rounded px-1 text-[10px] font-semibold"
                        style={{ background: "var(--accent)", color: "#fff" }}>Tell</span>
                )}
                {r.label}
              </th>
              {jaguars && <td className="r">{r.jax_snaps}</td>}
              <td className="r">{r.snaps}</td>
              <Pair value={r.blitz_rate} league={r.league_blitz_rate} n={r.dropbacks} fmt={rate} />
              <Pair value={r.light_box_rate} league={r.league_light_box_rate} n={r.snaps} fmt={rate} />
              <Pair value={r.epa_pass} league={r.league_epa_pass} n={r.dropbacks} fmt={epa} />
              <Pair value={r.epa_rush} league={r.league_epa_rush} n={r.snaps - r.dropbacks} fmt={epa} />
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-1 text-[10px]" style={muted}>
        Each cell: this defense, then the league in grey. Greyed figures rest on fewer than {THIN_SLICE} plays.
      </p>
    </div>
  );
}

/** The strip's scale: at least -0.4 to +0.6, widened to the next 0.2 so no mark is ever clipped. */
export function stripDomain(values: number[]): [number, number] {
  const lo = Math.min(-0.4, ...values.map((v) => Math.floor(v * 5) / 5));
  const hi = Math.max(0.6, ...values.map((v) => Math.ceil(v * 5) / 5));
  return [lo, hi];
}

/** Dropback EPA allowed by look: this defense's dot against the league's tick, on one scale. */
export function LookStrip({ rows }: { rows: Split[] }) {
  const { ref, show, hide, layer } = useHoverTip();
  const shown = rows.filter((r) => r.epa_pass !== null && r.league_epa_pass !== null);
  const [lo, hi] = stripDomain(shown.flatMap((r) => [r.epa_pass!, r.league_epa_pass!]));
  const xOf = (v: number) => ((v - lo) / (hi - lo)) * 200;
  return (
    <div ref={ref} className="relative mt-3">
      <div className="mb-1 flex flex-wrap gap-4 text-xs" style={{ color: "var(--ink-2)" }}>
        <span className="flex items-center gap-1.5">
          <svg width="10" height="10" aria-hidden><circle cx="5" cy="5" r="4" style={{ fill: "var(--chart-team)" }} /></svg>
          EPA allowed per dropback (hollow: under {THIN_SLICE} dropbacks)
        </span>
        <span className="flex items-center gap-1.5">
          <svg width="10" height="14" aria-hidden>
            <line x1="5" y1="0" x2="5" y2="14" strokeDasharray="3 2" style={{ stroke: "var(--ink-2)", strokeWidth: 2 }} />
          </svg>
          League, same look
        </span>
      </div>
      <ul>
        {shown.map((r) => {
          const thin = r.dropbacks < THIN_SLICE;
          const detail = (
            <>
              <div className="font-semibold">{r.label}</div>
              <div>Allowed {epa(r.epa_pass)} per dropback on {r.dropbacks} dropbacks</div>
              <div>League allows {epa(r.league_epa_pass)} against this look</div>
              {thin && <div style={muted}>Fewer than {THIN_SLICE} dropbacks: too thin to lean on</div>}
            </>
          );
          return (
            <li key={r.label} className="keep grid grid-cols-[1fr_200px] items-center gap-3 py-0.5 text-xs">
              <span style={thin ? muted : undefined}>{r.label}</span>
              <svg viewBox="0 0 200 16" className="h-4 w-full" role="img" tabIndex={0}
                   aria-label={`${r.label}: allowed ${epa(r.epa_pass)} per dropback, league ${epa(r.league_epa_pass)}`}
                   onPointerEnter={(e) => show(e, detail)} onPointerMove={(e) => show(e, detail)}
                   onPointerLeave={hide} onFocus={(e) => show(e, detail)} onBlur={hide}>
                <line x1="0" x2="200" y1="8" y2="8" style={{ stroke: "var(--hairline)" }} />
                <line x1={xOf(0)} x2={xOf(0)} y1="3" y2="13" style={{ stroke: "var(--axis)" }} />
                <line x1={xOf(r.league_epa_pass!)} x2={xOf(r.league_epa_pass!)} y1="1" y2="15" strokeDasharray="3 2"
                      style={{ stroke: "var(--ink-2)", strokeWidth: 2 }} />
                <circle cx={xOf(r.epa_pass!)} cy="8" r="5"
                        style={thin
                          ? { fill: "var(--surface)", stroke: "var(--chart-team)", strokeWidth: 2 }
                          : { fill: "var(--chart-team)", stroke: "var(--surface)", strokeWidth: 2 }} />
              </svg>
            </li>
          );
        })}
      </ul>
      <div className="grid grid-cols-[1fr_200px] gap-3 text-[10px]" style={muted}>
        <span />
        <span className="flex justify-between"><span>{epa(lo)} stingy</span><span>{epa(hi)}</span></span>
      </div>
      {layer}
    </div>
  );
}

const TILE_ORDER = ["epa_pass", "epa_rush", "success_allowed", "blitz_rate", "light_box_rate", "heavy_box_vs_run"];

export function OpponentPage({ report }: { report: OpponentReport }) {
  const n = report.teams_in_league;
  const short = report.name.split(" ").slice(-1)[0];
  const fmt = (key: string, v: number | null) => (key.startsWith("epa") ? epa(v) : rate(v));
  const g = report.game;
  const cov = report.coverage;

  return (
    <article className="sheet mx-auto max-w-[8.5in] px-4 py-5 sm:px-6" style={{ background: "var(--surface)" }}>
      <header className="-mx-4 -mt-5 mb-4 px-4 py-3 sm:-mx-6 sm:px-6" style={{ background: "var(--band)", color: "var(--band-ink)" }}>
        <div className="text-xs uppercase tracking-wide opacity-80">
          Opponent report{g ? ` · Week ${g.week} · ${shortDate(g.gameday)} · ${g.jax_home ? "in Jacksonville" : "away"}` : ""}
        </div>
        <h1 className="text-xl font-bold leading-tight">How the {report.name} defend</h1>
        <div className="mt-0.5 text-xs opacity-80">
          Head coach {report.coach ?? "unknown"} · {report.snaps} charted snaps · Data through{" "}
          {shortDate(report.data_through)} · updated {shortDate(report.built_at)}
        </div>
      </header>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {TILE_ORDER.map((key) => {
          const t = report.tiles.find((x) => x.key === key);
          if (!t) return null;
          return <Stat key={key} value={fmt(key, t.value)} label={t.label}
                       sub={`${rankWord(t.rank ?? null, n, t.good)} of ${n} · league ${fmt(key, t.league)}`} />;
        })}
      </div>

      <Section title="By down" note="What they do on each down and distance this season, against the league on the same downs.">
        <SplitTable rows={report.by_down} first="Down" />
      </Section>

      <Section title="Against the Jaguars' looks"
               note={<>The six looks the Jaguars run most, and how the {short} have defended each one against every
                 offense this season. <strong>Tell</strong> marks the look in the Jaguars' clear tell (see Self-scout).</>}>
        <SplitTable rows={report.vs_jaguars_looks} first="Jaguars look" jaguars />
        <LookStrip rows={report.vs_jaguars_looks} />
      </Section>

      <div className="page-break" />

      <Section title={report.meetings.length ? "Earlier this season" : "Earlier this season: no meeting yet"}>
        {report.meetings.map((m) => (
          <div key={m.week} className="keep rounded p-3 text-sm" style={{ border: "1px solid var(--hairline)" }}>
            <div className="font-semibold">
              Week {m.week}, {shortDate(m.gameday)}: Jaguars {m.jax_score}, {short} {m.opp_score}
            </div>
            <div className="mt-1 text-xs" style={{ color: "var(--ink-2)" }}>
              Jaguars offense: {m.jax_plays} charted plays, {pct(m.jax_pass_rate)} dropbacks, {epa(m.jax_epa_play)} EPA
              per play. The {short} blitzed on {rate(m.blitz_rate)} of dropbacks and showed a light box on{" "}
              {rate(m.light_box_rate)} of snaps.
            </div>
          </div>
        ))}
      </Section>

      {cov && (
        <Section title={`Coverage: ${cov.season} season (last published)`}
                 note={`Coverage is published after the season, so ${report.season} isn't available yet. ${cov.dropbacks} charted dropbacks.`}>
          {report.coach_changed && (
            <p className="keep mb-2 rounded px-3 py-2 text-xs" style={{ background: "var(--notice)", color: "var(--notice-ink)" }}>
              <strong>Staff change:</strong> {cov.season} was {report.coach_last_season}'s staff; {report.season} is{" "}
              {report.coach}'s. Treat these shells as background, not this week's plan.
            </p>
          )}
          <p className="mb-2 text-sm">
            Man coverage on <strong>{pct(cov.man_rate)}</strong> of dropbacks (league {pct(cov.league_man_rate)}).
          </p>
          <table className="data max-w-md">
            <thead>
              <tr><th scope="col">Shell</th><th scope="col" className="r">{short}</th><th scope="col" className="r">League</th></tr>
            </thead>
            <tbody>
              {cov.shells.map((s) => (
                <tr key={s.shell}>
                  <td>{s.shell}</td>
                  <td className="r font-semibold">{pct(s.share)}</td>
                  <td className="r" style={muted}>{pct(s.league_share)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
      )}

      <Section title="Definitions">
        <ul className="list-disc space-y-1 pl-5 text-xs" style={{ color: "var(--ink-2)" }}>
          <li>Regular-season designed runs and dropbacks that FTN charted. <Term id="epa">EPA</Term> is the offense's expected points added, so
            higher is worse for the defense; "best" and "worst" ranks are from the defense's side.</li>
          <li><Term id="success">Success rate</Term> allowed: the share of plays against this defense that gained positive EPA, i.e. left the
            offense better placed to score than before the snap.</li>
          <li><Term id="blitz">Blitz</Term>: five or more pass rushers on a dropback. <Term id="box">Light box</Term>: six or
            fewer defenders in the box; heavy: eight or more.</li>
          <li>A <Term id="look">look</Term> is what the offense shows before the snap: QB alignment, number of backs, and motion.</li>
          <li>Each term is explained in full, with an example, under Key terms on the Method page.</li>
        </ul>
      </Section>

      <footer className="mt-6 border-t pt-2 text-[10px]" style={{ borderColor: "var(--hairline)", color: "var(--muted)" }}>
        Independent student project, not affiliated with or endorsed by the Jacksonville Jaguars, the {report.name} or
        the NFL. Data: nflverse (CC-BY 4.0) and FTN Data.
      </footer>
    </article>
  );
}
