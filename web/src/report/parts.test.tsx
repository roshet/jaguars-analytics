import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Credit } from "./parts";

describe("Credit", () => {
  it("meets both data licenses: wording, license links, share-alike for derived stats", () => {
    const { container } = render(<Credit />);
    const text = container.textContent!;
    expect(text).toMatch(/endorsed by the Jacksonville Jaguars or the NFL\./);
    expect(text).toMatch(/nflverse, licensed CC BY 4\.0/);
    expect(text).toMatch(/FTN Data via nflverse, licensed CC BY-SA 4\.0/);
    expect(text).toMatch(/derived from these sources.*shared under CC BY-SA 4\.0/s);
    const hrefs = [...container.querySelectorAll("a")].map((a) => a.getAttribute("href"));
    expect(hrefs).toContain("https://creativecommons.org/licenses/by/4.0/");
    expect(hrefs).toContain("https://creativecommons.org/licenses/by-sa/4.0/");
    expect(hrefs).toContain("https://github.com/roshet/jaguars-analytics");
  });

  it("names the opponent on its report", () => {
    const { container } = render(<Credit alsoNot="Pittsburgh Steelers" />);
    expect(container.textContent).toMatch(/Jacksonville Jaguars, the Pittsburgh Steelers, or the NFL/);
  });
});
