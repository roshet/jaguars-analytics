import { type ReactNode, useCallback, useRef, useState } from "react";

/* Shared page pieces: section frame, stat tile, and a hover tooltip for hand-drawn marks
   (Recharts charts use Recharts' own tooltip). */

/** A titled block. Printed, it never splits across a page unless ``split`` (long reading sections). */
export function Section({ title, note, children, split }: {
  title: string; note?: ReactNode; children: ReactNode; split?: boolean;
}) {
  return (
    <section className={split ? "split mt-6" : "mt-6"}>
      <h2 className="text-base font-bold">{title}</h2>
      {note && <p className="mt-0.5 text-xs" style={{ color: "var(--ink-2)" }}>{note}</p>}
      <div className="mt-2">{children}</div>
    </section>
  );
}

export function Stat({ value, label, sub, title }: { value: string; label: string; sub?: string; title?: string }) {
  return (
    <div className="keep rounded p-3" style={{ border: "1px solid var(--hairline)" }} title={title}>
      <div className="num text-2xl font-bold leading-none">{value}</div>
      <div className="mt-1 text-xs font-semibold">{label}</div>
      {sub && <div className="mt-0.5 text-xs" style={{ color: "var(--muted)" }}>{sub}</div>}
    </div>
  );
}

interface Tip {
  x: number;
  y: number;
  content: ReactNode;
}

/** A tooltip for marks inside `ref`'s element: `show` on pointer enter/move, `hide` on leave. */
export function useHoverTip() {
  const ref = useRef<HTMLDivElement>(null);
  const [tip, setTip] = useState<Tip | null>(null);
  const show = useCallback((e: React.PointerEvent | React.FocusEvent, content: ReactNode) => {
    const box = ref.current?.getBoundingClientRect();
    if (!box) return;
    const target = (e.currentTarget as Element).getBoundingClientRect();
    const x = "clientX" in e ? e.clientX : target.left + target.width / 2;
    const y = "clientY" in e ? e.clientY : target.top;
    setTip({ x: x - box.left, y: y - box.top, content });
  }, []);
  const hide = useCallback(() => setTip(null), []);
  const layer = tip && (
    <div role="tooltip" className="no-print pointer-events-none absolute z-10 rounded px-2 py-1 text-xs shadow"
         style={{
           left: tip.x, top: tip.y, transform: "translate(-50%, calc(-100% - 10px))",
           background: "var(--surface)", color: "var(--ink)", border: "1px solid var(--axis)",
           maxWidth: 260, whiteSpace: "normal",
         }}>
      {tip.content}
    </div>
  );
  return { ref, show, hide, layer };
}

const CC_BY = "https://creativecommons.org/licenses/by/4.0/";
const CC_BY_SA = "https://creativecommons.org/licenses/by-sa/4.0/";
export const REPO = "https://github.com/roshet/jaguars-analytics";

/**
 * The credit every page ends with, worded to the data licenses: nflverse play-by-play and
 * participation are CC BY 4.0; FTN charting is CC BY-SA 4.0 and asks for "FTN Data via
 * nflverse". Share-alike covers what's built from it, so the site's statistics are CC BY-SA too.
 */
export function Credit({ alsoNot }: { alsoNot?: string }) {
  const link = { color: "inherit", textDecoration: "underline" };
  return (
    <footer className="mt-6 border-t pt-2 text-[10px]" style={{ borderColor: "var(--hairline)", color: "var(--muted)" }}>
      Independent student project, not affiliated with or endorsed by the Jacksonville Jaguars,{" "}
      {alsoNot ? `the ${alsoNot}, ` : ""}or the NFL. Play-by-play and participation data:{" "}
      <a href="https://github.com/nflverse/nflverse-data" style={link}>nflverse</a>, licensed{" "}
      <a href={CC_BY} style={link}>CC BY 4.0</a>. Charting data: FTN Data via nflverse, licensed{" "}
      <a href={CC_BY_SA} style={link}>CC BY-SA 4.0</a>. The statistics on this site are derived from these sources (counted,
      modelled and summarised) and are shared under <a href={CC_BY_SA} style={link}>CC BY-SA 4.0</a>. Source code:{" "}
      <a href={REPO} style={link}>github.com/roshet/jaguars-analytics</a> (MIT).
    </footer>
  );
}
