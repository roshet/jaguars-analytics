import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { SelfScoutReport } from "../types/self-scout";
import { THIN, heatStyle } from "./charts";
import { SelfScoutPage } from "./SelfScoutPage";

const tell = (over: Partial<SelfScoutReport["tells"][number]>) => ({
  down_group: "1st & 10", look: "Shotgun, 1 back, no motion", snaps: 25, passes: 22, observed: 0.88,
  estimate: 0.75, low: 0.67, high: 0.83, expected: 0.6, departs: true, p_chance: 0.0034, p_adjusted: 0.0275,
  status: "tell" as const, lean: "pass",
  sentence: "1st & 10, shotgun, 1 back, no motion: 88% pass on 25 snaps (league expects 60%).", ...over,
});

const report: SelfScoutReport = {
  team: "JAX", season: 2026, built_at: "2026-11-26T12:00:00Z", data_through: "2026-11-22", games: 10,
  snaps: 600, neutral_snaps: 462, buckets_tested: 8, teams_in_league: 32, league_median_accuracy: 0.776, k: 5,
  readability: [
    { season: 2025, snaps: 1000, pass_rate: 0.6, rank_league: 13, rank_film: 11, accuracy_league: 0.75, film_gain: 0.004 },
    { season: 2026, snaps: 600, pass_rate: 0.57, rank_league: 28, rank_film: 28, accuracy_league: 0.77, film_gain: 0.002 },
  ],
  tells: [
    tell({}),
    tell({ down_group: "2nd & long", sentence: "Maybe a lean.", p_chance: 0.08, p_adjusted: 0.59, status: "watch" }),
    tell({ down_group: "3rd & long", sentence: "3rd & long habit.", departs: false, status: "none" }),
  ],
  looks: ["Shotgun, 1 back, no motion"],
  down_groups: ["1st & 10", "3rd & long"],
  heatmap: [
    { down_group: "1st & 10", look: "Shotgun, 1 back, no motion", snaps: 25, observed: 0.88, expected: 0.6, estimate: 0.75 },
    { down_group: "3rd & long", look: "Shotgun, 1 back, no motion", snaps: THIN - 1, observed: 1, expected: 0.9, estimate: 0.92 },
  ],
  by_game: [{ week: 1, gameday: "2026-09-13", opponent: "CLE", home: true, snaps: 30, pass_rate: 0.57, expected: 0.5, accuracy_league: 0.8 }],
};

describe("SelfScoutPage", () => {
  it("leads with readability and marks only real tells", () => {
    render(<SelfScoutPage report={report} />);
    expect(screen.getByText("5th-hardest")).toBeTruthy();
    expect(screen.getByText("was 13th-easiest in 2025")).toBeTruthy();
    expect(screen.getByText("league average 78%")).toBeTruthy();
    const items = screen.getAllByRole("listitem");
    expect(items.filter((li) => li.textContent?.startsWith("Tell"))).toHaveLength(1);
    expect(items.filter((li) => li.textContent?.startsWith("Watch"))).toHaveLength(1);
    expect(screen.getByText("+ 1 to watch · checked against chance")).toBeTruthy();
    expect(screen.getByText("3rd & long habit.")).toBeTruthy();
  });

  it("leaves thin heatmap cells untinted", () => {
    const { container } = render(<SelfScoutPage report={report} />);
    const cells = [...container.querySelectorAll("td.heat")];
    expect(cells).toHaveLength(2);
    expect(cells.filter((c) => c.classList.contains("thin"))).toHaveLength(1);
    expect(cells[0].textContent).toBe("88%25 playsleague 60%");
  });

  it("tints by the shrunk estimate, toward pass or run", () => {
    const cell = report.heatmap[0];
    expect(heatStyle(cell)).toMatchObject({ "--heat-pole": "var(--div-pass)", "--heat-amt": "75%" });
    expect(heatStyle({ ...cell, estimate: 0.3 })).toMatchObject({ "--heat-pole": "var(--div-run)", "--heat-amt": "100%" });
  });
});
