// @vitest-environment happy-dom
import { describe, expect, it } from "vitest";
import { warningReasons } from "./feedback";
import { emptyState, place, setCross, setSegment, toggleNote, type Bundle } from "./game";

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
