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
