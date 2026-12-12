// @vitest-environment happy-dom
import { beforeEach, describe, expect, it, vi } from "vitest";
import { conflictText, footerParagraphs, mineCounter, PuzzleView, verdictText } from "./view";
import type { Bundle } from "./game";

describe("footerParagraphs", () => {
  it("credits Murdoku's inventor under a Murdoku board", () => {
    const paragraphs = footerParagraphs("All rights reserved.", "murdoku");
    expect(paragraphs).toHaveLength(2);
    expect(paragraphs[0].textContent).toContain("All rights reserved.");
    expect(paragraphs[0].querySelector("a")?.textContent).toBe("Licence");
    expect(paragraphs[1].className).toBe("credit");
    expect(paragraphs[1].querySelector("a")?.getAttribute("href")).toBe("https://murdoku.com");
  });

  it("keeps other families to the licence alone", () => {
    const paragraphs = footerParagraphs("All rights reserved.", "sudoku");
    expect(paragraphs).toHaveLength(1);
    expect(paragraphs[0].querySelector(".credit")).toBeNull();
  });
});

describe("conflictText", () => {
  it("identifies the placed cell, the clash and the exported rule", () => {
    expect(conflictText("1", "r1c2", "r1c1", "en", "anti-knight rule")).toBe(
      "r1c2: 1 conflicts with the one at r1c1 (anti-knight rule).",
    );
    expect(conflictText("1", "r1c2", "r1c1", "nl", "anti-paardregel")).toBe(
      "r1c2: 1 botst met dezelfde waarde op r1c1 (anti-paardregel).",
    );
  });
});

describe("verdictText", () => {
  it("tells the puzzle's own story when solved", () => {
    expect(verdictText({ status: "solved" }, "nl", "Wouter doet het met Sanne.")).toBe(
      "Opgelost! Wouter doet het met Sanne.",
    );
    expect(verdictText({ status: "solved" }, "en", "")).toBe("Solved! Everything is in the right place.");
  });

  it("speaks the puzzle's language", () => {
    expect(verdictText({ status: "wrong", wrong: 1 }, "nl")).toBe("Nog niet goed: 1 stuk staat op de verkeerde plek.");
    expect(verdictText({ status: "wrong", wrong: 2 }, "en")).toBe("Not right: 2 pieces are in the wrong place.");
    expect(verdictText({ status: "incomplete", missing: 3 }, "nl")).toBe("Nog geen fouten; nog 3 te plaatsen.");
  });

  it("names the missing mine in English and Dutch", () => {
    const mine = { singular: "mine", plural: "mines" };
    const mijn = { singular: "mijn", plural: "mijnen" };
    expect(verdictText({ status: "incomplete", missing: 1 }, "en", undefined, mine)).toBe(
      "No mistakes so far; 1 mine still to place.",
    );
    expect(verdictText({ status: "incomplete", missing: 1 }, "nl", undefined, mijn)).toBe(
      "Nog geen fouten; nog 1 mijn te plaatsen.",
    );
    expect(verdictText({ status: "incomplete", missing: 2 }, "nl", undefined, mijn)).toBe(
      "Nog geen fouten; nog 2 mijnen te plaatsen.",
    );
  });
});

describe("palette", () => {
  const BOARD = `<svg viewBox="0 0 100 100"><g class="cells">
    <rect class="cell" id="r1c1" x="0" y="0" width="50" height="50"/>
    <rect class="cell" id="r1c2" x="50" y="0" width="50" height="50"/>
    <rect class="cell" id="r2c1" x="0" y="50" width="50" height="50"/>
    <rect class="cell" id="r2c2" x="50" y="50" width="50" height="50"/>
  </g></svg>`;

  function bundle(overrides: Partial<Bundle> = {}): Bundle {
    return {
      schema: 3,
      id: "crossed-people",
      family: "murdoku",
      title: "Two people",
      grade: "single",
      deductive: true,
      static: "two-people.svg",
      license: "",
      language: "en",
      size: [2, 2],
      playable: true,
      palette: [
        { id: "Ada", label: "Ada", symbol: "Ad" },
        { id: "Bo", label: "Bo", symbol: "Bo" },
      ],
      placement: { perItem: 1, blocked: [] },
      autoMark: { default: true, mark: "cross", onPlace: [{ scope: "row" }, { scope: "col" }] },
      givens: {},
      solution: { r1c1: "Ada", r2c2: "Bo" },
      rules: [],
      clues: [],
      key: [],
      question: "",
      ...overrides,
    };
  }

  function mount(overrides: Partial<Bundle> = {}): HTMLElement {
    const root = document.createElement("main");
    document.body.append(root);
    new PuzzleView(bundle(overrides), BOARD).render(root);
    return root;
  }

  function press(root: HTMLElement, key: string): void {
    const board = root.querySelector<HTMLElement>(".board");
    if (!board) throw new Error("no board");
    board.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
  }

  beforeEach(() => {
    localStorage.clear();
    document.body.replaceChildren();
  });

  it("links adjacent puzzles to their canonical pages", () => {
    const root = document.createElement("main");
    document.body.append(root);
    new PuzzleView(bundle(), BOARD, {
      previous: { id: "previous", title: "Previous case" },
      next: { id: "next", title: "Next case" },
    }).render(root);
    const previous = root.querySelector<HTMLAnchorElement>('a[aria-label="Previous puzzle: Previous case"]')!;
    const next = root.querySelector<HTMLAnchorElement>('a[aria-label="Next puzzle: Next case"]')!;
    expect(previous.href).toBe(new URL("p/previous/", document.baseURI).href);
    expect(next.href).toBe(new URL("p/next/", document.baseURI).href);
  });

  it("shows the difficulty rating under the title, before the assist checkboxes", () => {
    const root = mount({ section: "Murdoku · Japan", grade: "what_if", deductive: false });
    const title = root.querySelector(".puzzle-title")!;
    const section = title.querySelector(".puzzle-section")!;
    expect(section.textContent).toBe("Murdoku · Japan");
    expect(section.nextElementSibling?.tagName).toBe("H1");
    expect(title.querySelector("h1")?.textContent).toBe("Two people");
    const grade = title.querySelector<HTMLElement>(".puzzle-grade")!;
    expect(grade.textContent).toBe("Difficulty: What if");
    expect(grade.title).toContain("tries an option");
    expect(grade.nextElementSibling?.textContent).toContain("beyond deduction");
    const assists = root.querySelector(".assist-controls")!;
    expect(title.nextElementSibling).toBe(assists);
    expect(title.compareDocumentPosition(assists) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("switches compact viewports on resize without losing moves and releases the listener", () => {
    const listeners = new Set<() => void>();
    let mobile = true;
    const media = window.matchMedia("(max-width: 760px)");
    Object.defineProperty(media, "matches", { get: () => mobile });
    vi.spyOn(media, "addEventListener").mockImplementation((_event, listener) => {
      if (typeof listener === "function") listeners.add(() => listener.call(media, new Event("change")));
    });
    vi.spyOn(media, "removeEventListener").mockImplementation(() => listeners.clear());
    const matchMedia = vi.spyOn(window, "matchMedia").mockReturnValue(media);
    const board = BOARD.replace('viewBox="0 0 100 100"', 'viewBox="-20 -40 140 180" data-compact-view-box="0 0 100 100"');
    const root = document.createElement("main");
    document.body.append(root);
    const view = new PuzzleView(bundle(), board);
    try {
      view.render(root);
      const svg = root.querySelector(".board svg")!;
      expect(svg.getAttribute("viewBox")).toBe("0 0 100 100");
      expect(root.querySelector(".board")?.classList.contains("compact-board")).toBe(true);
      press(root, "ArrowRight");
      press(root, "Enter");
      expect(root.querySelector(".overlay")?.childElementCount).toBeGreaterThan(0);
      const moves = root.querySelector(".overlay")!.innerHTML;
      mobile = false;
      listeners.forEach((listener) => listener());
      expect(svg.getAttribute("viewBox")).toBe("-20 -40 140 180");
      expect(root.querySelector(".board")?.classList.contains("compact-board")).toBe(false);
      expect(root.querySelector(".overlay")!.innerHTML).toBe(moves);
      mobile = true;
      listeners.forEach((listener) => listener());
      expect(svg.getAttribute("viewBox")).toBe("0 0 100 100");
      view.destroy();
      expect(listeners.size).toBe(0);
    } finally {
      view.destroy();
      matchMedia.mockRestore();
    }
  });

  it("gives a placed icon both attributes and style, so Safari sizes it to the cell", () => {
    localStorage.setItem("hrp:v1:crossed-people", JSON.stringify({ placed: { r1c1: "filled" } }));
    const root = mount({
      family: "pattern",
      palette: [{
        id: "filled",
        label: "Filled",
        symbol: "■",
        // Pattern's palette icon has its own 64-unit size; Safari would use it.
        svg: '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">' +
          '<rect x="14" y="14" width="36" height="36" fill="currentColor"/></svg>',
      }],
      placement: { perCell: 1, blocked: [] },
      solution: { r1c1: "filled" },
    });
    const icon = root.querySelector<SVGSVGElement>(".overlay .piece svg")!;
    // Cell r1c1 is 50×50 at 0,0; 0.92 of a cell is 46 user units, centred.
    expect(icon.getAttribute("width")).toBe("46");
    expect(icon.getAttribute("height")).toBe("46");
    expect(icon.getAttribute("x")).toBe("2");
    expect(icon.getAttribute("y")).toBe("2");
    expect(icon.style.width).toBe("46px");
    expect(icon.style.height).toBe("46px");
  });

  it("selects figures from their clue cards, which replace the palette's figure buttons", () => {
    const overrides: Partial<Bundle> = {
      clues: ["Bo's old clue"],
      clueEntries: [{ id: "clue:1", item: "Bo", text: "Bo is here.", sources: ["clue:1"] }],
    };
    localStorage.setItem("hrp:v1:crossed-people", JSON.stringify({
      placed: { r1c1: "Ada" }, crosses: ["r1c2"], usedClues: [0],
    }));
    const root = mount(overrides);
    const cards = root.querySelectorAll<HTMLElement>(".figure-entry");
    expect(cards).toHaveLength(2);
    expect(root.querySelectorAll(".panel input")).toHaveLength(0);
    expect([...root.querySelectorAll(".palette .tool")].map((tool) => tool.textContent)).toEqual(["✕Cross"]);
    expect([...root.querySelectorAll(".controls button")].map((button) => button.textContent))
      .toEqual(["✕Cross", "Undo", "Redo", "Clear", "Check"]);
    expect(cards[0].querySelector(".placement-status")?.textContent).toBe("✓ Placed: r1c1");
    expect(cards[0].querySelector(".entry-select")?.classList.contains("used")).toBe(true);
    expect(cards[0].querySelectorAll(".used-cross line")).toHaveLength(2);
    const button = cards[1].querySelector<HTMLButtonElement>(".entry-select")!;
    button.click();
    expect(button.getAttribute("aria-pressed")).toBe("true");
    press(root, "ArrowRight");
    press(root, "ArrowRight");
    press(root, "Enter");
    expect(cards[1].querySelector(".placement-status")?.textContent).toBe("✓ Placed: r1c2");
    expect(button.classList.contains("used")).toBe(true);
    const again = mount(overrides);
    expect(again.querySelectorAll(".placement-status")[1].textContent).toBe("✓ Placed: r1c2");
  });

  it("colours fixed cells from the matching palette item while preserving other cells", () => {
    const root = mount({
      family: "rectangles",
      palette: [
        { id: "r1c1", label: "4 at r1c1", symbol: "4", colour: "#f5c2a8" },
        { id: "r2c2", label: "3 at r2c2", symbol: "3" },
      ],
      givens: { r1c1: "r1c1", r2c2: "r2c2" },
      solution: { r1c1: "r1c1", r1c2: "r1c1", r2c1: "r2c2", r2c2: "r2c2" },
    });

    expect(root.querySelector<SVGRectElement>("#r1c1")?.getAttribute("fill")).toBe("#f5c2a8");
    expect(root.querySelector<SVGRectElement>("#r1c1")?.getAttribute("fill-opacity")).toBe("1");
    expect(root.querySelector<SVGRectElement>("#r2c2")?.hasAttribute("fill")).toBe(false);
  });

  it("shades a given cell the palette does not colour, leaving its drawing visible", () => {
    const root = mount({
      palette: [
        { id: "r1c1", label: "4 at r1c1", symbol: "4", colour: "#f5c2a8" },
        { id: "Ada", label: "Ada", symbol: "Ad" },
      ],
      givens: { r1c1: "r1c1", r2c2: "Ada" },
    });

    // The palette's colour wins: a coloured given keeps its own fill.
    const coloured = root.querySelector<SVGRectElement>("#r1c1")!;
    expect(coloured.getAttribute("fill")).toBe("#f5c2a8");
    expect(coloured.classList.contains("given")).toBe(false);
    // An uncoloured given is shaded by CSS, without an opaque fill that would
    // hide the drawing the puzzle itself put there.
    const shaded = root.querySelector<SVGRectElement>("#r2c2")!;
    expect(shaded.classList.contains("given")).toBe(true);
    expect(shaded.hasAttribute("fill")).toBe(false);
    expect(shaded.hasAttribute("fill-opacity")).toBe(false);
    expect(root.querySelector<SVGRectElement>("#r1c2")?.classList.contains("given")).toBe(false);
  });

  it("picks a rectangle up from its number, with no palette legend", () => {
    const root = mount({
      family: "rectangles",
      palette: [
        { id: "r1c1", label: "4 at r1c1", symbol: "4", colour: "#f5c2a8" },
        { id: "r2c2", label: "3 at r2c2", symbol: "3" },
      ],
      givens: { r1c1: "r1c1", r2c2: "r2c2" },
      placement: { perCell: 1, blocked: [] },
      solution: { r1c1: "r1c1", r1c2: "r1c1", r2c1: "r2c2", r2c2: "r2c2" },
    });
    expect([...root.querySelectorAll(".palette .tool")].map((tool) => tool.textContent))
      .toEqual(["✕Cross"]);
    const hit = vi.spyOn(document, "elementFromPoint");
    const click = (id: string) => {
      const cell = root.querySelector<SVGRectElement>(`#${id}`)!;
      hit.mockReturnValue(cell);
      for (const type of ["pointerdown", "pointerup"]) cell.dispatchEvent(new PointerEvent(type, {
        bubbles: true, pointerId: 1, pointerType: "mouse", button: 0,
      }));
    };
    const placed = () => JSON.parse(localStorage.getItem("hrp:v1:crossed-people") ?? "{}").placed;

    try {
      // The first rectangle is the starting tool, so an empty cell takes it.
      click("r1c2");
      expect(placed()).toEqual({ r1c2: "r1c1" });
      // Another number picks its own rectangle up, even while crossing.
      root.querySelector<HTMLButtonElement>(".palette .tool")!.click();
      click("r2c2");
      click("r2c1");
      expect(placed()).toEqual({ r1c2: "r1c1", r2c1: "r2c2" });
    } finally {
      hit.mockRestore();
    }
  });

  it("picks a painted rectangle up from its cell", () => {
    localStorage.setItem("hrp:v1:crossed-people", JSON.stringify({
      placed: { r1c2: "r1c1" },
    }));
    const root = mount({
      family: "rectangles",
      palette: [
        { id: "r2c2", label: "3 at r2c2", symbol: "3" },
        { id: "r1c1", label: "4 at r1c1", symbol: "4" },
      ],
      givens: { r1c1: "r1c1", r2c2: "r2c2" },
      placement: { perCell: 1, blocked: [] },
      solution: { r1c1: "r1c1", r1c2: "r1c1", r2c1: "r2c2", r2c2: "r2c2" },
    });
    const hit = vi.spyOn(document, "elementFromPoint");
    const click = (id: string) => {
      const cell = root.querySelector<SVGRectElement>(`#${id}`)!;
      hit.mockReturnValue(cell);
      for (const type of ["pointerdown", "pointerup"]) cell.dispatchEvent(new PointerEvent(type, {
        bubbles: true, pointerId: 1, pointerType: "mouse", button: 0,
      }));
    };
    const placed = () => JSON.parse(localStorage.getItem("hrp:v1:crossed-people") ?? "{}").placed;

    try {
      // The first palette item is the starting tool; the painted cell overrides it.
      click("r1c2");
      click("r2c1");
      expect(placed()).toEqual({ r1c2: "r1c1", r2c1: "r1c1" });
    } finally {
      hit.mockRestore();
    }
  });

  it("replaces a placed piece instead of picking it up in other multi-item families", () => {
    localStorage.setItem("hrp:v1:crossed-people", JSON.stringify({
      placed: { r2c2: "ghost" },
    }));
    const root = mount({
      family: "undead",
      palette: [
        { id: "vampire", label: "Vampire", symbol: "V" },
        { id: "ghost", label: "Ghost", symbol: "G" },
      ],
      givens: { r1c1: "vampire" },
    });
    const hit = vi.spyOn(document, "elementFromPoint");
    const click = (id: string) => {
      const cell = root.querySelector<SVGRectElement>(`#${id}`)!;
      hit.mockReturnValue(cell);
      for (const type of ["pointerdown", "pointerup"]) cell.dispatchEvent(new PointerEvent(type, {
        bubbles: true, pointerId: 1, pointerType: "mouse", button: 0,
      }));
    };
    const selected = (label: string) => [...root.querySelectorAll<HTMLButtonElement>(".palette .tool")]
      .find((button) => button.dataset.baseTitle === label)?.getAttribute("aria-checked");

    try {
      click("r2c2");
      expect(selected("Vampire")).toBe("true");
      expect(selected("Ghost")).toBe("false");
      expect(JSON.parse(localStorage.getItem("hrp:v1:crossed-people") ?? "{}").placed)
        .toEqual({ r2c2: "vampire" });
    } finally {
      hit.mockRestore();
    }
  });

  it("shows a cross beside an iconless figure's name when auto-marked", () => {
    const root = mount({
      clueEntries: [],
      palette: [
        { id: "Ada", label: "Ada", symbol: "Ad" },
        { id: "Bo", label: "Bo", symbol: "Bo", svg: '<svg viewBox="0 0 1 1"><circle r="1"/></svg>' },
      ],
    });
    const cards = root.querySelectorAll<HTMLElement>(".figure-entry");
    const iconless = cards[0].querySelector<HTMLElement>(".entry-select")!;
    expect(iconless.querySelector(".entry-portrait")).toBeNull();
    expect(iconless.querySelector(".entry-label")?.textContent).toBe("Ada");
    expect(iconless.querySelector(".placement-status")?.textContent).toBe("Not placed yet");
    expect(iconless.querySelectorAll(".entry-mark .used-cross line")).toHaveLength(2);
    expect(iconless.classList.contains("used")).toBe(false);
    expect(cards[1].querySelector(".entry-portrait svg circle")).not.toBeNull();

    press(root, "ArrowRight");
    press(root, "Enter");
    expect(iconless.classList.contains("used")).toBe(true);
    expect(iconless.querySelector(".placement-status")?.textContent).toBe("✓ Placed: r1c1");
    const auto = root.querySelector<HTMLInputElement>(".assist-controls .auto input")!;
    auto.checked = false;
    auto.dispatchEvent(new Event("change"));
    expect(iconless.classList.contains("used")).toBe(false);
    expect(iconless.querySelector(".placement-status")?.textContent).toBe("✓ Placed: r1c1");
  });

  it("bolds complete character references throughout the puzzle prose without interpreting HTML", () => {
    const sentence = "Anna meets Ann, Dr. Éva and de leeuw; Ann's note mentions Annabelle and Annélise. <em>Ann</em>";
    const root = mount({
      textNames: ["Ann", "Anna", "Dr. Éva", "de leeuw"],
      clueEntries: [
        { id: "ada", item: "Ada", text: sentence, sources: ["clue:1"] },
        { id: "loose", text: "Ann watches Anna.", sources: ["clue:2"] },
      ],
      rules: ["Anna waits for Ann."],
      question: "Where is Dr. Éva?",
      attributes: [{ name: "Guide", text: "Ann and Anna" }],
      palette: [
        { id: "Ada", label: "Ada", symbol: "Ad", description: "Ann knows Anna." },
        { id: "Bo", label: "Bo", symbol: "Bo" },
      ],
    });
    const clue = root.querySelector(".entry-clues li")!;
    expect(clue.textContent).toBe(sentence);
    expect([...clue.querySelectorAll("strong")].map((node) => node.textContent)).toEqual([
      "Anna", "Ann", "Dr. Éva", "de leeuw", "Ann", "Ann",
    ]);
    expect(clue.querySelector("em")).toBeNull();
    expect(root.querySelector(".entry-description strong")?.textContent).toBe("Ann");
    expect(root.querySelectorAll(".figure-entries > .entry-clues strong")).toHaveLength(2);
    expect(root.querySelectorAll("#section-rules li strong")).toHaveLength(2);
    expect(root.querySelector(".question p strong")?.textContent).toBe("Dr. Éva");
    expect(root.querySelectorAll("dd strong")).toHaveLength(2);
  });

  it("leaves prose without exported character names unchanged", () => {
    const root = mount({
      clueEntries: [{ id: "ada", item: "Ada", text: "Ada meets Bo.", sources: ["clue:1"] }],
    });
    expect(root.querySelector(".entry-clues strong")).toBeNull();
    expect(root.querySelector(".entry-clues")?.textContent).toBe("Ada meets Bo.");
  });

  it("shows cell details on hover, including blocked and empty marked cells", () => {
    const root = mount({
      placement: { perItem: 1, blocked: ["r1c1"] },
      cellDetails: {
        r1c1: ["Gebied: Tuin", "Voorwerp: de boom (hier kan niemand staan)"],
        r1c2: [
          "Gebied: Atelier",
          "Wie daar staat, is alleen in zijn gebied.",
          "Precies twee mensen dragen een badjas.",
        ],
      },
      headings: { cell: "Vakje", cell_figure: "Figuur" },
    });
    const tooltip = root.querySelector<HTMLElement>(".cell-tooltip")!;
    const tree = root.querySelector<SVGRectElement>("#r1c1")!;
    tree.dispatchEvent(new PointerEvent("pointermove", {
      bubbles: true, pointerType: "mouse", clientX: 10, clientY: 10,
    }));
    expect(tooltip.hidden).toBe(false);
    expect(tooltip.textContent).toContain("Vakje: r1c1");
    expect(tooltip.textContent).toContain("Voorwerp: de boom");
    expect(tooltip.textContent).not.toContain("Ada");
    expect(tree.getAttribute("aria-label")).toContain("Gebied: Tuin");

    root.querySelector<SVGRectElement>("#r1c2")!.dispatchEvent(new PointerEvent("pointermove", {
      bubbles: true, pointerType: "mouse", clientX: 60, clientY: 10,
    }));
    expect(tooltip.textContent).toContain("Wie daar staat, is alleen");
    expect(tooltip.textContent).toContain("Precies twee mensen dragen een badjas.");
    expect(root.querySelector("#r1c2")?.getAttribute("aria-label")).toContain("Precies twee mensen");
    expect(tooltip.textContent).not.toContain("de boom");
    root.querySelector("svg")!.dispatchEvent(new PointerEvent("pointerleave"));
    expect(tooltip.hidden).toBe(true);

    tree.dispatchEvent(new PointerEvent("pointermove", { bubbles: true, pointerType: "touch" }));
    expect(tooltip.hidden).toBe(true);
  });

  it("announces keyboard details and updates figures through undo, redo and clearing", () => {
    const root = mount({
      givens: { r2c2: "Bo" },
      cellDetails: {
        r1c1: ["Area: Atrium", "Cells marked QU are quiet cells."],
        r2c2: ["Area: Studio"],
      },
    });
    const board = root.querySelector<HTMLElement>(".board")!;
    const tooltip = root.querySelector<HTMLElement>(".cell-tooltip")!;
    const status = root.querySelector<HTMLElement>('[role="status"]')!;
    board.focus();
    press(root, "ArrowRight");
    expect(board.getAttribute("aria-describedby")).toBe(tooltip.id);
    expect(status.textContent).toContain("Cells marked QU");
    expect(tooltip.textContent).not.toContain("Ada");

    press(root, "Enter");
    expect(tooltip.textContent).toContain("Figure: Ada");
    expect(root.querySelector("#r1c1")?.getAttribute("aria-label")).toContain("Figure: Ada");
    board.dispatchEvent(new KeyboardEvent("keydown", { key: "z", ctrlKey: true, bubbles: true }));
    expect(tooltip.textContent).not.toContain("Figure: Ada");
    board.dispatchEvent(new KeyboardEvent("keydown", { key: "y", ctrlKey: true, bubbles: true }));
    expect(status.textContent).toContain("Figure: Ada");
    press(root, "Delete");
    expect(tooltip.textContent).not.toContain("Figure: Ada");

    press(root, "ArrowDown");
    press(root, "ArrowRight");
    expect(tooltip.textContent).toContain("Figure: Bo");
    press(root, "Escape");
    expect(tooltip.hidden).toBe(true);
  });

  it("shows object details beyond the grid without blocking cell placement", () => {
    const root = mount({
      cellDetails: { r1c1: ["Area: Atrium"] },
      detailTargets: [
        { x: 2, y: 1, radius: 1 / 3, lines: ["Allium", "Touches the neighbouring cells."] },
        { x: 2, y: 2, radius: 1 / 3, lines: ["Sunflower"] },
        { x: 0.5, y: 0.5, radius: 1 / 3, lines: ["Fountain"] },
      ],
    });
    const svg = root.querySelector("svg")!;
    const first = root.querySelector<SVGRectElement>("#r1c1")!;
    const origin = vi.spyOn(first, "getBoundingClientRect").mockReturnValue(new DOMRect(100, 50, 50, 50));
    const hit = vi.spyOn(document, "elementFromPoint").mockReturnValue(first);
    const tooltip = root.querySelector<HTMLElement>(".cell-tooltip")!;
    const move = (x: number, y: number, pointerType = "mouse") =>
      svg.dispatchEvent(new PointerEvent("pointermove", {
        bubbles: true, pointerType, clientX: x, clientY: y,
      }));
    try {
      move(205, 100);
      expect(tooltip.hidden).toBe(false);
      expect(tooltip.textContent).toContain("Allium");
      expect(tooltip.textContent).not.toContain("Cell:");
      move(205, 155);
      expect(tooltip.textContent).toBe("Sunflower");
      move(225, 175);
      expect(tooltip.hidden).toBe(true);
      move(205, 100, "touch");
      expect(tooltip.hidden).toBe(true);

      for (const type of ["pointerdown", "pointerup"]) first.dispatchEvent(new PointerEvent(type, {
        bubbles: true, pointerId: 1, pointerType: "mouse", button: 0, clientX: 125, clientY: 75,
      }));
      expect(first.getAttribute("aria-label")).toContain("Figure: Ada");
      expect(tooltip.textContent).toBe("Fountain");
      svg.dispatchEvent(new PointerEvent("pointerleave"));
      expect(tooltip.hidden).toBe(true);
    } finally {
      origin.mockRestore();
      hit.mockRestore();
    }
  });

  it("does not leave a tooltip over the board after a touch placement", () => {
    const root = mount({ cellDetails: { r1c1: ["Area: Atrium"] } });
    const board = root.querySelector<HTMLElement>(".board")!;
    const cell = root.querySelector<SVGRectElement>("#r1c1")!;
    const hit = vi.spyOn(document, "elementFromPoint").mockReturnValue(cell);
    try {
      cell.dispatchEvent(new PointerEvent("pointerdown", {
        bubbles: true, pointerId: 1, pointerType: "touch", button: 0,
      }));
      board.focus();
      cell.dispatchEvent(new PointerEvent("pointerup", {
        bubbles: true, pointerId: 1, pointerType: "touch", button: 0,
      }));
      expect(root.querySelector<HTMLElement>(".cell-tooltip")!.hidden).toBe(true);
      expect(cell.getAttribute("aria-label")).toContain("Figure: Ada");
    } finally {
      hit.mockRestore();
    }
  });

  it("leaves boards without cell details unchanged", () => {
    const root = mount();
    expect(root.querySelector(".cell-tooltip")).toBeNull();
    press(root, "ArrowRight");
    expect(root.querySelector("#r1c1")?.getAttribute("aria-label")).toBe("r1c1");
  });

  it("shows each intro paragraph above the puzzle instead of in the rules reference", () => {
    const root = mount({
      intro: ["A story about the house.", "Place each person on a free square."],
      rules: ["Reference: every person uses a different row and column."],
    });
    const intro = root.querySelector<HTMLElement>(".puzzle-intro")!;
    const layout = root.querySelector<HTMLElement>(".layout")!;
    const reference = root.querySelector<HTMLElement>("#section-rules")!;
    expect([...intro.querySelectorAll("p")].map((paragraph) => paragraph.textContent)).toEqual([
      "A story about the house.",
      "Place each person on a free square.",
    ]);
    expect(intro.compareDocumentPosition(layout) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(reference.textContent).not.toContain("A story about the house.");
    expect(reference.textContent).toContain("Reference: every person uses a different row and column.");
  });

  it("keeps loose clues separate from the figure cards", () => {
    const root = mount({
      clueEntries: [
        { id: "a", item: "Ada", text: "Ada and Bo.", sources: ["clue:1"] },
        { id: "b", text: "Another reference.", sources: ["clue:2"] },
      ],
      headings: { other_clues: "Overige aanwijzingen" },
    });
    expect(root.querySelector(".figure-entries h3")?.textContent).toBe("Overige aanwijzingen");
    expect(root.querySelectorAll(".figure-entries > .entry-clues li")[0].textContent).toBe("Another reference.");
    expect(root.querySelector('.panel-section[data-tab="rules"]')?.textContent).not.toContain("The figures");
  });

  it("combines objects, board symbols, roles and attributes into one details list", () => {
    const root = mount({
      clueEntries: [],
      combineExtras: true,
      rules: ["Place each figure on a free cell."],
      headings: { rules_title: "Spelregels", extras: "Bijzonderheden" },
      attributes: [{ name: "Vrouw", text: "Ada en Bo" }],
      roles: [{ name: "Dader", text: "precies één persoon" }],
      objects: [{ name: "Boom", text: "hier kan niemand staan", svg: '<svg viewBox="0 0 1 1"><circle r="1"/></svg>' }],
      key: [{ name: "Poort", text: "een markering", svg: '<svg viewBox="0 0 1 1"><path d="M0 0"/></svg>' }],
    });
    const rules = root.querySelector<HTMLElement>("#section-rules")!;
    const extras = root.querySelector<HTMLElement>("#section-extras")!;
    const tab = root.querySelector<HTMLButtonElement>("#tab-extras")!;
    expect(rules.textContent).toContain("Place each figure");
    expect(rules.textContent).not.toMatch(/Boom|Vrouw|Dader|Poort/);
    expect(tab.textContent).toBe("Bijzonderheden");
    expect(tab.getAttribute("aria-controls")).toBe(extras.id);
    expect(root.querySelector("#tab-objects, #tab-key")).toBeNull();
    tab.click();
    expect(tab.getAttribute("aria-selected")).toBe("true");
    expect(extras.classList.contains("active")).toBe(true);
    expect(extras.querySelectorAll("dl")).toHaveLength(1);
    expect(extras.textContent).toMatch(/Vrouw.*Ada en Bo.*Dader.*precies één persoon.*Poort.*een markering.*Boom.*hier kan niemand staan/);
    expect(extras.querySelector("svg circle")).not.toBeNull();
    expect(extras.querySelector("svg path")).not.toBeNull();
    tab.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
    expect(document.activeElement?.id).toBe("tab-solution");
    document.activeElement?.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
    expect(document.activeElement?.id).toBe("tab-extras");
    tab.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
    expect(document.activeElement?.id).toBe("tab-rules");
  });

  it("shows a details tab for board symbols even without objects", () => {
    const root = mount({
      combineExtras: true,
      key: [{ name: "Point", text: "fountain", svg: '<svg viewBox="0 0 1 1"><circle r="1"/></svg>' }],
    });
    expect(root.querySelector(".panel.with-details #tab-extras")).not.toBeNull();
    expect(root.querySelector("#section-extras")?.textContent).toContain("fountain");
    expect(root.querySelector("#section-extras svg circle")).not.toBeNull();
  });

  it("does not add an empty details tab", () => {
    const root = mount({ combineExtras: true });
    expect(root.querySelector("#tab-extras")).toBeNull();
  });

  it("moves focus between clue and rule tabs with the keyboard", () => {
    const root = mount({ clueEntries: [] });
    const tabs = root.querySelectorAll<HTMLButtonElement>('[role="tab"]');
    expect(tabs[0].tabIndex).toBe(0);
    tabs[0].dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
    expect(document.activeElement).toBe(tabs[1]);
    expect(tabs[1].getAttribute("aria-selected")).toBe("true");
    expect(tabs[0].tabIndex).toBe(-1);
    expect(root.querySelector(`#${tabs[1].getAttribute("aria-controls")}`)?.getAttribute("role")).toBe("tabpanel");
    tabs[1].dispatchEvent(new KeyboardEvent("keydown", { key: "Home", bubbles: true }));
    expect(document.activeElement).toBe(tabs[0]);
  });

  describe("solution steps", () => {
    const steps = {
      paragraphs: ["**Singles.** **r1c1 = Ada** (the only *free* square)", "Then <b>Bo</b> = r2c2."],
      complete: true,
    };

    it("puts them in a last tab behind a spoiler warning, even without other details", () => {
      const root = mount({ family: "sudoku", solutionSteps: steps });
      const tabs = [...root.querySelectorAll<HTMLButtonElement>('[role="tab"]')];
      expect(root.querySelector(".panel.with-details")).not.toBeNull();
      expect(tabs.map((tab) => tab.id)).toEqual(["tab-rules", "tab-solution"]);
      expect(tabs[1].textContent).toBe("Solution steps");
      const solution = root.querySelector<HTMLElement>("#section-solution")!;
      expect(tabs[0].getAttribute("aria-selected")).toBe("true");
      expect(solution.classList.contains("active")).toBe(false);
      tabs[1].click();
      expect(solution.classList.contains("active")).toBe(true);
      const first = solution.querySelector(".solution-steps")!.firstElementChild!;
      expect(first.className).toBe("spoiler");
      expect(first.textContent).toMatch(/^Spoiler/);
      const items = solution.querySelectorAll("li");
      expect(items).toHaveLength(2);
      expect(items[0].querySelector("strong")?.textContent).toBe("Singles.");
      expect(items[0].querySelector("em")?.textContent).toBe("free");
      // Puzzle-authored text is never read as HTML.
      expect(items[1].querySelector("b")).toBeNull();
      expect(items[1].textContent).toBe("Then <b>Bo</b> = r2c2.");
    });

    it("is the last tab after clues, rules and details", () => {
      const root = mount({
        combineExtras: true,
        clueEntries: [],
        key: [{ name: "Point", text: "fountain" }],
        solutionSteps: steps,
      });
      const ids = [...root.querySelectorAll('[role="tab"]')].map((tab) => tab.id);
      expect(ids).toEqual(["tab-clues", "tab-rules", "tab-extras", "tab-solution"]);
    });

    it("never presents incomplete steps as a full solution", () => {
      const root = mount({ language: "nl", solutionSteps: { ...steps, complete: false } });
      const solution = root.querySelector<HTMLElement>("#section-solution")!;
      expect(root.querySelector("#tab-solution")?.textContent).toBe("Oplossingsstappen");
      expect(solution.textContent).toContain("leiden niet tot de hele oplossing");
    });

    it("says so when an older bundle has none", () => {
      const root = mount();
      expect(root.querySelector("#section-solution")?.textContent).toContain(
        "No solution steps are available",
      );
      expect(root.querySelector("#section-solution .spoiler")).toBeNull();
    });

    it("leaves the board and progress alone when read", () => {
      const root = mount({ solutionSteps: steps });
      const before = localStorage.length;
      root.querySelector<HTMLButtonElement>("#tab-solution")!.click();
      expect(root.querySelectorAll(".palette .tool.used")).toHaveLength(0);
      expect(localStorage.length).toBe(before);
    });
  });

  it("crosses the person that is on the board", () => {
    const root = mount();
    expect(root.querySelectorAll(".tool.used")).toHaveLength(0);
    press(root, "ArrowRight");
    press(root, "Enter");
    const used = [...root.querySelectorAll(".palette .tool.used")];
    expect(used).toHaveLength(1);
    expect(used[0].textContent).toContain("Ada");
    expect(used[0].querySelectorAll(".used-cross line")).toHaveLength(2);
  });

  it("crosses a person already placed as a given", () => {
    const root = mount({ givens: { r1c1: "Bo" } });
    const used = [...root.querySelectorAll(".palette .tool.used")];
    expect(used).toHaveLength(1);
    expect(used[0].textContent).toContain("Bo");
  });

  it("draws the symbols supplied with the board key", () => {
    const root = mount({
      key: [{ name: "Point", text: "fountain", svg: '<svg viewBox="0 0 1 1"><circle r="1"/></svg>' }],
    });
    const key = root.querySelector('.panel-section[data-tab="key"]');
    expect(key?.querySelector("dt .icon svg circle")).not.toBeNull();
    expect(key?.textContent).toContain("fountain");
  });

  it("drops the cross when auto-mark is switched off", () => {
    const root = mount();
    press(root, "ArrowRight");
    press(root, "Enter");
    const auto = root.querySelector<HTMLInputElement>(".assist-controls .auto input");
    if (!auto) throw new Error("no auto-mark switch");
    auto.checked = false;
    auto.dispatchEvent(new Event("change"));
    expect(root.querySelectorAll(".tool.used")).toHaveLength(0);
    expect(auto.checked).toBe(false);
  });

  it("never crosses an item the board may hold more than once", () => {
    const root = mount({ placement: { perCell: 1, blocked: [] } });
    press(root, "ArrowRight");
    press(root, "Enter");
    expect(root.querySelectorAll(".tool.used")).toHaveLength(0);
  });

  it("shows a completed cage warning after committing the move", () => {
    const root = mount({
      family: "calcudoku",
      palette: ["1", "2"].map((id) => ({ id, label: id, symbol: id })),
      autoMark: { default: true, mark: "cross", onPlace: [] },
      status: [{
        kind: "cage", cells: ["r1c1", "r2c1"], op: "+", target: 4, label: "4+",
      }],
    });
    press(root, "ArrowRight");
    press(root, "1");
    press(root, "ArrowDown");
    press(root, "2");
    expect(root.querySelector(".verdict")?.textContent).toContain("makes 3 instead of 4");
    expect(root.querySelector(".clue-status.broken")).not.toBeNull();
  });

  it("prefers a specific exceeded-line warning to a generic peer conflict", () => {
    const root = mount({
      family: "tents",
      palette: [{ id: "tent", label: "Tent", symbol: "T" }],
      placement: { perCell: 1, blocked: [] },
      peers: [{ cells: ["r1c1", "r1c2"] }],
      status: [{
        kind: "count", anchor: "row-0", cells: ["r1c1", "r1c2"], item: "tent", target: 1,
      }],
    });
    press(root, "ArrowRight");
    press(root, "Enter");
    press(root, "ArrowRight");
    press(root, "Enter");
    expect(root.querySelector(".verdict")?.textContent).toBe("r1c2: row 1 allows only 1.");
  });
});

describe("mineCounter", () => {
  it("counts placed mines, ignores crosses, and flags an over-total count", () => {
    const bundle = { language: "en", totals: { mine: 2 } };
    expect(mineCounter(bundle, { placed: { r1c1: "mine" } })).toEqual({
      text: "Mines: 1 / 2",
      overLimit: false,
    });
    expect(mineCounter(bundle, { placed: { r1c1: "mine", r1c2: "mine" } })).toEqual({
      text: "Mines: 2 / 2",
      overLimit: false,
    });
    expect(mineCounter(bundle, { placed: { r1c1: "mine", r1c2: "mine", r1c3: "mine" } })).toEqual({
      text: "Mines: 3 / 2",
      overLimit: true,
    });
    expect(mineCounter({ language: "nl", totals: { mine: 1 } }, { placed: {} })).toEqual({
      text: "Mijnen: 0 / 1",
      overLimit: false,
    });
    expect(mineCounter({ language: "en" }, { placed: {} })).toBeNull();
  });
});

describe("room assignment", () => {
  const BOARD = `<svg viewBox="0 0 200 100"><g class="cells">
    <rect class="cell" id="r1c1" x="0" y="0" width="100" height="100"/>
    <rect class="cell" id="r1c2" x="100" y="0" width="100" height="100"/>
  </g></svg>`;

  function bundle(overrides: Partial<Bundle> = {}): Bundle {
    return {
      schema: 5,
      id: "rooms-play",
      family: "rooms",
      title: "Two rooms",
      grade: "single",
      deductive: true,
      static: "rooms-play.svg",
      license: "",
      language: "en",
      size: [1, 2],
      playable: true,
      placement: { blocked: [] },
      givens: {},
      solution: { Ada: "a", Ben: "b" },
      rules: [],
      clues: ["Ada is in the left room.", "Ben is in the right room."],
      key: [],
      question: "Who is where?",
      assign: {
        items: [
          { id: "Ada", label: "Ada", symbol: "Ad" },
          { id: "Ben", label: "Ben", symbol: "Be" },
        ],
        targets: [
          {
            id: "a", label: "Left room", capacity: 1, box: [0, 0, 100, 100],
            cells: ["r1c1"], slots: [[30, 60, 20]],
          },
          {
            id: "b", label: "Right room", capacity: 2, box: [100, 0, 100, 100],
            cells: ["r1c2"], slots: [[130, 60, 20], [154, 60, 20]],
          },
        ],
        instructions: "Choose a person, then a room.",
      },
      ...overrides,
    };
  }

  function mount(overrides: Partial<Bundle> = {}): HTMLElement {
    const root = document.createElement("main");
    document.body.append(root);
    new PuzzleView(bundle(overrides), BOARD).render(root);
    return root;
  }

  function press(root: HTMLElement, key: string): void {
    const board = root.querySelector<HTMLElement>(".board");
    if (!board) throw new Error("no board");
    board.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
  }

  beforeEach(() => {
    localStorage.clear();
    document.body.replaceChildren();
  });

  it("assigns a person to a room and checks the solution", () => {
    const root = mount();
    const tray = root.querySelector<HTMLElement>(".assign-tray")!;
    expect(tray.querySelectorAll("button")).toHaveLength(2);
    tray.querySelector<HTMLButtonElement>('[data-item="Ada"]')!.click();
    root.querySelector<SVGElement>('[data-room="a"]')!.dispatchEvent(new Event("click", { bubbles: true }));
    expect(root.querySelector(".assign-chips")?.textContent).toContain("Ad");
    expect(root.querySelector('[data-room="a"]')?.getAttribute("aria-label")).toContain("1/1");

    tray.querySelector<HTMLButtonElement>('[data-item="Ben"]')!.click();
    root.querySelector<SVGElement>('[data-room="b"]')!.dispatchEvent(new Event("click", { bubbles: true }));
    root.querySelector<HTMLButtonElement>(".controls .primary")!.click();
    expect(root.querySelector(".verdict")?.textContent).toContain("Solved!");
  });

  it("accepts over-capacity moves and warns only with warnings on", () => {
    const root = mount({
      assign: {
        ...bundle().assign!,
        targets: [
          { id: "a", label: "Left room", capacity: 1, box: [0, 0, 100, 100], cells: ["r1c1"], slots: [[30, 60, 20]] },
          { id: "b", label: "Right room", capacity: 1, box: [100, 0, 100, 100], cells: ["r1c2"], slots: [[130, 60, 20]] },
        ],
      },
    });
    const tray = root.querySelector<HTMLElement>(".assign-tray")!;
    tray.querySelector<HTMLButtonElement>('[data-item="Ada"]')!.click();
    root.querySelector<SVGElement>('[data-room="b"]')!.dispatchEvent(new Event("click", { bubbles: true }));
    expect(root.querySelector(".verdict")?.textContent).toBe("");
    tray.querySelector<HTMLButtonElement>('[data-item="Ben"]')!.click();
    root.querySelector<SVGElement>('[data-room="b"]')!.dispatchEvent(new Event("click", { bubbles: true }));
    expect(root.querySelector(".verdict")?.textContent).toContain("its capacity is 1");
    expect(root.querySelectorAll(".assign-chip")).toHaveLength(2);

    const [auto, warnings] = root.querySelectorAll<HTMLInputElement>(".assist-controls input");
    auto.checked = false;
    auto.dispatchEvent(new Event("change"));
    expect(root.querySelector(".verdict")?.textContent).toContain("its capacity is 1");
    warnings.checked = false;
    warnings.dispatchEvent(new Event("change"));
    expect(root.querySelector(".verdict")?.textContent).toBe("");
    tray.querySelector<HTMLButtonElement>('[data-item="Ben"]')!.click();
    root.querySelector<SVGElement>('[data-room="a"]')!.dispatchEvent(new Event("click", { bubbles: true }));
    tray.querySelector<HTMLButtonElement>('[data-item="Ben"]')!.click();
    root.querySelector<SVGElement>('[data-room="b"]')!.dispatchEvent(new Event("click", { bubbles: true }));
    expect(root.querySelector(".verdict")?.textContent).toBe("");
    expect(root.querySelectorAll(".assign-chip")).toHaveLength(2);

    root.querySelector<HTMLButtonElement>(".controls .primary")!.click();
    const result = root.querySelector(".verdict")?.textContent;
    expect(result).toBeTruthy();
    warnings.checked = true;
    warnings.dispatchEvent(new Event("change"));
    expect(root.querySelector(".verdict")?.textContent).toBe(result);
  });

  it("supports room selection, number keys, delete and undo", () => {
    const root = mount();
    const room = root.querySelector<SVGElement>('[data-room="a"]')!;
    room.dispatchEvent(new FocusEvent("focus"));
    press(root, "1");
    expect(root.querySelector(".assign-chips")?.textContent).toContain("Ad");
    room.dispatchEvent(new FocusEvent("focus"));
    press(root, "Delete");
    expect(root.querySelector(".assign-chips")?.textContent).not.toContain("Ad");
    root.querySelector<HTMLElement>(".board")!.dispatchEvent(
      new KeyboardEvent("keydown", { key: "z", ctrlKey: true, bubbles: true }),
    );
    expect(root.querySelector(".assign-chips")?.textContent).toContain("Ad");
  });

  it("offers the shared controls without revealing an answer on the board", () => {
    const root = mount();
    expect([...root.querySelectorAll(".controls button")].map((button) => button.textContent))
      .toEqual(["Undo", "Redo", "Clear", "Check"]);
    expect([...root.querySelectorAll(".assist-controls label")].map((label) => label.textContent?.trim()))
      .toEqual(["Auto-mark", "Warnings"]);
  });
});

describe("links board", () => {
  // A lattice whose clue cells tile the board, plus one line target between two
  // lattice points; the points are drawn as `node` targets, as the exporter does.
  const BOARD = `<svg viewBox="0 0 100 100"><g data-clue="island-r1c2"><ellipse cx="75" cy="25" rx="10" ry="10"/></g><g class="cells">
    <rect class="cell" id="r1c1" x="0" y="0" width="50" height="50"/>
    <rect class="cell" id="r1c2" x="50" y="0" width="50" height="50"/>
    <rect class="node" id="p1c1" x="-5" y="-5" width="10" height="10"/>
    <rect class="node" id="p1c2" x="45" y="-5" width="10" height="10"/>
  </g></svg>`;

  function bundle(overrides: Partial<Bundle> = {}): Bundle {
    return {
      schema: 5,
      id: "lattice-play",
      family: "lattice",
      title: "One line",
      grade: "single",
      deductive: true,
      static: "lattice-play.svg",
      license: "",
      language: "en",
      size: [2, 2],
      playable: true,
      palette: [{ id: "1", label: "Line", symbol: "─" }],
      placement: { blocked: [] },
      givens: {},
      solution: { h1c1: "1" },
      rules: [],
      clues: [],
      key: [],
      question: "",
      links: {
        nodes: [{ id: "p1c1" }, { id: "p1c2" }],
        segments: [{
          id: "h1c1",
          endpoints: ["p1c1", "p1c2"],
          values: ["0", "1"],
          drawings: { "1": '<svg viewBox="0 0 100 100"><line x1="0" y1="0" x2="50" y2="0"/></svg>' },
          target: [0, 0, 50, 0],
          hitWidth: 20,
          conflicts: [],
        }],
        instructions: "Tap a grid line to draw it.",
      },
      ...overrides,
    };
  }

  function mount(overrides: Partial<Bundle> = {}): HTMLElement {
    const root = document.createElement("main");
    document.body.append(root);
    new PuzzleView(bundle(overrides), BOARD).render(root);
    return root;
  }

  function press(root: HTMLElement, key: string): void {
    const board = root.querySelector<HTMLElement>(".board");
    if (!board) throw new Error("no board");
    board.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
  }

  beforeEach(() => {
    localStorage.clear();
    document.body.replaceChildren();
  });

  it("reaches a line through the clue cells that cover the board", () => {
    const root = mount();
    const clue = root.querySelector<SVGRectElement>("#r1c1")!;
    // Decoration, not a target: otherwise every tap on a line hits a clue cell.
    expect(clue.getAttribute("pointer-events")).toBe("none");
    expect(clue.hasAttribute("tabindex")).toBe(false);
    expect(clue.hasAttribute("role")).toBe(false);

    const target = root.querySelector<SVGRectElement>('[data-segment="h1c1"]')!;
    expect(target.getAttribute("tabindex")).toBe("0");

    target.dispatchEvent(new Event("click", { bubbles: true }));
    expect(target.getAttribute("aria-pressed")).toBe("true");
    expect(JSON.parse(localStorage.getItem("hrp:v1:lattice-play") ?? "{}").placed).toEqual({ h1c1: "1" });

    target.dispatchEvent(new Event("click", { bubbles: true }));
    expect(target.getAttribute("aria-pressed")).toBe("false");
    expect(JSON.parse(localStorage.getItem("hrp:v1:lattice-play") ?? "{}").placed).toEqual({});
  });

  it("never rings a clue cell as a selected node", () => {
    const root = mount();
    root.querySelector<SVGRectElement>("#r1c1")!
      .dispatchEvent(new Event("click", { bubbles: true }));
    expect(root.querySelector(".overlay .node-selected")).toBeNull();
  });

  it("draws and erases the focused line from the keyboard", () => {
    const root = mount();
    const target = root.querySelector<SVGRectElement>('[data-segment="h1c1"]')!;
    target.dispatchEvent(new FocusEvent("focusin", { bubbles: true }));
    expect(root.querySelector(".overlay .segment-selected")).not.toBeNull();

    press(root, "1");
    expect(target.getAttribute("aria-pressed")).toBe("true");
    press(root, "0");
    expect(target.getAttribute("aria-pressed")).toBe("false");
  });

  it("keeps node cells selectable on a node-and-corridor board", () => {
    const root = mount({
      family: "islands",
      autoMark: { default: true, mark: "cross", onPlace: [] },
      links: {
        nodes: [{ id: "r1c1", total: 2 }, { id: "r1c2", total: 1, anchor: "island-r1c2" }],
        segments: [{
          id: "r1c1-r1c2",
          endpoints: ["r1c1", "r1c2"],
          values: ["0", "1"],
          drawings: { "1": '<svg viewBox="0 0 100 100"><line x1="0" y1="0" x2="100" y2="0"/></svg>' },
          target: [25, 25, 75, 25],
          hitWidth: 20,
          conflicts: [],
        }],
      },
    });
    const island = root.querySelector<SVGRectElement>("#r1c1")!;
    expect(island.hasAttribute("pointer-events")).toBe(false);
    expect(island.getAttribute("tabindex")).toBe("0");
    expect(island.getAttribute("aria-label")).toBe("r1c1: 2");

    island.dispatchEvent(new Event("click", { bubbles: true }));
    expect(root.querySelector(".overlay .node-selected")).not.toBeNull();

    root.querySelector('[data-segment="r1c1-r1c2"]')!
      .dispatchEvent(new Event("click", { bubbles: true }));
    const met = root.querySelector("#r1c2")!;
    const glyph = root.querySelector('[data-clue="island-r1c2"]')!;
    expect(met.getAttribute("aria-label")).toBe("r1c2: 1");
    expect(met.getAttribute("aria-description")).toContain("target met");
    expect(glyph.getAttribute("data-clue-status")).toBe("met");

    const auto = root.querySelector<HTMLInputElement>(".assist-controls .auto input")!;
    auto.checked = false;
    auto.dispatchEvent(new Event("change"));
    expect(met.getAttribute("aria-label")).toBe("r1c2: 1");
    expect(met.hasAttribute("aria-description")).toBe(false);
    expect(glyph.hasAttribute("data-clue-status")).toBe(false);
  });
});

describe("joined pieces and clashes", () => {
  const BOARD = `<svg viewBox="0 0 100 100"><g class="cells">
    <rect class="cell" id="r1c1" x="0" y="0" width="50" height="50"/>
    <rect class="cell" id="r1c2" x="50" y="0" width="50" height="50"/>
    <rect class="cell" id="r2c1" x="0" y="50" width="50" height="50"/>
    <rect class="cell" id="r2c2" x="50" y="50" width="50" height="50"/>
  </g><g class="above"><text data-clue="row-0">2</text></g></svg>`;
  const shape = (name: string) =>
    `<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" data-shape="${name}">` +
    `<circle cx="32" cy="32" r="20"/></svg>`;

  function bundle(): Bundle {
    return {
      schema: 3, id: "ships", family: "not-a-hardcoded-family", title: "Ships",
      grade: "single", deductive: true, static: "ships.svg", license: "",
      language: "en", size: [2, 2], playable: true,
      palette: [{ id: "ship", label: "Ship", symbol: "■", svg: shape("plain") }],
      placement: { perCell: 1, blocked: [] },
      autoMark: { default: true, mark: "cross", onPlace: [] },
      peers: [{ cells: ["r1c1", "r1c2"], items: ["ship"], description: "ships do not touch" }],
      status: [{
        kind: "count", anchor: "row-0", cells: ["r1c1", "r1c2"], item: "ship", target: 2,
      }],
      joins: [{
        item: "ship",
        shapes: {
          single: shape("single"), middle: shape("middle"), north: shape("north"),
          south: shape("south"), east: shape("east"), west: shape("west"),
        },
      }],
      givens: {}, solution: {}, rules: [], clues: [], key: [], question: "",
    };
  }

  function mount(): HTMLElement {
    const root = document.createElement("main");
    document.body.append(root);
    new PuzzleView(bundle(), BOARD).render(root);
    return root;
  }

  function place(root: HTMLElement, ...cells: string[]): void {
    [...root.querySelectorAll<HTMLButtonElement>(".palette button")]
      .find((button) => button.textContent?.includes("Ship"))!
      .click();
    for (const cell of cells) {
      const node = root.querySelector<SVGRectElement>(`#${cell}`)!;
      const hit = vi.spyOn(document, "elementFromPoint").mockReturnValue(node);
      for (const type of ["pointerdown", "pointerup"]) {
        node.dispatchEvent(new PointerEvent(type, {
          bubbles: true, pointerId: 1, pointerType: "mouse", button: 0,
        }));
      }
      hit.mockRestore();
    }
  }

  beforeEach(() => {
    localStorage.clear();
    document.body.replaceChildren();
  });

  it("draws a lone piece whole and a pair with the right caps", () => {
    const lone = mount();
    place(lone, "r2c2");
    expect(lone.querySelector('[data-join="single"]')).not.toBeNull();
    // The palette still offers one plain square.
    expect(lone.querySelector<SVGElement>(".palette button svg")?.getAttribute("data-shape"))
      .toBe("plain");

    localStorage.clear();
    document.body.replaceChildren();
    const pair = mount();
    place(pair, "r1c1", "r1c2");
    expect(pair.querySelector('[data-join="west"]')).not.toBeNull();
    expect(pair.querySelector('[data-join="east"]')).not.toBeNull();
  });

  it("rings touching pieces in red while Auto-mark is on", () => {
    const root = mount();
    place(root, "r1c1", "r1c2");
    const clash = root.querySelector(".overlay .clash");
    expect(clash).not.toBeNull();
    expect(clash?.querySelector("title")?.textContent).toBe(
      "These two pieces conflict (ships do not touch).",
    );
    const toggle = root.querySelector<HTMLInputElement>(".assist-controls input")!;
    expect(toggle.checked).toBe(true);
    toggle.checked = false;
    toggle.dispatchEvent(new Event("change"));
    expect(root.querySelector(".overlay .clash")).toBeNull();
  });

  it("drops a cancelled press at once, with the clue colours back in step", () => {
    const root = mount();
    place(root, "r1c1", "r1c2");
    const glyph = root.querySelector('[data-clue="row-0"]')!;
    expect(glyph.getAttribute("data-clue-status")).toBe("met");

    // Cross one ship with a long press, then cancel it: the preview must go and the
    // row must read met again without waiting for another gesture.
    [...root.querySelectorAll<HTMLButtonElement>(".palette button")]
      .find((button) => button.textContent?.includes("Cross"))!
      .click();
    const cell = root.querySelector<SVGRectElement>("#r1c1")!;
    const hit = vi.spyOn(document, "elementFromPoint").mockReturnValue(cell);
    cell.dispatchEvent(new PointerEvent("pointerdown", {
      bubbles: true, pointerId: 7, pointerType: "touch", button: 0,
    }));
    expect(root.querySelector(".overlay .piece")).not.toBeNull();
    cell.dispatchEvent(new PointerEvent("pointercancel", {
      bubbles: true, pointerId: 7, pointerType: "touch", button: 0,
    }));
    hit.mockRestore();
    expect(root.querySelectorAll(".overlay .piece")).toHaveLength(2);
    expect(glyph.getAttribute("data-clue-status")).toBe("met");
  });
});


describe("printed signs", () => {
  const BOARD = `<svg viewBox="0 0 100 100"><g class="cells">
    <rect class="cell" id="r1c1" x="0" y="0" width="50" height="50"/>
    <rect class="cell" id="r1c2" x="50" y="0" width="50" height="50"/>
  </g><g class="above"><g class="sign" data-clue="sign-0"><path d="M60 20L70 30L60 40"/></g></g></svg>`;

  function bundle(): Bundle {
    return {
      schema: 3, id: "signs", family: "not-a-hardcoded-family", title: "Signs",
      grade: "single", deductive: true, static: "signs.svg", license: "",
      language: "en", size: [1, 2], playable: true,
      palette: [{ id: "1", label: "1", symbol: "1" }, { id: "2", label: "2", symbol: "2" }],
      placement: { perCell: 1, blocked: [] },
      autoMark: { default: true, mark: "cross", onPlace: [] },
      status: [{ kind: "pair", cells: ["r1c1", "r1c2"], op: "less", anchor: "sign-0" }],
      givens: {}, solution: {}, rules: [], clues: [], key: [], question: "",
    };
  }

  function place(root: HTMLElement, digit: string, cell: string): void {
    [...root.querySelectorAll<HTMLButtonElement>(".palette button")]
      .find((button) => button.textContent === digit)!
      .click();
    const node = root.querySelector<SVGRectElement>(`#${cell}`)!;
    const hit = vi.spyOn(document, "elementFromPoint").mockReturnValue(node);
    for (const type of ["pointerdown", "pointerup"]) {
      node.dispatchEvent(new PointerEvent(type, {
        bubbles: true, pointerId: 1, pointerType: "mouse", button: 0,
      }));
    }
    hit.mockRestore();
  }

  it("marks a sign green while its digits keep it and red while they break it", () => {
    const root = document.createElement("main");
    document.body.append(root);
    new PuzzleView(bundle(), BOARD).render(root);
    const sign = root.querySelector('[data-clue="sign-0"]')!;
    expect(sign.hasAttribute("data-clue-status")).toBe(false);

    place(root, "1", "r1c1");
    expect(sign.hasAttribute("data-clue-status")).toBe(false);
    place(root, "2", "r1c2");
    expect(sign.getAttribute("data-clue-status")).toBe("met");
    expect(sign.getAttribute("aria-description")).toBe("Sign holds");

    place(root, "2", "r1c1");
    expect(sign.getAttribute("data-clue-status")).toBe("broken");
    expect(sign.getAttribute("aria-description")).toBe("Sign broken");
  });
});

describe("celebration", () => {
  const GRID_BOARD = `<svg viewBox="0 0 100 100"><g class="cells">
    <rect class="cell" id="r1c1" x="0" y="0" width="50" height="50"/>
    <rect class="cell" id="r1c2" x="50" y="0" width="50" height="50"/>
  </g></svg>`;

  const ROOM_BOARD = `<svg viewBox="0 0 200 100"><g class="cells">
    <rect class="cell" id="r1c1" x="0" y="0" width="100" height="100"/>
    <rect class="cell" id="r1c2" x="100" y="0" width="100" height="100"/>
  </g></svg>`;

  const LINK_BOARD = `<svg viewBox="0 0 100 100"><g class="cells">
    <rect class="cell" id="r1c1" x="0" y="0" width="50" height="50"/>
    <rect class="cell" id="r1c2" x="50" y="0" width="50" height="50"/>
    <rect class="node" id="p1c1" x="-5" y="-5" width="10" height="10"/>
    <rect class="node" id="p1c2" x="45" y="-5" width="10" height="10"/>
  </g></svg>`;

  function grid(overrides: Partial<Bundle> = {}): Bundle {
    return {
      schema: 3,
      id: "celebrate-grid",
      family: "pattern",
      title: "One square",
      grade: "single",
      deductive: true,
      static: "one-square.svg",
      license: "",
      language: "en",
      size: [2, 2],
      playable: true,
      palette: [
        { id: "Ada", label: "Ada", symbol: "A" },
        { id: "Bo", label: "Bo", symbol: "B" },
      ],
      placement: { perItem: 1, perCell: 1, blocked: [] },
      givens: {},
      solution: { r1c1: "Ada" },
      rules: [],
      clues: [],
      key: [],
      question: "",
      ...overrides,
    };
  }

  function room(overrides: Partial<Bundle> = {}): Bundle {
    return {
      ...grid(),
      id: "celebrate-rooms",
      family: "rooms",
      title: "Two rooms",
      size: [1, 2],
      palette: [],
      placement: { blocked: [] },
      solution: { Ada: "a", Ben: "b" },
      clues: ["Ada is in the left room.", "Ben is in the right room."],
      question: "Who is where?",
      assign: {
        items: [
          { id: "Ada", label: "Ada", symbol: "Ad" },
          { id: "Ben", label: "Ben", symbol: "Be" },
        ],
        targets: [
          { id: "a", label: "Left room", capacity: 1, box: [0, 0, 100, 100], cells: ["r1c1"], slots: [[30, 60, 20]] },
          { id: "b", label: "Right room", capacity: 1, box: [100, 0, 100, 100], cells: ["r1c2"], slots: [[130, 60, 20]] },
        ],
      },
      ...overrides,
    };
  }

  function link(overrides: Partial<Bundle> = {}): Bundle {
    return {
      ...grid(),
      id: "celebrate-links",
      family: "lattice",
      title: "One line",
      palette: [{ id: "1", label: "Line", symbol: "─" }],
      placement: { blocked: [] },
      solution: { h1c1: "1" },
      links: {
        nodes: [{ id: "p1c1" }, { id: "p1c2" }],
        segments: [{
          id: "h1c1",
          endpoints: ["p1c1", "p1c2"],
          values: ["0", "1"],
          drawings: { "1": '<svg viewBox="0 0 100 100"><line x1="0" y1="0" x2="50" y2="0"/></svg>' },
          target: [0, 0, 50, 0],
          hitWidth: 20,
          conflicts: [],
        }],
        instructions: "Tap a grid line to draw it.",
      },
      ...overrides,
    };
  }

  function mount(bundle: Bundle, board: string, next?: { id: string; title: string }): HTMLElement {
    const root = document.createElement("main");
    document.body.append(root);
    new PuzzleView(bundle, board, next ? { next } : {}).render(root);
    return root;
  }

  function clickCell(root: HTMLElement, id: string): void {
    const cell = root.querySelector<SVGRectElement>(`#${id}`)!;
    const hit = vi.spyOn(document, "elementFromPoint").mockReturnValue(cell);
    for (const type of ["pointerdown", "pointerup"]) {
      cell.dispatchEvent(new PointerEvent(type, {
        bubbles: true, pointerId: 1, pointerType: "mouse", button: 0,
      }));
    }
    hit.mockRestore();
  }

  function clickSegment(root: HTMLElement, id: string): void {
    root.querySelector(`[data-segment="${id}"]`)!.dispatchEvent(new Event("click", { bubbles: true }));
  }

  function clickRoom(root: HTMLElement, id: string): void {
    root.querySelector(`[data-room="${id}"]`)!.dispatchEvent(new Event("click", { bubbles: true }));
  }

  function check(root: HTMLElement): void {
    root.querySelector<HTMLButtonElement>(".controls .primary")!.click();
  }

  function clear(root: HTMLElement): void {
    [...root.querySelectorAll<HTMLButtonElement>(".controls button")]
      .find((button) => button.textContent === "Clear")!
      .click();
  }

  function removeBalloons(): void {
    document.querySelector(".balloons")?.remove();
  }

  beforeEach(() => {
    localStorage.clear();
    document.body.replaceChildren();
  });

  it("celebrates the last grid move once and offers the next puzzle", () => {
    const root = mount(grid(), GRID_BOARD, { id: "next", title: "Next case" });
    clickCell(root, "r1c1");
    expect(document.querySelector(".balloons")).not.toBeNull();
    const verdict = root.querySelector<HTMLElement>(".verdict")!;
    expect(verdict.textContent).toContain("Solved!");
    expect(verdict.firstElementChild?.className).toBe("greeting");
    expect(verdict.querySelector(".greeting")?.textContent).toBeTruthy();
    const next = verdict.querySelector<HTMLAnchorElement>(".verdict-next a")!;
    expect(next.textContent).toBe("Next puzzle");
    expect(next.getAttribute("href")).toBe(new URL("p/next/", document.baseURI).href);

    const greeting = verdict.querySelector(".greeting")!.textContent;
    removeBalloons();
    check(root);
    expect(document.querySelector(".balloons")).toBeNull();
    expect(verdict.querySelector(".greeting")?.textContent).toBe(greeting);
    expect(verdict.textContent).toContain("Solved!");
  });

  it("keeps the solved message while a clue is ticked, and clears it when the board changes", () => {
    const root = mount(grid({ clues: ["Ada goes in the first square."] }), GRID_BOARD);
    clickCell(root, "r1c1");
    const solved = root.querySelector(".verdict")!.textContent;
    const box = root.querySelector<HTMLInputElement>(".clues input[type=checkbox]")!;
    box.checked = true;
    box.dispatchEvent(new Event("change"));
    expect(root.querySelector(".verdict")?.textContent).toBe(solved);
    clear(root);
    expect(root.querySelector(".verdict")?.textContent).toBe("");
  });

  it("stays quiet while the board is wrong and celebrates when the piece is fixed", () => {
    const root = mount(grid(), GRID_BOARD);
    root.querySelector<HTMLButtonElement>('[data-base-title="Bo"]')!.click();
    clickCell(root, "r1c1");
    expect(document.querySelector(".balloons")).toBeNull();
    expect(root.querySelector(".verdict")?.textContent).toBe("");
    root.querySelector<HTMLButtonElement>('[data-base-title="Ada"]')!.click();
    clickCell(root, "r1c1");
    expect(document.querySelector(".balloons")).not.toBeNull();
    expect(root.querySelector(".verdict")?.textContent).toContain("Solved!");
  });

  it("opens a saved solved puzzle quietly", () => {
    localStorage.setItem("hrp:v1:celebrate-grid", JSON.stringify({
      placed: { r1c1: "Ada" }, crosses: [], notes: {}, usedClues: [], auto: true, warnings: true,
    }));
    const root = mount(grid(), GRID_BOARD);
    expect(document.querySelector(".balloons")).toBeNull();
    expect(root.querySelector(".verdict")?.textContent).toBe("");
    check(root);
    expect(document.querySelector(".balloons")).toBeNull();
    expect(root.querySelector(".verdict")?.textContent).toContain("Solved!");
  });


  it("links a last puzzle to the whole collection and keeps saved progress", () => {
    const root = mount(grid(), GRID_BOARD);
    clickCell(root, "r1c1");
    const link = root.querySelector<HTMLAnchorElement>(".verdict-next a")!;
    expect(link.textContent).toBe("All puzzles");
    expect(link.getAttribute("href")).toBe("#");
    expect(JSON.parse(localStorage.getItem("hrp:v1:celebrate-grid") ?? "{}").placed).toEqual({ r1c1: "Ada" });
  });

  it("rotates the greeting across puzzles and keeps its place in localStorage", () => {
    const first = mount(grid(), GRID_BOARD);
    clickCell(first, "r1c1");
    const one = first.querySelector(".greeting")!.textContent;
    document.body.replaceChildren();
    localStorage.removeItem("hrp:v1:celebrate-grid");
    const second = mount(grid({ id: "celebrate-grid-2" }), GRID_BOARD);
    clickCell(second, "r1c1");
    const two = second.querySelector(".greeting")!.textContent;
    expect(one).toBeTruthy();
    expect(two).toBeTruthy();
    expect(two).not.toBe(one);
  });

  it("celebrates the segment that solves a links puzzle and never replays it", () => {
    const root = mount(link(), LINK_BOARD);
    clickSegment(root, "h1c1");
    expect(document.querySelector(".balloons")).not.toBeNull();
    expect(root.querySelector(".verdict")?.textContent).toContain("Solved!");
    removeBalloons();
    clickSegment(root, "h1c1");
    expect(root.querySelector(".verdict")?.textContent).toBe("");
    clickSegment(root, "h1c1");
    expect(document.querySelector(".balloons")).toBeNull();
    check(root);
    expect(root.querySelector(".verdict")?.textContent).toContain("Solved!");
    expect(document.querySelector(".balloons")).toBeNull();
  });

  it("celebrates the assignment that solves a room puzzle, once", () => {
    const root = mount(room(), ROOM_BOARD);
    const tray = root.querySelector<HTMLElement>(".assign-tray")!;
    tray.querySelector<HTMLButtonElement>('[data-item="Ada"]')!.click();
    clickRoom(root, "a");
    expect(document.querySelector(".balloons")).toBeNull();
    tray.querySelector<HTMLButtonElement>('[data-item="Ben"]')!.click();
    clickRoom(root, "b");
    expect(document.querySelector(".balloons")).not.toBeNull();
    expect(root.querySelector(".verdict")?.textContent).toContain("Solved!");
    removeBalloons();
    check(root);
    expect(document.querySelector(".balloons")).toBeNull();
  });
});