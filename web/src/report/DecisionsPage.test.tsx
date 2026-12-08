import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { DecisionReport } from "../types/decisions";
import { DecisionsPage, fewest, games, pts, score, total } from "./DecisionsPage";

const call = (over: Partial<DecisionReport["all"][number]> = {}) => ({
  week: 6, opponent: "HOU", qtr: 4, clock: "2:00", margin: -3, down: 4, ydstogo: 4, yardline_100: 42, field: "opp 42",
  choice: "fg" as const, best: "go" as const, wp_go: 0.4448, wp_fg: 0.2892, wp_punt: 0.189, p_convert: 0.546,
  p_make: 0.551, cost: 0.156, edge: 0.156, verdict: "disagree" as const,
  description: "(2:00) 39-C.Little 60 yard field goal is GOOD", ...over,
});

const report: DecisionReport = {
  team: "JAX", season: 2026, built_at: "2026-11-29T12:00:00Z", data_through: "2026-11-22", close_call: 0.01,
  decisions: 3, agree: 1, close: 1, against: 1, cost: 0.43, go_rate_when_go: 0.357, league_go_rate_when_go: 0.38,
  rank_cost: 10, rank_go_rate: 17, teams_in_league: 32,
  by_game: [{ week: 6, gameday: "2026-10-18", opponent: "HOU", decisions: 4, against: 1, cost: 0.193 }],
  biggest: [call()],
  all: [call(), call({ week: 1, opponent: "CLE", choice: "punt", best: "punt", cost: 0, verdict: "agree", wp_fg: null })],
  league: [
    { team: "JAX", decisions: 63, cost: 0.43, go_rate_when_go: 0.357, rank_cost: 10 },
    { team: "TEN", decisions: 70, cost: 0.6, go_rate_when_go: 0.3, rank_cost: 20 },
  ],
};

describe("DecisionsPage", () => {
  it("leads with the season's cost and rank", () => {
    render(<DecisionsPage report={report} />);
    expect(screen.getByText("43")).toBeTruthy();
    expect(screen.getByText("points of win chance lost on 4th downs")).toBeTruthy();
    expect(screen.getByText(/about 0.4 games · 10th-fewest of 32 · league/)).toBeTruthy();
    expect(screen.getByText("of 3 · 1 more were toss-ups")).toBeTruthy();
  });

  it("explains the costliest call against what actually happened", () => {
    render(<DecisionsPage report={report} />);
    expect(screen.getByText(/Week 6 vs HOU · Q4 2:00 · Down 3 · 4th & 4 at opp 42/)).toBeTruthy();
    expect(screen.getByText((_, el) => el?.tagName === "P" && /chose to kick a field goal; the model preferred to go for it,\s*costing 15.6 points/.test(el.textContent ?? ""))).toBeTruthy();
    expect(screen.getByText(/60 yard field goal is GOOD/)).toBeTruthy();
  });

  it("explains the unit on this season's own costliest call", () => {
    render(<DecisionsPage report={report} />);
    const box = screen.getByText("How to read the numbers.").parentElement!.textContent!;
    expect(box).toMatch(/In Week 6 vs HOU, go for it gave a 44.5% chance and field goal 28.9%/);
    expect(box).toMatch(/lost 15.6 points of win chance/);
    expect(box).toMatch(/every 100 points is about one game, so 43 points is about 0.4 games/);
  });

  it("formats scores and points", () => {
    expect([score(-3), score(7), score(0)]).toEqual(["Down 3", "Up 7", "Tied"]);
    expect([pts(0.004), total(0.4307), games(0.4307)]).toEqual(["0.4", "43", "about 0.4 games"]);
    expect([fewest(1, 32), fewest(10, 32), fewest(30, 32)]).toEqual(["1st-fewest", "10th-fewest", "3rd-most"]);
  });
});
