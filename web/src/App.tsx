import { useEffect, useState } from "react";
import { type View, VIEWS, urlForView, viewFromSearch } from "./views";

export function App() {
  const [view, setView] = useState<View>(() => viewFromSearch(window.location.search));

  useEffect(() => {
    window.history.replaceState(null, "", urlForView(window.location.href, view));
    document.title = `${VIEWS.find((v) => v.id === view)!.label} · Jaguars`;
  }, [view]);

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
      <main className="sheet mx-auto max-w-[8.5in] px-4 py-6" style={{ background: "var(--surface)" }}>
        <h1 className="text-xl font-bold">{VIEWS.find((v) => v.id === view)!.label}</h1>
        <p className="mt-2 text-sm" style={{ color: "var(--ink-2)" }}>
          Coming soon: this page is built in a later milestone.
        </p>
      </main>
      <footer className="mx-auto mt-3 max-w-[8.5in] px-4 text-xs" style={{ color: "var(--muted)" }}>
        Independent student project, not affiliated with the Jacksonville Jaguars or the NFL.
        Data: nflverse (CC-BY 4.0) and FTN Data.
      </footer>
    </div>
  );
}
