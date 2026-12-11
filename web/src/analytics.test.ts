// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { trackEvent, trackView, viewPath } from "./analytics";

function addCounter(): void {
  const script = document.createElement("script");
  script.setAttribute("data-goatcounter", "https://demo.goatcounter.com/count");
  document.head.append(script);
}

describe("viewPath", () => {
  it("uses a puzzle's canonical path, and the index for no id", () => {
    expect(viewPath("https://example.test/preview/", "sudoku_1")).toBe("/preview/p/sudoku_1/");
    expect(viewPath("https://example.test/preview/")).toBe("/preview/");
    expect(viewPath("https://example.test/", "a b")).toBe("/p/a%20b/");
  });

  it("falls back to the root when the base is not a URL", () => {
    expect(viewPath("not a url", "x")).toBe("/");
  });
});

describe("tracking", () => {
  beforeEach(() => {
    document.head.replaceChildren();
    delete window.goatcounter;
    localStorage.clear();
  });

  afterEach(() => {
    vi.useRealTimers();
    document.head.replaceChildren();
    delete window.goatcounter;
    localStorage.clear();
  });

  it("sends nothing when the build has no counter", () => {
    const count = vi.fn();
    window.goatcounter = { count };
    trackView("sudoku_1");
    trackEvent("puzzle-solved/sudoku_1", { once: true });
    expect(count).not.toHaveBeenCalled();
  });

  it("counts one view and a once-only completion when the counter is present", () => {
    addCounter();
    const count = vi.fn();
    window.goatcounter = { count };
    trackView("sudoku_1");
    trackEvent("puzzle-solved/sudoku_1", { once: true });
    trackEvent("puzzle-solved/sudoku_1", { once: true });
    expect(count).toHaveBeenCalledTimes(2);
    expect(count).toHaveBeenNthCalledWith(1, {
      path: new URL("p/sudoku_1/", document.baseURI).pathname,
    });
    expect(count).toHaveBeenNthCalledWith(2, {
      path: "puzzle-solved/sudoku_1",
      event: true,
    });
  });

  it("waits for the async count.js instead of dropping the first view", () => {
    vi.useFakeTimers();
    addCounter();
    window.goatcounter = {};
    trackView("sudoku_1");
    const count = vi.fn();
    window.goatcounter = { count };
    vi.advanceTimersByTime(600);
    expect(count).toHaveBeenCalledWith({
      path: new URL("p/sudoku_1/", document.baseURI).pathname,
    });
  });
});
