import { describe, expect, it } from "vitest";
import { dataUrl, epa, freshnessText, ordinal, pct, rankWord, rate, readability, shortDate } from "./data";

describe("data helpers", () => {
  it("builds page urls", () => {
    expect(dataUrl("self-scout", 2026)).toBe("/data/2026/self-scout.json");
    expect(dataUrl("opponent", 2026, "TEN")).toBe("/data/2026/opponent/TEN.json");
  });
  it("formats EPA, rates and defensive ranks", () => {
    expect([epa(0.233), epa(-0.0227), epa(0.004), epa(null)]).toEqual(["+0.23", "−0.02", "0.00", "—"]);
    expect([rate(0.2573), rate(null)]).toEqual(["26%", "—"]);
    expect([rankWord(31, 32, "low"), rankWord(1, 32, "low"), rankWord(9, 32, "neutral"), rankWord(23, 32, "neutral"), rankWord(null, 32, "low")])
      .toEqual(["2nd-worst", "best", "9th-most", "10th-least", "no rank"]);
  });
  it("reads dates as calendar dates", () => expect(shortDate("2026-11-22")).toBe("Nov 22"));
  it("says how fresh the data is", () => {
    const index = { team: "JAX", current_season: 2026, seasons: [2026], built_at: "2026-11-24T12:00:00Z", data_through: "2026-11-22", next_opponent: null, opponents: [], pages: ["self-scout"] };
    expect(freshnessText(index)).toBe("Data through Nov 22 · updated Nov 24");
  });
  it("formats ranks and rates", () => {
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22, 28].map(ordinal)).toEqual(
      ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "28th"]);
    expect(pct(0.876)).toBe("88%");
    expect([readability(1, 32), readability(3, 32), readability(16, 32), readability(17, 32), readability(28, 32), readability(32, 32)])
      .toEqual(["1st-easiest", "3rd-easiest", "16th-easiest", "16th-hardest", "5th-hardest", "1st-hardest"]);
  });
});
