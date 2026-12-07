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
    expect(clueConflict(cage, state, "r1c1")).toMatch(/already pass 6/);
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
});
