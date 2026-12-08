import type { DataIndex } from "./types/index";

/* The deployed site is static: `jax export static` writes every page under public/data,
   and the app reads those files. Nothing is computed per request. */

export type Page = "self-scout" | "opponent" | "decisions" | "method";

export function dataUrl(page: Page, season: number, team?: string): string {
  if (page === "method") return "/data/method.json"; // not tied to a season
  return page === "opponent" ? `/data/${season}/opponent/${team}.json` : `/data/${season}/${page}.json`;
}

export async function getJson<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return (await r.json()) as T;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** `"2026-11-22"` -> `"Nov 22"`, read as a calendar date (no timezone shift). */
export function shortDate(iso: string): string {
  const [, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${MONTHS[m - 1]} ${d}`;
}

/** "Data through Nov 22 · updated Nov 24": on every sheet, so a stale night shows. */
export function freshnessText(index: DataIndex): string {
  return `Data through ${shortDate(index.data_through)} · updated ${shortDate(index.built_at)}`;
}

export const pct = (x: number) => `${Math.round(x * 100)}%`;

/** Rank 1 = easiest offense to read: `(3, 32)` -> "3rd-easiest", `(28, 32)` -> "5th-hardest". */
export function readability(rank: number, teams: number): string {
  return rank <= teams / 2 ? `${ordinal(rank)}-easiest` : `${ordinal(teams - rank + 1)}-hardest`;
}

export function ordinal(n: number): string {
  const tail = n % 100 >= 11 && n % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" } as Record<number, string>)[n % 10] ?? "th";
  return `${n}${tail}`;
}

/** EPA reads with a sign: "+0.23", "−0.05" (a true minus), "—" when there is no figure. */
export function epa(x: number | null | undefined): string {
  if (x === null || x === undefined) return "—";
  const v = Math.round(x * 100) / 100;
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}`;
}

/** A rate or "—" when the slice had no snaps of that kind. */
export const rate = (x: number | null | undefined) => (x === null || x === undefined ? "—" : pct(x));

/**
 * A defensive rank in words. For "low" metrics (EPA, success allowed) rank 1 is the stingiest:
 * (31, 32) -> "2nd-worst". For style metrics rank 1 is simply the most: (9, 32) -> "9th-most".
 */
export function rankWord(rank: number | null, teams: number, good: string): string {
  if (rank === null) return "no rank";
  const [top, bottom] = good === "low" ? ["best", "worst"] : ["most", "least"];
  const word = (n: number, w: string) => (n === 1 ? w : `${ordinal(n)}-${w}`);
  return rank <= teams / 2 ? word(rank, top) : word(teams - rank + 1, bottom);
}
