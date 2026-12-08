import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { MethodReport } from "../types/method";
import { MethodPage } from "./MethodPage";

const score = (name: string, accuracy: number, log_loss: number) => ({ name, accuracy, log_loss, brier: 0.16 });
const bins = [{ predicted: 0.05, observed: 0.06, n: 20000 }, { predicted: 0.95, observed: 0.94, n: 30000 }];

const report: MethodReport = {
  built_at: "2026-12-08T12:00:00Z",
  coverage: [
    { season: 2025, games: 285, plays: 48771, ftn_charted: 47316, participation: 45184 },
    { season: 2026, games: 272, plays: 33605, ftn_charted: 32623, participation: 0 },
  ],
  audit: [
    { name: "final_scores_match", title: "Play-by-play adds up to the final score", severity: "error", status: "ok", summary: "none off", why: "scores must add up" },
    { name: "participation_published", title: "Personnel and coverage published", severity: "warn", status: "warn", summary: "not published for 2026", why: "after the season" },
  ],
  predictability: {
    snaps: 157194, seasons: [2022, 2026], pass_rate: 0.6, k: 5,
    models: [score("Down & distance", 0.643, 0.591), score("nflverse xpass", 0.71, 0.531), score("Situation + look (league model)", 0.764, 0.478)],
    by_season: [{ season: 2026, baseline_accuracy: 0.64, league_accuracy: 0.765, league_log_loss: 0.47 }],
    calibration: bins,
    false_tells: { sims: 200, uncorrected: 0.54, corrected: 0.04 },
  },
  decisions: {
    plays: 230000, log_loss: 0.4753, log_loss_nflverse: 0.5022, calibration: bins,
    fg_make: { "40": 0.89, "50": 0.749 }, fourth_and_convert: { "1": 0.698 }, decisions: 18219,
    verdicts: { agree: 11185 }, league_go_rate_when_go: 0.366, close_call: 0.01, handover_seconds: [480, 120],
  },
};

describe("MethodPage", () => {
  it("leads with accuracy against nflverse's own model", () => {
    render(<MethodPage report={report} />);
    const tile = screen.getByText("of play calls predicted before the snap").parentElement!;
    expect(tile.textContent).toMatch(/^76%/);
    expect(screen.getByText("nflverse's expected-pass model: 71%")).toBeTruthy();
    expect(screen.getByText("1 of 2")).toBeTruthy();
  });

  it("shows each check's result in words, not colour alone", () => {
    render(<MethodPage report={report} />);
    expect(screen.getByText("✓ Pass")).toBeTruthy();
    expect(screen.getByText("! Known limit")).toBeTruthy();
    expect(screen.getAllByText("not published yet")).toHaveLength(1);
  });

  it("reports the false-tell simulation and the handover from the data", () => {
    render(<MethodPage report={report} />);
    const tells = screen.getByText(/The check on the check/).textContent!;
    expect(tells).toMatch(/replaying the Jaguars' season 200 times/);
    expect(tells).toMatch(/54% of seasons showed at least one spot outside the 80% range, and 4% showed a Tell/);
    expect(screen.getByText(/between 8:00 and 2:00 left/)).toBeTruthy();
  });
});
