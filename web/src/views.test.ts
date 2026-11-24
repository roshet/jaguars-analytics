import { describe, expect, it } from "vitest";
import { urlForView, viewFromSearch } from "./views";

describe("views", () => {
  it("defaults to the self-scout", () => {
    expect(viewFromSearch("")).toBe("self-scout");
    expect(viewFromSearch("?view=nonsense")).toBe("self-scout");
  });
  it("reads a known view", () => {
    expect(viewFromSearch("?view=opponent&team=TEN")).toBe("opponent");
  });
  it("keeps other params and drops the default view", () => {
    expect(urlForView("https://x.test/?team=TEN&view=method", "opponent")).toBe("/?team=TEN&view=opponent");
    expect(urlForView("https://x.test/?team=TEN&view=method", "self-scout")).toBe("/?team=TEN");
  });
});
