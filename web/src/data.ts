import type { DataIndex } from "./types/index";

/* The deployed site is static: `jax export static` writes every page under public/data,
   and the app reads those files. Nothing is computed per request. */

export type Page = "self-scout";

export function dataUrl(page: Page, season: number): string {
  return `/data/${season}/${page}.json`;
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
