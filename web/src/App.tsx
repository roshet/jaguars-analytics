import { useEffect, useState } from "react";
import { dataUrl, freshnessText, getJson } from "./data";
import { DecisionsPage } from "./report/DecisionsPage";
import { MethodPage } from "./report/MethodPage";
import { OnePager } from "./report/OnePager";
import { OpponentPage } from "./report/OpponentPage";
import { SelfScoutPage } from "./report/SelfScoutPage";
import type { DecisionReport } from "./types/decisions";
import type { DataIndex } from "./types/index";
import type { MethodReport } from "./types/method";
import type { OpponentReport } from "./types/opponent";
import type { SelfScoutReport } from "./types/self-scout";
import { type View, VIEWS, urlForView, viewFromSearch, viewLabel } from "./views";

/** `?team=TEN` picks the opponent; absent, the next one on the schedule (kept out of the URL). */
const teamFromSearch = () => new URLSearchParams(window.location.search).get("team")?.toUpperCase() ?? null;

export function App() {
  const [view, setView] = useState<View>(() => viewFromSearch(window.location.search));
  const [index, setIndex] = useState<DataIndex | null>(null);
  const [selfScout, setSelfScout] = useState<SelfScoutReport | null>(null);
  const [picked, setPicked] = useState<string | null>(teamFromSearch);
  const [opponent, setOpponent] = useState<OpponentReport | null>(null);
  const [decisions, setDecisions] = useState<DecisionReport | null>(null);
  const [method, setMethod] = useState<MethodReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  const team = picked ?? index?.next_opponent?.team ?? index?.opponents[0]?.team ?? null;

  useEffect(() => {
    getJson<DataIndex>("/data/index.json")
      .then((data) => {
        setIndex(data);
        document.documentElement.style.setProperty("--print-freshness", JSON.stringify(freshnessText(data)));
        document.documentElement.style.setProperty("--print-team", JSON.stringify(data.team));
        return getJson<SelfScoutReport>(dataUrl("self-scout", data.current_season));
      })
      .then(setSelfScout)
      .catch((e: Error) => setError(`${e.message}. Has the data been exported (jax export static)?`));
  }, []);

  useEffect(() => {
    if (view !== "opponent" || !index || !team) return;
    if (!index.opponents.some((o) => o.team === team)) {
      setError(`No opponent report for "${team}".`);
      return;
    }
    getJson<OpponentReport>(dataUrl("opponent", index.current_season, team))
      .then((data) => { setError(null); setOpponent(data); })
      .catch((e: Error) => setError(e.message));
  }, [view, index, team]);

  useEffect(() => {
    if (view !== "decisions" || !index || decisions) return;
    if (!index.pages.includes("decisions")) {
      setError("The game-management page hasn't been built yet (jax decisions build, then jax export static).");
      return;
    }
    getJson<DecisionReport>(dataUrl("decisions", index.current_season))
      .then((data) => { setError(null); setDecisions(data); })
      .catch((e: Error) => setError(e.message));
  }, [view, index, decisions]);

  useEffect(() => {
    if ((view !== "method" && view !== "one-pager") || !index || method) return;
    if (!index.pages.includes("method")) {
      setError("The methodology page hasn't been built yet (jax audit, then jax export static).");
      return;
    }
    getJson<MethodReport>(dataUrl("method", index.current_season))
      .then((data) => { setError(null); setMethod(data); })
      .catch((e: Error) => setError(e.message));
  }, [view, index, method]);

  useEffect(() => {
    const url = new URL(urlForView(window.location.href, view), window.location.href);
    if (view === "opponent" && picked) url.searchParams.set("team", picked);
    else url.searchParams.delete("team");
    // Keep the #fragment: a term link (?view=method#term-…) must survive until the Method page has loaded.
    window.history.replaceState(null, "", url.pathname + url.search + (view === "method" ? window.location.hash : ""));
    const label = viewLabel(view);
    document.title = view === "opponent" && opponent ? `${label}: ${opponent.name}` : `${label} · Jaguars`;
  }, [view, picked, opponent]);

  const freshness = index ? freshnessText(index) : undefined;
  const next = index?.next_opponent;

  return (
    <div className="min-h-screen py-4">
      <nav className="no-print mx-auto mb-3 flex max-w-[8.5in] flex-wrap items-center gap-2 px-4 text-sm">
        {VIEWS.map(({ id, label }) => (
          <button key={id} type="button" onClick={() => setView(id)} className="rounded px-3 py-1"
                  aria-pressed={view === id}
                  style={view === id
                    ? { background: "var(--accent)", color: "#fff" }
                    : { background: "var(--surface)", color: "var(--ink)", border: "1px solid var(--axis)" }}>
            {label}
          </button>
        ))}
        <button type="button" onClick={() => window.print()} className="ml-auto rounded px-3 py-1 font-semibold"
                style={{ background: "var(--band)", color: "var(--band-ink)" }}>Print</button>
      </nav>
      {view === "opponent" && index && (
        <div className="no-print mx-auto mb-3 flex max-w-[8.5in] flex-wrap items-center gap-2 px-4 text-sm">
          <label htmlFor="team" className="font-semibold">Opponent</label>
          <select id="team" className="rounded border px-2 py-1"
                  style={{ background: "var(--surface)", borderColor: "var(--axis)", color: "var(--ink)" }}
                  value={team ?? ""} onChange={(e) => setPicked(e.target.value)}>
            {index.opponents.map((o) => (
              <option key={o.team} value={o.team}>
                {o.name}{next?.team === o.team ? ` (next: week ${next.week})` : ""}
              </option>
            ))}
          </select>
        </div>
      )}
      {error && <p className="no-print mx-auto max-w-[8.5in] px-4 text-sm" style={{ color: "var(--accent)" }}>{error}</p>}
      {view === "self-scout" && selfScout && <SelfScoutPage report={selfScout} freshness={freshness} />}
      {view === "opponent" && opponent && opponent.team === team && <OpponentPage report={opponent} />}
      {view === "decisions" && decisions && <DecisionsPage report={decisions} />}
      {view === "method" && method && <MethodPage report={method} />}
      {view === "one-pager" && selfScout && method && <OnePager report={selfScout} method={method} />}
    </div>
  );
}
