import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { MethodReport } from "../types/method";
import { GLOSSARY } from "../glossary";
import { MethodPage, afterKick, margin, spot } from "./MethodPage";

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
    example: {
      week: 6, opponent: "HOU", qtr: 4, clock: "2:00", margin: -3, ydstogo: 4, field: "opp 42", kick_yards: 59,
      choice: "fg", best: "go", cost: 0.1556, description: "(2:00) 39-C.Little 60 yard field goal is GOOD.",
      go: { chance: 0.5462, win_if_yes: 0.728, win_if_no: 0.1038, lands: null, total: 0.4448 },
      fg: { chance: 0.5507, win_if_yes: 0.4561, win_if_no: 0.0846, lands: null, total: 0.2892 },
      punt: { chance: null, win_if_yes: null, win_if_no: null, lands: "own 10", total: 0.1888 },
    },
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
    expect(screen.getByText(/has people chart every NFL snap by hand from video/)).toBeTruthy();
  });

  it("opens each technical section with a plain answer", () => {
    render(<MethodPage report={report} />);
    const answers = [...document.querySelectorAll("section > div > p.text-sm")].map((p) => p.textContent ?? "");
    expect(answers.some((a) => /calls it right 76% of the time, 5 points better than nflverse's public expected-pass model/.test(a))).toBe(true);
    expect(answers.some((a) => /no habits would still show a false tell in 54% of seasons without the test, and in 4% with it/.test(a))).toBe(true);
    expect(answers.some((a) => /By working out each option's chance to win the game, then comparing the option the\s+coach chose with the best one/.test(a))).toBe(true);
  });

  it("charts the approaches in plain words, with this site's bar marked", () => {
    render(<MethodPage report={report} />);
    expect(screen.getByText("How often each approach calls it right")).toBeTruthy();
    const chart = screen.getByText("How often each approach calls it right").closest("figure")!;
    const label = (t: string) => [...chart.querySelectorAll("div")].find((el) => el.textContent === t)!;
    expect(label("This site: the situation plus what the offense shows").className).toMatch(/font-semibold/);
    expect(label("Down and distance only").className).not.toMatch(/font-semibold/);
    expect(screen.getByText("With it (what this site does)")).toBeTruthy();
  });

  it("explains the method in the open, nothing collapsed, so it also prints", () => {
    const { container } = render(<MethodPage report={report} />);
    expect(container.querySelectorAll("details")).toHaveLength(0);
    expect(screen.getAllByText("How it's done")).toHaveLength(3);
    expect(container.textContent).toMatch(/Holm–Bonferroni/);
    expect(container.textContent).toMatch(/hands over to a tree model, fully by 2:00 left/);
  });

  it("explains every term with what it is, an example and why, at its own anchor", () => {
    const { container } = render(<MethodPage report={report} />);
    for (const e of GLOSSARY) {
      const entry = container.querySelector(`#term-${e.id}`);
      expect(entry, e.id).not.toBeNull();
      expect(entry!.textContent).toMatch(/What it is\..*Example\..*Why it's used\./s);
    }
  });

  it("links every technical term to an entry that exists", () => {
    const { container } = render(<MethodPage report={report} />);
    const ids = new Set(GLOSSARY.map((e) => `term-${e.id}`));
    const links = [...container.querySelectorAll<HTMLAnchorElement>("a.term")].filter((a) => a.hash.startsWith("#term-"));
    expect(links.length).toBeGreaterThan(10);
    for (const a of links) expect(ids.has(a.hash.slice(1)), a.hash).toBe(true);
    const logloss = links.find((a) => a.textContent === "log-loss")!;
    expect(logloss.getAttribute("href")).toBe("?view=method#term-log-loss");
  });
  it("walks through the costliest call so the arithmetic can be checked by hand", () => {
    const { container } = render(<MethodPage report={report} />);
    const text = container.textContent!;
    expect(text).toMatch(/Week 6 vs HOU: 4th & 4 at the HOU 42, down 3, 2:00 left in quarter 4/);
    expect(text).toMatch(/0\.55 × 72\.8% \+ 0\.45 × 10\.4% = 44\.5%/);
    expect(text).toMatch(/Make it \(tying the game\), and after the kickoff, the Jaguars' chance to win the game is 45\.6%/);
    expect(text).toMatch(/HOU usually takes over around its own 10, up 3, which leaves the Jaguars 18\.9%/);
    expect(text).toMatch(/cost 15\.6 points of win chance/);
  });

  it("words field position and scores from the right side", () => {
    expect([spot("opp 42", "HOU"), spot("own 32", "HOU"), spot("midfield", "HOU")]).toEqual(["the HOU 42", "the Jaguars' 32", "midfield"]);
    expect([margin(-3), margin(3), margin(0)]).toEqual(["down 3", "up 3", "tied"]);
    expect([afterKick(-3), afterKick(-1), afterKick(4), afterKick(-7)]).toEqual(["tying the game", "taking the lead", "going up 7", "pulling within 4"]);
  });
});
