import { describe, expect, it } from "vitest";
import { emptyState, type Bundle, type State } from "./game";
import { clueConflict, clueStatuses } from "./status";

function base(extra: Partial<Bundle>): Bundle {
  return {
    schema: 6, id: "status", family: "not-a-hardcoded-family", title: "Status",
    size: [3, 3], grade: "single", deductive: true, static: "s.svg", license: "",
    language: "en", playable: true, placement: { perCell: 1, blocked: [] }, givens: {},
    rules: [], clues: [], key: [], question: "",
    autoMark: { default: true, mark: "cross", onPlace: [] },
    ...extra,
  };
}

const cage = base({
  palette: ["1", "2", "3", "4", "7"].map((id) => ({ id, label: id, symbol: id })),
  status: [{ kind: "cage", cells: ["r1c1", "r1c2"], op: "+", target: 6, label: "6+" }],
});

const count = base({
  palette: [{ id: "mine", label: "Mine", symbol: "*" }],
  status: [
    { kind: "count", surface: "r2c2", cells: ["r1c1", "r1c2", "r1c3"], item: "mine", target: 2 },
    { kind: "count", surface: "r3c3", cells: ["r3c2"], item: "mine", target: 0 },
  ],
});

function with_(bundle: Bundle, placed: Record<string, string>, extra: Partial<State> = {}): State {
  return { ...emptyState(bundle), placed, ...extra };
}

describe("clue status", () => {
  it("counts a coloured rectangle by its connected component, not its colour on the whole board", () => {
    const region = base({
      givens: { r1c1: "blue", r3c3: "blue" },
      status: [{
        kind: "component-area", surface: "r1c1", markers: ["r1c1", "r3c3"],
        target: 4, anchor: "marker-r1c1",
      }],
    });
    const partial = { r1c2: "blue", r2c1: "blue" };
    expect(clueStatuses(region, with_(region, partial))).toEqual([]);
    expect(clueStatuses(region, with_(region, { ...partial, r2c2: "blue" })))
      .toMatchObject([{ anchor: "marker-r1c1", status: "met" }]);
    const hole = with_(region, { ...partial, r2c2: "red" });
    expect(clueStatuses(region, hole)).toMatchObject([{ anchor: "marker-r1c1", status: "broken" }]);
    expect(clueConflict(region, hole, "r2c2")).toContain("area clue at r1c1");
    const merged = with_(region, { ...partial, r2c2: "blue", r2c3: "blue" });
    expect(clueStatuses(region, merged)).toMatchObject([{ anchor: "marker-r1c1", status: "broken" }]);
  });

  it("judges a two-cell 6+ cage only when full, as one scope", () => {
    expect(clueStatuses(cage, with_(cage, { r1c1: "2" }))).toEqual([]);
    expect(clueStatuses(cage, with_(cage, { r1c1: "2", r1c2: "4" }))).toEqual([
      { cells: ["r1c1", "r1c2"], status: "met", text: "cage 6+: total matches" },
    ]);
    expect(clueStatuses(cage, with_(cage, { r1c1: "2", r1c2: "3" }))[0].status).toBe("broken");
  });

  it("never completes a cage from notes or crosses", () => {
    const state = with_(cage, { r1c1: "2" }, { notes: { r1c2: ["4"] }, crosses: ["r1c2"] });
    expect(clueStatuses(cage, state)).toEqual([]);
  });

  it("warns about a partial excess while the cage itself stays neutral", () => {
    const state = with_(cage, { r1c1: "7" });
    expect(clueStatuses(cage, state)).toEqual([]);
    expect(clueConflict(cage, state, "r1c1")).toMatch(/already at 7, past its 6/);
    expect(clueConflict(cage, { ...state, warnings: false }, "r1c1")).toBeNull();
  });

  it("needs both operands before judging subtraction", () => {
    const minus = base({
      palette: cage.palette,
      status: [{ kind: "cage", cells: ["r1c1", "r1c2"], op: "-", target: 1, label: "1−" }],
    });
    expect(clueConflict(minus, with_(minus, { r1c1: "7" }), "r1c1")).toBeNull();
    expect(clueStatuses(minus, with_(minus, { r1c1: "3", r1c2: "4" }))[0].status).toBe("met");
  });

  it("breaks a no-repeat cage on a repeat even when the sum matches", () => {
    const killer = base({
      palette: cage.palette,
      status: [{ kind: "cage", cells: ["r1c1", "r1c2"], op: "+", target: 4, distinct: true, label: "4" }],
    });
    const state = with_(killer, { r1c1: "2", r1c2: "2" });
    expect(clueStatuses(killer, state)[0].status).toBe("broken");
    expect(clueConflict(killer, state, "r1c2")).toMatch(/repeats/);
  });

  it("colours a count clue at its number and above it, and a zero at once", () => {
    const one = clueStatuses(count, with_(count, { r1c1: "mine" }));
    expect(one.map((s) => s.cells[0])).toEqual(["r3c3"]);
    expect(one[0].status).toBe("met");
    const two = clueStatuses(count, with_(count, { r1c1: "mine", r1c2: "mine" }));
    expect(two[0]).toMatchObject({ cells: ["r2c2"], status: "met" });
    const three = with_(count, { r1c1: "mine", r1c2: "mine", r1c3: "mine" });
    expect(clueStatuses(count, three)[0].status).toBe("broken");
    expect(clueConflict(count, three, "r1c3")).toMatch(/allows only 2/);
    expect(clueConflict(count, with_(count, { r1c1: "mine" }), "r1c1")).toBeNull();
  });

  it("names the exceeded row rather than an arbitrary peer", () => {
    const tents = base({
      palette: [{ id: "tent", label: "Tent", symbol: "T" }],
      peers: [{ cells: ["r1c1", "r1c2"] }],
      status: [{
        kind: "count", anchor: "row-0", cells: ["r1c1", "r1c2"], item: "tent", target: 1,
      }],
    });
    const state = with_(tents, { r1c1: "tent", r1c2: "tent" });
    expect(clueConflict(tents, state, "r1c2")).toBe("r1c2: row 1 allows only 1.");
  });

  it("colours a numbered node by its links, and only with Auto-mark on", () => {
    const links = base({
      links: {
        nodes: [{ id: "r1c1", total: 2 }, { id: "r1c3" }],
        segments: [{
          id: "a", endpoints: ["r1c1", "r1c3"], target: [0, 0, 1, 0], conflicts: [],
          hitWidth: 1, values: ["0", "1", "2"], drawings: {},
        }],
        connected: true,
      },
    });
    expect(clueStatuses(links, with_(links, { a: "1" }))).toEqual([]);
    expect(clueStatuses(links, with_(links, { a: "2" }))[0]).toMatchObject({ cells: ["r1c1"], status: "met" });
    expect(clueStatuses(links, with_(links, { a: "2" }, { auto: false }))).toEqual([]);
  });

  it("keeps the two toggles independent", () => {
    const state = with_(cage, { r1c1: "7" }, { auto: false });
    expect(clueConflict(cage, state, "r1c1")).not.toBeNull();
    expect(clueStatuses(cage, { ...with_(cage, { r1c1: "2", r1c2: "4" }), warnings: false })).toHaveLength(1);
  });

  it("uses weighted totals and colours only the target, not its line", () => {
    const line = base({ status: [{
      kind: "count", anchor: "row-0", cells: ["r1c1", "r1c2", "r1c3"], item: "filled",
      weights: [1, 2, 3], target: 3,
    }] });
    expect(clueStatuses(line, with_(line, { r1c2: "filled" }))).toEqual([]);
    expect(clueStatuses(line, with_(line, { r1c3: "filled" }))[0])
      .toMatchObject({ anchor: "row-0", cells: [], status: "met" });
    const over = with_(line, { r1c1: "filled", r1c3: "filled" });
    expect(clueConflict(line, over, "r1c1")).toContain("allows only 3");
    expect(clueStatuses(line, { ...over, warnings: false })[0].status).toBe("broken");
  });

  it("judges the two sums on a shared tile independently", () => {
    const sums = base({ status: [
      { kind: "cage", anchor: "across", cells: ["r1c2", "r1c3"], target: 5, label: "5", op: "+", distinct: true },
      { kind: "cage", anchor: "down", cells: ["r2c1", "r3c1"], target: 4, label: "4", op: "+", distinct: true },
    ] });
    const state = with_(sums, { r1c2: "2", r1c3: "3", r2c1: "5" }, { crosses: ["r3c1"] });
    expect(clueStatuses(sums, state)).toMatchObject([{ anchor: "across", status: "met" }]);
    expect(clueConflict(sums, state, "r2c1")).toContain("already at 5, past its 4");
    expect(clueStatuses(sums, { ...state, placed: { ...state.placed, r3c1: "1" } }))
      .toMatchObject([{ anchor: "across", status: "met" }, { anchor: "down", status: "broken" }]);
  });

  it("does not treat a Nonogram Cross as a white entry", () => {
    const runs = base({ status: [{
      kind: "runs", anchor: "row", cells: ["r1c1", "r1c2"], item: "filled", runs: [1],
    }] });
    const state = with_(runs, { r1c1: "filled" }, { crosses: ["r1c2"] });
    expect(clueStatuses(runs, state)).toEqual([]);
    expect(clueConflict(runs, state, "r1c1")).toBeNull();
    expect(clueStatuses(runs, with_(runs, { r1c1: "filled", r1c2: "filled" }))[0].status).toBe("broken");
  });

  it("reports only a broken state for a clue the player has to work out", () => {
    const redOnly = base({
      palette: cage.palette,
      status: [{
        kind: "cage", cells: ["r1c1", "r1c2"], op: "+", target: 6, label: "6+", met: false,
      }],
    });
    // Correct digits: no green, because a matching sum does not certify them.
    expect(clueStatuses(redOnly, with_(redOnly, { r1c1: "2", r1c2: "4" }))).toEqual([]);
    expect(clueStatuses(redOnly, with_(redOnly, { r1c1: "2", r1c2: "3" }))).toMatchObject([
      { status: "broken" },
    ]);
    const mine = base({
      palette: [{ id: "mine", label: "Mine", symbol: "*" }],
      status: [{
        kind: "count", surface: "r2c2", cells: ["r1c1", "r1c2"], item: "mine", target: 1, met: false,
      }],
    });
    expect(clueStatuses(mine, with_(mine, { r1c1: "mine" }))).toEqual([]);
    expect(clueStatuses(mine, with_(mine, { r1c1: "mine", r1c2: "mine" }))).toMatchObject([
      { status: "broken" },
    ]);
  });

  it("leaves an unfinished region neutral and rejects a completed non-rectangle", () => {
    const region = base({ status: [{ kind: "rectangle", item: "r1c1", target: 3 }], givens: { r1c1: "r1c1" } });
    expect(clueStatuses(region, with_(region, { r2c1: "r1c1" }))).toEqual([]);
    const l = with_(region, { r2c1: "r1c1", r2c2: "r1c1" });
    expect(clueStatuses(region, l)[0].status).toBe("broken");
    expect(clueConflict(region, l, "r2c2")).toContain("no longer one rectangle");
    expect(clueStatuses(region, with_(region, { r1c2: "r1c1", r1c3: "r1c1" }))[0].status).toBe("met");
  });
});

describe("printed signs", () => {
  const sign = base({
    palette: ["1", "2", "3"].map((id) => ({ id, label: id, symbol: id })),
    status: [{ kind: "pair", cells: ["r1c1", "r1c2"], op: "less", anchor: "sign-0" }],
  });

  it("colours a sign green while its two digits keep it and red when they break it", () => {
    expect(clueStatuses(sign, with_(sign, { r1c1: "2" }))).toEqual([]);
    expect(clueStatuses(sign, with_(sign, { r1c1: "1", r1c2: "2" }))).toMatchObject([
      { anchor: "sign-0", status: "met", text: "Sign holds" },
    ]);
    expect(clueStatuses(sign, with_(sign, { r1c1: "2", r1c2: "1" }))).toMatchObject([
      { anchor: "sign-0", status: "broken", text: "Sign broken" },
    ]);
  });

  it("judges Kropki dots and Tango signs the same way", () => {
    const dots = base({
      palette: ["0", "1", "2", "3", "4"].map((id) => ({ id, label: id, symbol: id })),
      status: [
        { kind: "pair", cells: ["r1c1", "r1c2"], op: "double", anchor: "link-0" },
        { kind: "pair", cells: ["r2c1", "r2c2"], op: "different", anchor: "sign-0" },
      ],
    });
    const state = with_(dots, { r1c1: "2", r1c2: "4", r2c1: "1", r2c2: "1" });
    expect(clueStatuses(dots, state)).toMatchObject([
      { anchor: "link-0", status: "met" },
      { anchor: "sign-0", status: "broken" },
    ]);
  });

  it("keeps a red-only pair silent while it holds", () => {
    const quiet = base({ ...sign, status: [{ ...sign.status![0], met: false }] });
    expect(clueStatuses(quiet, with_(quiet, { r1c1: "1", r1c2: "2" }))).toEqual([]);
  });

  it("names a broken sign when the digit that breaks it is placed", () => {
    const state = with_(sign, { r1c1: "2", r1c2: "1" });
    expect(clueConflict(sign, state, "r1c2")).toBe("r1c2: this digit breaks the printed sign to r1c1.");
    expect(clueConflict(sign, { ...state, warnings: false }, "r1c2")).toBeNull();
  });
});

