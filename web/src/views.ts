export type View = "self-scout" | "opponent" | "decisions" | "method";

export const VIEWS: { id: View; label: string }[] = [
  { id: "self-scout", label: "Self-scout" },
  { id: "opponent", label: "Opponent report" },
  { id: "decisions", label: "Game management" },
  { id: "method", label: "Method" },
];

/** `?view=` picks the page; anything unknown falls back to the self-scout. */
export function viewFromSearch(search: string): View {
  const asked = new URLSearchParams(search).get("view");
  return VIEWS.find((v) => v.id === asked)?.id ?? "self-scout";
}

/** The URL for a view, keeping every other query parameter (team, season). */
export function urlForView(href: string, view: View): string {
  const url = new URL(href);
  if (view === "self-scout") url.searchParams.delete("view");
  else url.searchParams.set("view", view);
  return url.pathname + url.search;
}
