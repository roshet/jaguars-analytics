import { useEffect, useState } from "react";
import { dataUrl, freshnessText, getJson } from "./data";
import { SelfScoutPage } from "./report/SelfScoutPage";
import type { DataIndex } from "./types/index";
import type { SelfScoutReport } from "./types/self-scout";
import { type View, VIEWS, urlForView, viewFromSearch } from "./views";

export function App() {
  const [view, setView] = useState<View>(() => viewFromSearch(window.location.search));
  const [index, setIndex] = useState<DataIndex | null>(null);
  const [selfScout, setSelfScout] = useState<SelfScoutReport | null>(null);
  const [error, setError] = useState<string | null>(null);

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
    window.history.replaceState(null, "", urlForView(window.location.href, view));
    document.title = `${VIEWS.find((v) => v.id === view)!.label} · Jaguars`;
  }, [view]);

  const freshness = index ? freshnessText(index) : undefined;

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
      {error && <p className="no-print mx-auto max-w-[8.5in] px-4 text-sm" style={{ color: "var(--accent)" }}>{error}</p>}
      {view === "self-scout" && selfScout && <SelfScoutPage report={selfScout} freshness={freshness} />}
      {view !== "self-scout" && (
        <main className="sheet mx-auto max-w-[8.5in] px-4 py-6" style={{ background: "var(--surface)" }}>
          <h1 className="text-xl font-bold">{VIEWS.find((v) => v.id === view)!.label}</h1>
          <p className="mt-2 text-sm" style={{ color: "var(--ink-2)" }}>Coming soon: this page is built in a later milestone.</p>
        </main>
      )}
    </div>
  );
}
