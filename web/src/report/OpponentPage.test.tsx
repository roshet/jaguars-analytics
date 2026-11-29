import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { OpponentReport } from "../types/opponent";
import { OpponentPage, stripDomain } from "./OpponentPage";

const split = (label: string, over: Partial<OpponentReport["by_down"][number]> = {}) => ({
  label, snaps: 100, dropbacks: 60, blitz_rate: 0.26, league_blitz_rate: 0.31, box: 6.3, league_box: 6.4,
  light_box_rate: 0.61, league_light_box_rate: 0.58, epa_pass: 0.23, league_epa_pass: 0.04,
  epa_rush: -0.02, league_epa_rush: -0.03, jax_snaps: null, jax_tell: false, ...over,
});

const report: OpponentReport = {
  team: "TEN", name: "Tennessee Titans", season: 2026, built_at: "2026-11-29T12:00:00Z", data_through: "2026-11-26",
  game: { week: 12, gameday: "2026-11-29", jax_home: true }, coach: "Robert Saleh", coach_last_season: "Brian Callahan",
  coach_changed: true, snaps: 655, teams_in_league: 32,
  tiles: [{ key: "epa_pass", label: "EPA allowed per dropback", value: 0.233, league: 0.042, rank: 31, good: "low" }],
  by_down: [split("1st & 10"), split("4th & long", { snaps: 2, dropbacks: 1 })],
  vs_jaguars_looks: [split("Shotgun, 1 back, no motion", { jax_snaps: 113, jax_tell: true })],
  meetings: [{ week: 10, gameday: "2026-11-15", jax_score: 40, opp_score: 23, jax_plays: 71, jax_pass_rate: 0.52,
               jax_epa_play: 0.21, blitz_rate: 0.19, light_box_rate: 0.68 }],
  coverage: { season: 2025, coach: "Brian Callahan", dropbacks: 595, man_rate: 0.27, league_man_rate: 0.31,
              shells: [{ shell: "Cover 2", share: 0.29, league_share: 0.23 }] },
};

describe("OpponentPage", () => {
  it("says whose game, how fresh, and where the defense ranks", () => {
    render(<OpponentPage report={report} />);
    expect(screen.getByText(/Week 12 · Nov 29 · in Jacksonville/)).toBeTruthy();
    expect(screen.getByText(/Data through Nov 26 · updated Nov 29/)).toBeTruthy();
    expect(screen.getByText("2nd-worst of 32 · league +0.04")).toBeTruthy();
  });

  it("warns when the coverage comes from a different staff", () => {
    render(<OpponentPage report={report} />);
    expect(screen.getByText(/2025 was Brian Callahan's staff; 2026 is Robert Saleh's/)).toBeTruthy();
    expect(screen.getByText(/Jaguars 40, Titans 23/)).toBeTruthy();
  });

  it("greys thin slices and marks the Jaguars' tell look", () => {
    const { container } = render(<OpponentPage report={report} />);
    const thinRow = [...container.querySelectorAll("tr")].find((tr) => tr.textContent?.startsWith("4th & long"))!;
    expect(thinRow.querySelector("td[title]")?.getAttribute("title")).toMatch(/Only 1 plays/);
    const tellRow = [...container.querySelectorAll("tr")].find((tr) => tr.textContent?.includes("Shotgun, 1 back, no motion"))!;
    expect(tellRow.textContent).toMatch(/^Tell/);
  });

  it("widens the strip so no dot is clipped", () => {
    expect(stripDomain([0.1, -0.2])).toEqual([-0.4, 0.6]);
    const [lo, hi] = stripDomain([0.92, -0.55]);
    expect(lo).toBeCloseTo(-0.6);
    expect(hi).toBeCloseTo(1.0);
  });
});
