// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { renderPuzzle, destroyPuzzle } = vi.hoisted(() => ({
  renderPuzzle: vi.fn(),
  destroyPuzzle: vi.fn(),
}));
vi.mock("./view", () => ({
  PuzzleView: class {
    render = renderPuzzle;
    destroy = destroyPuzzle;
  },
}));

const puzzles = [
  {
    id: "first-case",
    number: 1,
    section: "Murdoku · Demo",
    title: "First case",
    family: "murdoku",
    familyLabel: "Murdoku",
    size: [4, 4],
    grade: "relations",
    static: "first-case.svg",
    rules: ["Place every suspect so nobody shares a row or column."],
    playable: true,
  },
  {
    id: "constellation_1",
    number: 2,
    section: "Constellation",
    title: "Constellation",
    family: "constellation",
    familyLabel: "Constellation",
    size: [3, 3],
    grade: "single",
    static: "constellation_1.svg",
    rules: ["Join every star so each line crosses exactly one other."],
    playable: false,
    unsupported: "This family has no browser player yet.",
  },
];

let listeners: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  vi.resetModules();
  renderPuzzle.mockReset();
  destroyPuzzle.mockReset();
  renderPuzzle.mockImplementation((app: HTMLElement) => app.replaceChildren());
  document.body.innerHTML = '<main id="app"></main>';
  window.history.replaceState(null, "", "/human-reasoning-puzzles/");
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  listeners = vi.spyOn(window, "addEventListener");
  vi.stubGlobal("fetch", vi.fn(async (url: URL) => {
    if (url.pathname.endsWith("/index.json")) {
      return new Response(JSON.stringify({ license: "All rights reserved.", puzzles }));
    }
    if (url.pathname.endsWith(".svg")) return new Response("<svg></svg>");
    return new Response("{}");
  }));
});

afterEach(() => {
  for (const [type, listener] of listeners.mock.calls) {
    window.removeEventListener(type, listener);
  }
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

/** Open the index and wait for the roulette wheel to draw its slices. */
async function openIndex(): Promise<void> {
  await import("./main");
  await vi.waitFor(() => expect(document.querySelectorAll(".wheel-slice").length).toBeGreaterThan(1));
}

/** Let the wheel's turn finish, as a browser does at the end of a transition. */
async function settle(): Promise<void> {
  document.querySelector(".wheel-rotor")!.dispatchEvent(new Event("transitionend"));
  await vi.waitFor(() =>
    expect(document.querySelector<HTMLButtonElement>(".wheel-spin")?.disabled).toBe(false),
  );
}

/** One of the header's family links, which walk the list in reading order. */
function familyLink(direction: "Previous" | "Next"): HTMLAnchorElement {
  return document.querySelector<HTMLAnchorElement>(
    `.family-nav a[aria-label^="${direction} family"]`,
  )!;
}

describe("puzzle index", () => {
  it("opens on the first family with its card preview and ordered puzzle links", async () => {
    await openIndex();
    expect(document.querySelectorAll(".family")).toHaveLength(1);
    expect(document.querySelector(".family h2")?.textContent).toBe("Murdoku · Demo");
    const links = [...document.querySelectorAll<HTMLAnchorElement>(".puzzle-list a")];
    expect(links.map((link) => link.pathname)).toEqual([
      "/human-reasoning-puzzles/p/first-case/",
    ]);
    expect(links[0].hash).toBe("");
    expect(links[0].textContent).toBe("1. First case");
    expect(links[0].parentElement?.textContent).toContain("4×4 · Relationship checks");
    const images = [...document.querySelectorAll<HTMLImageElement>(".family-thumbnail")];
    expect(images.map((image) => new URL(image.src).pathname)).toEqual([
      "/human-reasoning-puzzles/puzzles/first-case.svg",
    ]);
    expect(images.every((image) => image.loading === "lazy" && image.alt.endsWith("puzzle preview"))).toBe(true);
    expect(document.querySelector("footer")?.textContent).toContain("All rights reserved.");
  });

  it("links back to the source repository from the landing page header", async () => {
    await openIndex();
    const github = document.querySelector<HTMLAnchorElement>(".site-header .repo-link a");
    expect(github?.textContent).toBe("GitHub");
    expect(github?.getAttribute("href")).toBe("https://github.com/operdeck/human-reasoning-puzzles");
    expect(github?.target).toBe("_blank");
    expect(github?.rel).toBe("noreferrer");
  });

  it("credits the inventor of Murdoku in the Murdoku family, not in the header", async () => {
    await openIndex();
    expect(document.querySelector(".site-header .credit")).toBeNull();
    const credit = document.querySelector(".family-rules .credit")!;
    expect(credit.textContent).toBe("Murdoku was invented by Manuel Garand.");
    const inventor = credit.querySelector<HTMLAnchorElement>("a");
    expect(inventor?.textContent).toBe("Manuel Garand");
    expect(inventor?.getAttribute("href")).toBe("https://murdoku.com");
    expect(inventor?.target).toBe("_blank");
    expect(inventor?.rel).toBe("noreferrer");
    // Only a Murdoku family carries the credit.
    familyLink("Next").click();
    await settle();
    expect(document.querySelector(".family h2")?.textContent).toBe("Constellation");
    expect(document.querySelector(".family-rules .credit")).toBeNull();
  });

  it("flags a puzzle the deduction ladder cannot close on its own", async () => {
    const collection = [
      { ...puzzles[0], id: "frontier", grade: "what_if", static: "frontier.svg", deductive: false },
      { ...puzzles[0], id: "deduced", static: "deduced.svg", deductive: true },
    ];
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({
      license: "All rights reserved.",
      puzzles: collection,
    }))));
    await import("./main");
    await vi.waitFor(() => expect(document.querySelectorAll(".puzzle-list a")).toHaveLength(2));
    const items = [...document.querySelectorAll(".puzzle-list li")];
    expect(items[0].querySelector(".badge")?.textContent).toBe("beyond deduction");
    expect(items[0].querySelector(".badge")?.getAttribute("title")).toContain("What if trials");
    expect(items[1].querySelector(".badge")).toBeNull();
  });

  it("opens the index at a #family- link with that family under the wheel", async () => {
    window.history.replaceState(null, "", "/human-reasoning-puzzles/#family-constellation");
    const scrolled = vi.fn();
    HTMLElement.prototype.scrollIntoView = scrolled;
    await openIndex();
    expect([...document.querySelectorAll(".family")].map((node) => node.id))
      .toEqual(["family-constellation"]);
    expect(document.querySelector(".family h2")?.textContent).toBe("Constellation");
    expect(document.querySelector(".wheel-status")?.textContent).toBe("Constellation");
    await vi.waitFor(() => expect(scrolled).toHaveBeenCalled());
    expect(scrolled.mock.contexts[0]).toBe(document.getElementById("puzzle-families"));
    expect(renderPuzzle).not.toHaveBeenCalled();
  });

  it("states the selected family's rules under its puzzles, before the glossary", async () => {
    await openIndex();
    const rules = document.querySelector<HTMLElement>(".family .family-rules")!;
    expect(rules.querySelector("h3")?.textContent).toBe("How to play");
    expect([...rules.querySelectorAll("li")].map((node) => node.textContent))
      .toEqual(["Place every suspect so nobody shares a row or column."]);
    const listing = document.querySelector(".family-puzzles")!;
    expect(
      listing.compareDocumentPosition(rules) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    const glossary = document.querySelector("details.glossary")!;
    expect(
      rules.compareDocumentPosition(glossary) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("caveats a family that cannot be played in the browser yet", async () => {
    await openIndex();
    // Murdoku has a player, so its rules stand alone.
    expect(document.querySelector(".family-caveat")).toBeNull();
    familyLink("Next").click();
    await settle();
    const caveat = document.querySelector<HTMLElement>(".family-rules .family-caveat")!;
    expect(caveat.querySelector("strong")?.textContent).toBe("Not playable online yet.");
    expect(caveat.textContent).toBe(
      "Not playable online yet. This family has no browser player yet.",
    );
    // The rules still show: a reader can learn the family before a player exists.
    expect(document.querySelector(".family-rules h3")?.textContent).toBe("How to play");
    expect(document.querySelectorAll(".family-rules li")).toHaveLength(1);
  });

  it("leaves a family without rules and without caveat unadorned", async () => {
    const bare = { ...puzzles[1], rules: undefined, playable: true, unsupported: undefined };
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({
      license: "All rights reserved.",
      puzzles: [bare],
    }))));
    await import("./main");
    await vi.waitFor(() => expect(document.querySelectorAll(".puzzle-list a")).toHaveLength(1));
    expect(document.querySelector(".family-rules")).toBeNull();
  });

  it("opens a glossary of the grade labels under the family list", async () => {
    await openIndex();
    const glossary = document.querySelector<HTMLDetailsElement>("details.glossary")!;
    expect(glossary.open).toBe(false);
    expect(glossary.querySelector("summary")?.textContent).toBe("Difficulty ratings");
    expect(glossary.textContent).toContain("hardest deduction this solver needed");
    expect(glossary.textContent).toContain("not how difficult a person will find the puzzle");
    const terms = [...glossary.querySelectorAll("dt")].map((node) => node.textContent);
    expect(terms).toContain("Relationship checks");
    expect(terms).toContain("What if");
    expect(glossary.querySelectorAll("dd")).toHaveLength(terms.length);
    expect(glossary.textContent).toContain("beyond deduction");
    // The app routes puzzles through the hash, so the glossary must stay unlinked.
    expect(glossary.querySelector("a")).toBeNull();
    const family = document.querySelector(".family")!;
    expect(
      family.compareDocumentPosition(glossary) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("keeps an unknown grade visible under its raw name", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({
      license: "All rights reserved.",
      puzzles: [{ ...puzzles[0], id: "odd", static: "odd.svg", grade: "mystery" }],
    }))));
    await import("./main");
    await vi.waitFor(() => expect(document.querySelectorAll(".puzzle-list a")).toHaveLength(1));
    const meta = document.querySelector(".puzzle-list .meta")!;
    expect(meta.textContent).toContain("4×4 · mystery");
    expect(meta.getAttribute("title")).toBe("This solver grade has no player-facing name yet.");
  });

  it("draws a slice per family section and shows only the one it rests on", async () => {
    const collection = [
      puzzles[0],
      { ...puzzles[0], id: "another-demo", static: "another-demo.svg" },
      { ...puzzles[0], id: "museum", section: "Murdoku · Museum", static: "museum.svg" },
      { ...puzzles[1], id: "binairo", family: "binairo", familyLabel: "Binairo", section: "Binairo" },
      { ...puzzles[1], id: "tango", family: "binairo", familyLabel: "Tango", section: "Tango" },
    ];
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({
      license: "All rights reserved.",
      puzzles: collection,
    }))));
    await import("./main");
    await vi.waitFor(() => expect(document.querySelectorAll(".wheel-slice")).toHaveLength(4));
    expect([...document.querySelectorAll(".wheel-slice title")].map((node) => node.textContent))
      .toEqual(["Murdoku · Demo", "Murdoku · Museum", "Binairo", "Tango"]);
    // The wheel shows one family at a time: its own card and its own puzzles.
    expect(document.querySelector(".family h2")?.textContent).toBe("Murdoku · Demo");
    expect(document.querySelectorAll(".family img")).toHaveLength(1);
    expect(document.querySelectorAll(".puzzle-list a")).toHaveLength(2);
    expect(window.location.hash).toBe("#family-murdoku-demo");
    for (const [name, count] of [["Murdoku · Museum", 1], ["Binairo", 1], ["Tango", 1]] as const) {
      familyLink("Next").click();
      await settle();
      expect(document.querySelector(".family h2")?.textContent).toBe(name);
      expect(document.querySelectorAll(".family img")).toHaveLength(1);
      expect(document.querySelectorAll(".puzzle-list a")).toHaveLength(count);
    }
  });

  it("keeps the family links beside the GitHub link and walks the list with them", async () => {
    await openIndex();
    const links = document.querySelector(".site-header .site-links")!;
    const nav = links.querySelector(".family-nav")!;
    expect([...nav.querySelectorAll("a")].map((node) => node.textContent))
      .toEqual(["‹ Previous family", "Next family ›"]);
    // Two families: either side of the first one is the other, and the addresses follow.
    expect(familyLink("Previous").getAttribute("href")).toBe("#family-constellation");
    expect(familyLink("Next").getAttribute("href")).toBe("#family-constellation");
    expect(familyLink("Next").getAttribute("aria-label")).toBe("Next family: Constellation");
    expect(familyLink("Next").title).toBe("Constellation");
    expect(links.querySelector(".repo-link a")?.textContent).toBe("GitHub");
    // The wheel keeps its own stepper as well.
    expect(document.querySelectorAll(".wheel-controls .wheel-step")).toHaveLength(2);
    expect(document.querySelector('[aria-label="Next family on the wheel"]')).not.toBeNull();
    expect(
      nav.compareDocumentPosition(links.querySelector(".repo-link")!) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    const wheel = document.querySelector(".wheel-spin");
    familyLink("Next").click();
    await settle();
    expect(document.querySelector(".family h2")?.textContent).toBe("Constellation");
    expect(window.location.hash).toBe("#family-constellation");
    // A plain click turns the wheel rather than rebuilding the index.
    expect(document.querySelector(".wheel-spin")).toBe(wheel);
    expect(familyLink("Next").getAttribute("href")).toBe("#family-murdoku-demo");
    expect(document.querySelectorAll(".wheel-slice")).toHaveLength(2);
  });

  it("spins to a random family and keeps the address shareable", async () => {
    vi.spyOn(Math, "random").mockReturnValue(0);
    await openIndex();
    document.querySelector<HTMLButtonElement>(".wheel-spin")!.click();
    await settle();
    expect(document.querySelector(".family h2")?.textContent).toBe("Constellation");
    expect(document.querySelector(".wheel-status")?.textContent).toBe("Constellation");
    expect(document.querySelectorAll(".puzzle-list a")).toHaveLength(1);
    expect(window.location.hash).toBe("#family-constellation");
  });

  it("uses a section's card picture instead of its representative's static one", async () => {
    const collection = [
      { ...puzzles[0], preview: "murdoku-card.png" },
      puzzles[1],
    ];
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({
      license: "All rights reserved.",
      puzzles: collection,
    }))));
    await import("./main");
    await vi.waitFor(() => expect(document.querySelectorAll(".wheel-slice")).toHaveLength(2));
    const images = [...document.querySelectorAll<HTMLImageElement>(".family-thumbnail")];
    expect(images.map((image) => new URL(image.src).pathname)).toEqual([
      "/human-reasoning-puzzles/puzzles/murdoku-card.png",
    ]);
    familyLink("Next").click();
    await settle();
    expect(new URL(document.querySelector<HTMLImageElement>(".family-thumbnail")!.src).pathname)
      .toBe("/human-reasoning-puzzles/puzzles/constellation_1.svg");
  });

  it("keeps puzzle links usable and reports a failed group preview", async () => {
    await openIndex();
    document.querySelector("img")!.dispatchEvent(new Event("error"));
    expect(document.querySelector(".preview-unavailable")?.textContent).toBe("Preview unavailable");
    expect(document.querySelector<HTMLAnchorElement>(".puzzle-list a")?.pathname)
      .toBe("/human-reasoning-puzzles/p/first-case/");
  });

  it("opens a puzzle's player and returns to the same index", async () => {
    await openIndex();
    document.querySelector<HTMLAnchorElement>(".puzzle-list a")!.click();
    await vi.waitFor(() => expect(renderPuzzle).toHaveBeenCalledOnce());
    const requested = vi.mocked(fetch).mock.calls.map(([url]) => String(url));
    expect(requested.some((url) => url.endsWith("/first-case.json"))).toBe(true);
    expect(requested.some((url) => url.endsWith("/first-case.svg"))).toBe(true);
    window.location.hash = "";
    await vi.waitFor(() => expect(document.querySelectorAll(".wheel-slice")).toHaveLength(2));
    expect(requested.filter((url) => url.endsWith("/index.json"))).toHaveLength(1);
    expect(destroyPuzzle).toHaveBeenCalledOnce();
  });

  it("opens a prerendered puzzle immediately using the site's base URL", async () => {
    window.history.replaceState(null, "", "/human-reasoning-puzzles/p/first-case/?source=search");
    const base = document.createElement("base");
    base.href = "/human-reasoning-puzzles/";
    document.head.append(base);
    document.getElementById("app")!.dataset.puzzleId = "first-case";
    try {
      await import("./main");
      await vi.waitFor(() => expect(renderPuzzle).toHaveBeenCalledOnce());
      expect(window.location.hash).toBe("");
      expect(window.location.pathname).toBe("/human-reasoning-puzzles/p/first-case/");
      expect(window.location.search).toBe("?source=search");
      const requested = vi.mocked(fetch).mock.calls.map(([url]) => String(url));
      expect(requested.some((url) => url.endsWith("/human-reasoning-puzzles/puzzles/first-case.json"))).toBe(true);
      expect(document.querySelector(".puzzle-list")).toBeNull();
    } finally {
      base.remove();
    }
  });

  it("lets an explicit hash override a prerendered puzzle's initial id", async () => {
    document.getElementById("app")!.dataset.puzzleId = "first-case";
    window.history.replaceState(null, "", "/human-reasoning-puzzles/p/first-case/#constellation_1");
    await import("./main");
    await vi.waitFor(() => expect(renderPuzzle).toHaveBeenCalledOnce());
    expect(window.location.hash).toBe("#constellation_1");
    expect(vi.mocked(fetch).mock.calls.some(([url]) => String(url).endsWith("/constellation_1.json"))).toBe(true);
  });
});
