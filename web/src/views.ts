export type View = "self-scout" | "opponent" | "decisions" | "method" | "one-pager";

export const VIEWS: { id: View; label: string }[] = [
  { id: "self-scout", label: "Self-scout" },
  { id: "opponent", label: "Opponent report" },
  { id: "decisions", label: "Game management" },
  { id: "method", label: "Method" },
];

/** Reachable by link but not in the menu: the one-page sample report, made to be printed. */
export const HIDDEN_VIEWS: { id: View; label: string }[] = [{ id: "one-pager", label: "Sample report" }];

export const viewLabel = (view: View) => [...VIEWS, ...HIDDEN_VIEWS].find((v) => v.id === view)!.label;

/** `?view=` picks the page; anything unknown falls back to the self-scout. */
export function viewFromSearch(search: string): View {
  const asked = new URLSearchParams(search).get("view");
  return [...VIEWS, ...HIDDEN_VIEWS].find((v) => v.id === asked)?.id ?? "self-scout";
}

/** The URL for a view, keeping every other query parameter (team, season). */
export function urlForView(href: string, view: View): string {
  const url = new URL(href);
  if (view === "self-scout") url.searchParams.delete("view");
  else url.searchParams.set("view", view);
  return url.pathname + url.search;
}
