// @vitest-environment happy-dom
import { describe, expect, it } from "vitest";
import { candidateStrikes, feedbackMarks, feedbackMeters, warningReasons } from "./feedback";
import { emptyState, place, setCross, setSegment, toggleNote, usedItems, type Bundle } from "./game";
import type { FeedbackRule } from "./feedback";

const start = (bundle: Bundle) => ({ ...emptyState(bundle), auto: true, warnings: true });

const CELLS = ["r1c1", "r1c2", "r2c1", "r2c2"];

function grid(overrides: Partial<Bundle> = {}): Bundle {
  return {
    schema: 5, id: "feedback-grid", family: "not-a-hardcoded-family", title: "Grid",
    size: [2, 2], grade: "single", deductive: true, static: "grid.svg", license: "",
    language: "en", playable: true, placement: { blocked: [] }, givens: {}, solution: {},
    palette: [{ id: "1", label: "One", symbol: "1" }, { id: "2", label: "Two", symbol: "2" }],
    peers: [{ cells: CELLS, description: "row" }],
    rules: [], clues: [], key: [], question: "",
    ...overrides,
  };
}

describe("warningReasons", () => {
  it("says nothing while Warnings is off", () => {
    const bundle = grid();
    const state = { ...emptyState(bundle), warnings: false, placed: { r1c1: "1", r1c2: "1" } };
    expect(warningReasons(bundle, state)).toEqual([]);
  });

  it("names the duplicate and the exported rule, and nothing else", () => {
    const bundle = grid();
    const state = place(bundle, place(bundle, emptyState(bundle), "r1c1", "1"), "r1c2", "1");
    expect(warningReasons(bundle, state)).toEqual([
      "One appears 2 times in the same group: r1c1, r1c2 (row).",
    ]);
    // A second, different value is not a conflict: the group holds each item once.
    const other = place(bundle, state, "r1c2", "2");
    expect(warningReasons(bundle, other)).toEqual([]);
  });

  it("reads declared items and the puzzle's language", () => {
    const bundle = grid({
      language: "nl",
      peers: [{ cells: CELLS, items: ["2"], description: "kolom" }],
    });
    const state = place(bundle, place(bundle, emptyState(bundle), "r1c1", "2"), "r2c1", "2");
    expect(warningReasons(bundle, state)).toEqual([
      "Two staat 2 keer in dezelfde groep: r1c1, r2c1 (kolom).",
    ]);
    // The same pair of "1"s is outside this group's declared items.
    const ones = place(bundle, place(bundle, emptyState(bundle), "r1c1", "1"), "r2c1", "1");
    expect(warningReasons(bundle, ones)).toEqual([]);
  });

  it("counts a given as an entry but a scribble never", () => {
    const bundle = grid({ givens: { r1c2: "1" } });
    const state = place(bundle, start(bundle), "r1c1", "1");
    expect(warningReasons(bundle, state)).toEqual([
      "One appears 2 times in the same group: r1c1, r1c2 (row).",
    ]);
  });

  it("ignores pencil notes and crosses: scribbles never make a conflict", () => {
    const bundle = grid({ notes: true });
    let state = toggleNote(bundle, emptyState(bundle), "r1c1", "1");
    state = toggleNote(bundle, state, "r1c2", "1");
    state = setCross(bundle, state, "r2c1");
    expect(warningReasons(bundle, state)).toEqual([]);
  });

  it("reports a bridge crossing once and an island over its total", () => {
    const bundle = grid({
      peers: [],
      links: {
        nodes: [{ id: "r1c1", total: 1 }, { id: "r1c2", total: 2 }, { id: "r2c2", total: 1 }],
        segments: [
          {
            id: "a", endpoints: ["r1c1", "r1c2"], values: ["0", "1"], drawings: {},
            target: [0, 0, 1, 0], hitWidth: 1, conflicts: ["b"],
          },
          {
            id: "b", endpoints: ["r1c2", "r2c2"], values: ["0", "1"], drawings: {},
            target: [1, 0, 1, 1], hitWidth: 1, conflicts: ["a"],
          },
        ],
      },
    });
    const joined = setSegment(bundle, setSegment(bundle, emptyState(bundle), "a", "1"), "b", "1");
    expect(warningReasons(bundle, joined)).toEqual(["Connection a crosses b."]);
    // r1c2 then carries two of its one allowed connections.
    expect(warningReasons(bundle, joined).some((reason) => reason.includes("r1c2"))).toBe(false);
    const crowded = grid({
      peers: [],
      links: {
        nodes: [{ id: "r1c1", total: 1 }, { id: "r1c2", total: 1 }],
        segments: [{
          id: "a", endpoints: ["r1c1", "r1c2"], values: ["0", "1", "2"], drawings: {},
          target: [0, 0, 1, 0], hitWidth: 1, conflicts: [],
        }],
      },
    });
    expect(warningReasons(crowded, setSegment(crowded, emptyState(crowded), "a", "2"))).toEqual([
      "r1c1 has 2 connections, more than 1.",
      "r1c2 has 2 connections, more than 1.",
    ]);
  });

  it("warns when a room is full but never blocks it", () => {
    const bundle = grid({
      peers: [],
      palette: [],
      assign: {
        items: [{ id: "Ada", label: "Ada" }, { id: "Ben", label: "Ben" }],
        targets: [{ id: "a", label: "Room A", capacity: 1, box: [0, 0, 10, 10], cells: [] }],
      },
    });
    const state = { ...emptyState(bundle), placed: { Ada: "a", Ben: "a" } };
    expect(warningReasons(bundle, state)).toEqual(["Room A is full (2/1)."]);
  });
});

/** A bundle with only the rules under test: no peer groups, no links. */
function ruled(rules: Record<string, unknown>[], overrides: Partial<Bundle> = {}): Bundle {
  const base = grid({ peers: [], schema: 6, ...overrides });
  const extra = overrides.feedback ?? ({ rules: [] } as Bundle["feedback"]);
  base.feedback = { ...extra, rules: rules as unknown as FeedbackRule[] };
  return base;
}

describe("count rules", () => {
  const walls = {
    kind: "count", cells: ["r1c1", "r1c2"], allowed: [1], label: "Wall r1c1",
    items: ["1"], meter: true, target: 1, at: "r1c1",
  };

  it("shows the current total and names an over-target reason", () => {
    const bundle = ruled([walls]);
    const state = place(bundle, place(bundle, start(bundle), "r1c1", "1"), "r1c2", "1");
    expect(warningReasons(bundle, state)).toEqual(["Wall r1c1: 2 of 1 — over."]);
    expect(feedbackMeters(bundle, state)).toEqual([
      { at: "r1c1", label: "Wall r1c1", text: "2/1", state: "over" },
    ]);
  });

  it("gates meters on Auto-mark and reasons on Warnings, independently", () => {
    const bundle = ruled([walls]);
    const state = place(bundle, place(bundle, start(bundle), "r1c1", "1"), "r1c2", "1");
    expect(feedbackMeters(bundle, { ...state, auto: false })).toEqual([]);
    expect(warningReasons(bundle, { ...state, auto: false })).toEqual(["Wall r1c1: 2 of 1 — over."]);
    expect(warningReasons(bundle, { ...state, warnings: false })).toEqual([]);
    expect(feedbackMeters(bundle, { ...state, warnings: false })).toHaveLength(1);
  });

  it("reports a finished scope that misses its target, and can wait for the full scope", () => {
    const vertex = {
      kind: "count", cells: ["r1c1", "r1c2", "r2c1"], allowed: [0, 2], label: "Point",
      items: ["1"], overOnly: true,
    };
    const bundle = ruled([vertex]);
    const one = place(bundle, start(bundle), "r1c1", "1");
    // One selected edge is still a line being drawn, not a conflict.
    expect(warningReasons(bundle, one)).toEqual([]);
    const two = place(bundle, one, "r1c2", "1");
    expect(warningReasons(bundle, two)).toEqual([]);
    const three = place(bundle, two, "r2c1", "1");
    expect(warningReasons(bundle, three)).toEqual(["Point: 3 of 2 — over."]);

    // A scope only reports a wrong total once every cell of it has an entry.
    const full = ruled([
      { kind: "count", cells: ["r1c1", "r1c2"], allowed: [2], label: "Row 1", items: ["1"] },
    ]);
    const half = place(full, emptyState(full), "r1c1", "1");
    expect(warningReasons(full, half)).toEqual([]);
    const done = place(full, half, "r1c2", "2");
    expect(warningReasons(full, done)).toEqual(["Row 1: 1 instead of 2."]);
  });

  it("never counts pencil notes or crosses as entries", () => {
    const bundle = ruled([{ ...walls, allowed: [0], target: 0 }], { notes: true });
    let state = toggleNote(bundle, start(bundle), "r1c1", "1");
    state = setCross(bundle, state, "r1c2");
    expect(warningReasons(bundle, state)).toEqual([]);
    expect(feedbackMeters(bundle, state)[0].text).toBe("0/0");
  });
});

describe("sum and total rules", () => {
  it("adds weighted cells and only calls a running total too much when it is", () => {
    const rule = {
      kind: "sum", cells: ["r1c1", "r1c2"], weights: [1, 2], target: 3, op: "sum",
      label: "Row 1", meter: true, at: "r1c1",
    };
    const bundle = ruled([rule]);
    const one = place(bundle, start(bundle), "r1c2", "1");
    // A marked cell contributes its own weight, so this is 2 of 3: progress only.
    expect(warningReasons(bundle, one)).toEqual([]);
    expect(feedbackMeters(bundle, one)[0].text).toBe("2/3");
    const done = place(bundle, one, "r1c1", "1");
    expect(warningReasons(bundle, done)).toEqual([]);
    expect(feedbackMeters(bundle, done)[0].state).toBe("at");
    const tight = ruled([{ ...rule, target: 2 }]);
    const over = place(tight, start(tight), "r1c2", "1");
    const full = place(tight, over, "r1c1", "1");
    expect(warningReasons(tight, full)).toEqual(["Row 1: 3 instead of 2."]);
    // A running sum of marked cells may already be too much before the line is full.
    const half = ruled([{ ...rule, target: 1 }]);
    const tooMuch = place(half, start(half), "r1c2", "1");
    expect(warningReasons(half, tooMuch)).toEqual(["Row 1: 2 of 1 — over."]);
  });

  it("keeps a product and a repeated digit for a cage", () => {
    const product = ruled([
      { kind: "sum", cells: ["r1c1", "r1c2"], target: 1, op: "product", label: "Cage 1x", unique: true },
    ]);
    const twice = place(product, place(product, start(product), "r1c1", "1"), "r1c2", "1");
    expect(warningReasons(product, twice)).toEqual(["Cage 1x: 1 appears twice."]);
    const wrong = place(product, place(product, start(product), "r1c1", "2"), "r1c2", "1");
    expect(warningReasons(product, wrong)).toEqual(["Cage 1x: 2 instead of 1."]);
  });

  it("waits for the whole board before stating a global total", () => {
    const bundle = ruled([
      { kind: "total", items: ["2"], target: 1, label: "Ghosts", meter: true, whenFull: true },
    ]);
    const partial = place(bundle, start(bundle), "r1c1", "2");
    expect(feedbackMeters(bundle, partial)).toEqual([]);
    expect(warningReasons(bundle, partial)).toEqual([]);
    let full = partial;
    for (const cell of ["r1c2", "r2c1", "r2c2"]) full = place(bundle, full, cell, "1");
    expect(feedbackMeters(bundle, full)).toEqual([
      { at: undefined, label: "Ghosts", text: "1/1", state: "at" },
    ]);
    expect(warningReasons(bundle, full)).toEqual([]);
  });
});

describe("clue rules that need a complete scope", () => {
  it("counts the towers a full line shows and nothing before that", () => {
    const bundle = ruled([
      { kind: "visibility", cells: ["r1c1", "r1c2"], target: 2, label: "Skyscrapers left 1" },
    ]);
    const half = place(bundle, start(bundle), "r1c1", "1");
    expect(warningReasons(bundle, half)).toEqual([]);
    // 2 then 1: only one tower is visible, so the clue of 2 is wrong.
    const full = place(bundle, start(bundle), "r1c1", "2");
    const both = place(bundle, full, "r1c2", "1");
    expect(warningReasons(bundle, both)).toEqual(["Skyscrapers left 1: 1 instead of 2."]);
    expect(feedbackMeters(bundle, both)[0].text).toBe("1/2");
  });

  it("checks an arrow's bulb, a parity cell and a sandwich sum", () => {
    const arrow = ruled([{ kind: "arrow", cells: ["r1c1", "r1c2"], label: "Arrow r1c1" }]);
    const arrowState = place(arrow, place(arrow, start(arrow), "r1c1", "2"), "r1c2", "1");
    expect(warningReasons(arrow, arrowState)).toEqual(["Arrow r1c1: 1 instead of 2."]);

    const parity = ruled([{ kind: "parity", cells: ["r1c1"], parity: "odd", label: "Odd r1c1" }]);
    expect(warningReasons(parity, place(parity, start(parity), "r1c1", "2"))).toEqual([
      "Odd r1c1: r1c1 holds 2.",
    ]);

    const sandwich = ruled(
      [{ kind: "sandwich", cells: ["r1c1", "r1c2"], target: 2, size: 2, label: "Sandwich 2" }],
      { palette: [{ id: "1", label: "One", symbol: "1" }, { id: "2", label: "Two", symbol: "2" }] },
    );
    // 1 and 2 sit next to each other, so nothing lies between them.
    const side = place(sandwich, place(sandwich, start(sandwich), "r1c1", "1"), "r1c2", "2");
    expect(warningReasons(sandwich, side)).toEqual(["Sandwich 2: 0 instead of 2."]);
  });

  it("compares a completed line's runs", () => {
    const bundle = ruled([{ kind: "runs", cells: ["r1c1", "r1c2"], runs: [1], label: "Row 1" }]);
    const both = place(bundle, place(bundle, start(bundle), "r1c1", "1"), "r1c2", "1");
    expect(warningReasons(bundle, both)).toEqual(["Row 1: runs 2 instead of 1."]);
  });

  it("counts monsters along a filled sightline, honouring the mirrors", () => {
    const bundle = ruled([
      {
        kind: "sight", label: "Sight top 1", target: 1,
        path: [["r1c1", false], ["r2c1", true]],
        seen: { always: ["zombie"], direct: ["vampire"], reflected: ["ghost"] },
      },
    ], { palette: [
      { id: "ghost", label: "Ghost", symbol: "G" },
      { id: "vampire", label: "Vampire", symbol: "V" },
      { id: "zombie", label: "Zombie", symbol: "Z" },
    ] });
    const half = place(bundle, start(bundle), "r1c1", "ghost");
    expect(warningReasons(bundle, half)).toEqual([]);
    // A vampire after a mirror is not seen, and the ghost straight ahead is not either.
    const bentAway = place(bundle, half, "r2c1", "vampire");
    expect(warningReasons(bundle, bentAway)).toEqual(["Sight top 1: 0 instead of 1."]);
    const bent = place(bundle, half, "r2c1", "ghost");
    expect(warningReasons(bundle, bent)).toEqual([]);
  });
});


describe("order, sequence and scribble rules", () => {
  it("follows a thermometer from its bulb and ignores notes", () => {
    const bundle = ruled([{ kind: "order", cells: ["r1c1", "r1c2"], label: "Thermometer 1" }], {
      notes: true,
    });
    const note = toggleNote(bundle, start(bundle), "r1c2", "1");
    expect(warningReasons(bundle, note)).toEqual([]);
    const filled = place(bundle, start(bundle), "r1c2", "1");
    expect(warningReasons(bundle, filled)).toEqual([
      "Thermometer 1: r1c2 is filled after an empty cell.",
    ]);
    expect(feedbackMeters(bundle, filled)[0].text).toBe("1/2");
  });

  it("needs consecutive numbers to touch, by the family's own adjacency", () => {
    const king = ruled([{ kind: "sequence", adjacency: "king", label: "Consecutive" }]);
    const diagonal = place(king, place(king, start(king), "r2c2", "1"), "r1c1", "2");
    expect(warningReasons(king, diagonal)).toEqual([]);
    const straight = ruled([{ kind: "sequence", adjacency: "neighbors4", label: "Consecutive" }]);
    const across = place(straight, place(straight, start(straight), "r2c2", "1"), "r1c1", "2");
    expect(warningReasons(straight, across)).toEqual([
      "Consecutive: 1 and 2 do not touch (r2c2, r1c1).",
    ]);
    const twice = place(straight, place(straight, start(straight), "r1c1", "1"), "r1c2", "1");
    expect(warningReasons(straight, twice)).toEqual([
      "Consecutive: 1 appears twice (r1c1 and r1c2).",
    ]);
  });

  it("counts a repeated number only while both cells are unshaded", () => {
    const bundle = ruled(
      [{ kind: "repeat", label: "Row 1", lines: [["r1c1", "r1c2"]], items: ["shaded"] }],
      { feedback: { rules: [], values: { r1c1: "3", r1c2: "3" } } },
    );
    expect(warningReasons(bundle, start(bundle))).toEqual(["Row 1: 3 appears twice (r1c1 and r1c2)."]);
    expect(feedbackMarks(bundle, start(bundle))).toEqual(new Set(["r1c1", "r1c2"]));
    const shaded = place(bundle, start(bundle), "r1c2", "shaded");
    expect(warningReasons(bundle, shaded)).toEqual([]);
  });
});

describe("relation rules", () => {
  it("reports equal neighbours and strikes the colours they rule out", () => {
    const bundle = ruled([{ kind: "distinct", label: "Region", pairs: [["r1c1", "r1c2"]] }]);
    const painted = place(bundle, start(bundle), "r1c1", "1");
    expect(candidateStrikes(bundle, painted).get("r1c2")).toEqual(new Set(["1"]));
    const both = place(bundle, painted, "r1c2", "1");
    expect(warningReasons(bundle, both)).toEqual([
      "Region: r1c1 and r1c2 are neighbours with the same colour.",
    ]);
    expect(feedbackMarks(bundle, both)).toEqual(new Set(["r1c1", "r1c2"]));
  });

  it("reports two lines that read the same and a broken inequality", () => {
    const lines = ruled([
      {
        kind: "lines", label: "Line",
        lines: [
          { label: "Row 1", cells: ["r1c1", "r1c2"] },
          { label: "Row 2", cells: ["r2c1", "r2c2"] },
        ],
      },
    ]);
    let state = start(lines);
    for (const [cell, item] of [["r1c1", "1"], ["r1c2", "2"], ["r2c1", "1"], ["r2c2", "2"]] as const) {
      state = place(lines, state, cell, item);
    }
    expect(warningReasons(lines, state)).toEqual(["Row 1 and Row 2 read the same."]);

    const order = ruled([
      { kind: "inequality", label: "Inequality", pairs: [{ first: "r1c1", second: "r1c2", kind: "lt" }] },
    ]);
    const broken = place(order, place(order, start(order), "r1c1", "2"), "r1c2", "1");
    expect(warningReasons(order, broken)).toEqual([
      "Inequality: r1c1 and r1c2 break their clue (lt).",
    ]);
    // A placed partner strikes the candidates that cannot work, in the notes.
    const one = place(order, start(order), "r1c2", "2");
    expect(candidateStrikes(order, one).get("r1c1")).toEqual(new Set(["2"]));
  });
});


describe("the palette's own layout rule", () => {
  it("hides the values a one-of-each family already shows, whatever the toggle says", () => {
    const bundle = ruled([], {
      givens: { r1c1: "1" },
      placement: { perCell: 1, blocked: [] },
      feedback: { rules: [], paletteOmitUsed: true },
    });
    expect(usedItems(bundle, start(bundle))).toEqual(new Set(["1"]));
    expect(usedItems(bundle, { ...start(bundle), auto: false })).toEqual(new Set(["1"]));
    const other = ruled([], { placement: { perCell: 1, blocked: [] } });
    expect(usedItems(other, { ...start(other), auto: false })).toEqual(new Set());
  });
});

describe("rectangle areas and cages", () => {
  it("counts a rectangle's cells against its area", () => {
    const bundle = ruled(
      [{ kind: "area", label: "4 r1c1", item: "4", target: 2, cells: CELLS, meter: true, at: "r1c1" }],
      { palette: [{ id: "4", label: "4 at r1c1", symbol: "4" }] },
    );
    const one = place(bundle, start(bundle), "r1c1", "4");
    expect(warningReasons(bundle, one)).toEqual([]);
    expect(feedbackMeters(bundle, one)[0].text).toBe("1/2");
    // Two cells side by side form the required rectangle.
    expect(warningReasons(bundle, place(bundle, one, "r1c2", "4"))).toEqual([]);
    // A third cell breaks the shape once the area is reached.
    const extra = place(bundle, place(bundle, one, "r2c1", "4"), "r2c2", "4");
    expect(warningReasons(bundle, extra)).toEqual(["4 r1c1: 3 of 2 — over."]);
  });

  it("checks a subtraction cage only once it is complete, naming both digits", () => {
    const bundle = ruled([
      { kind: "cage", label: "Cage 1−", cells: ["r1c1", "r1c2"], target: 1, op: "-" },
    ]);
    const half = place(bundle, start(bundle), "r1c1", "2");
    expect(warningReasons(bundle, half)).toEqual([]);
    // A difference is not a value one cell "should have been": no badge either.
    expect(feedbackMeters(bundle, half)).toEqual([]);
    const done = place(bundle, half, "r1c2", "2");
    expect(warningReasons(bundle, done)).toEqual(["Cage 1−: 2 and 2 do not differ by 1."]);
    expect(feedbackMeters(bundle, done)).toEqual([]);
  });

  it("names the cell of a stated single-cell cage", () => {
    const bundle = ruled([
      { kind: "cage", label: "Cage 4", cells: ["r1c1"], target: 4, op: "exact" },
    ]);
    const state = place(bundle, start(bundle), "r1c1", "2");
    expect(warningReasons(bundle, state)).toEqual(["Cage 4: r1c1 holds 2, not 4."]);
    expect(warningReasons(bundle, place(bundle, start(bundle), "r1c1", "4"))).toEqual([]);
  });

  it("explains a division cage with the two digits, not with a hint", () => {
    const bundle = ruled([
      { kind: "cage", label: "Cage 2÷", cells: ["r1c1", "r1c2"], target: 2, op: "/" },
    ]);
    const twice = place(bundle, place(bundle, start(bundle), "r1c1", "1"), "r1c2", "1");
    expect(warningReasons(bundle, twice)).toEqual(["Cage 2÷: 1 and 1 do not divide to 2."]);
    expect(feedbackMeters(bundle, twice)).toEqual([]);
    const fits = place(bundle, place(bundle, start(bundle), "r1c1", "1"), "r1c2", "2");
    expect(warningReasons(bundle, fits)).toEqual([]);
  });
});

