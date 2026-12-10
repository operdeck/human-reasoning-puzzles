import { describe, expect, it } from "vitest";
import {
  assignPerson,
  allCells,
  autoMarks,
  capacityConflict,
  check,
  clearCell,
  emptyState,
  History,
  joinedShape,
  locked,
  occupied,
  place,
  placementConflict,
  restore,
  roomOccupants,
  scopeCells,
  segmentConflict,
  setCross,
  struckNotes,
  toggleNote,
  usedItems,
  type Bundle,
} from "./game";

it("warns about adjacent Map regions without changing cell-level edits", () => {
  const bundle: Bundle = {
    ...murdoku(),
    placement: { blocked: [] },
    regions: { r1c1: "a", r1c2: "a", r1c3: "b" },
    regionBorders: [["a", "b"]],
  };
  const started = place(bundle, emptyState(bundle), "r1c1", "red");
  expect(started.placed).toEqual({ r1c1: "red" });
  const conflict = place(bundle, started, "r1c3", "red");
  expect(placementConflict(bundle, conflict, "r1c3", "red")).toEqual({ cell: "r1c1" });
  expect(setCross(bundle, conflict, "r1c2").placed).toEqual(conflict.placed);
});

it("allows an open lattice path but warns when a third edge touches a vertex", () => {
  const bundle: Bundle = {
    ...murdoku(),
    links: {
      nodes: [{ id: "p1c1", max: 2 }],
      segments: ["p1c2", "p2c1", "p0c1"].map((endpoint) => ({
        id: endpoint, endpoints: ["p1c1", endpoint], target: [0, 0, 1, 1],
        hitWidth: 1, conflicts: [], values: ["0", "1"], drawings: {},
      })),
    },
  };
  const state = emptyState(bundle);
  state.placed = { p1c2: "1", p2c1: "1" };
  expect(segmentConflict(bundle, state, "p2c1")).toBeNull();
  state.placed.p0c1 = "1";
  expect(segmentConflict(bundle, state, "p0c1")).toEqual({ kind: "total", at: "p1c1" });
});

function murdoku(): Bundle {
  return {
    schema: 3,
    id: "murdoku_intro",
    family: "murdoku",
    title: "Murdoku 0",
    grade: "single",
    deductive: true,
    static: "murdoku_intro.svg",
    license: "",
    language: "en",
    size: [4, 4],
    playable: true,
    palette: [
      { id: "Ingrid", label: "Ingrid", symbol: "In" },
      { id: "Joost", label: "Joost", symbol: "Jo" },
    ],
    placement: { perItem: 1, blocked: ["r1c2", "r1c3", "r2c4", "r4c4"] },
    autoMark: { default: true, mark: "cross", onPlace: [{ scope: "row" }, { scope: "col" }] },
    givens: {},
    solution: { r1c1: "Joost", r3c4: "Ingrid" },
    rules: [],
    clues: ["a", "b"],
    key: [],
    question: "",
  };
}

function stars(): Bundle {
  return {
    ...murdoku(),
    family: "starbattle",
    palette: [{ id: "star", label: "Star", symbol: "*" }],
    placement: { perCell: 1, blocked: [] },
    autoMark: {
      default: true,
      mark: "cross",
      onPlace: [{ scope: "neighbors8" }, { scope: "row", whenFull: 2 }],
    },
    solution: {},
  };
}

function rectangles(): Bundle {
  return {
    ...murdoku(),
    family: "rectangles",
    size: [2, 2],
    palette: [
      { id: "r1c1", label: "2 at r1c1", symbol: "2" },
      { id: "r2c2", label: "2 at r2c2", symbol: "2" },
    ],
    placement: { perCell: 1, blocked: [] },
    autoMark: { default: false, mark: "cross", onPlace: [] },
    givens: { r1c1: "r1c1", r2c2: "r2c2" },
    solution: { r1c1: "r1c1", r1c2: "r1c1", r2c1: "r2c2", r2c2: "r2c2" },
  };
}

describe("scopes", () => {
  it("finds rows, columns and neighbours inside the board", () => {
    const b = murdoku();
    expect(scopeCells(b, "row", "r2c2")).toEqual(["r2c1", "r2c3", "r2c4"]);
    expect(scopeCells(b, "col", "r1c1")).toEqual(["r2c1", "r3c1", "r4c1"]);
    expect(scopeCells(b, "neighbors8", "r1c1").sort()).toEqual(["r1c2", "r2c1", "r2c2"]);
    expect(scopeCells(b, "knight", "r1c1").sort()).toEqual(["r2c3", "r3c2"]);
  });

  it("uses the bundle's regions", () => {
    const b = { ...murdoku(), regions: { r1c1: "a", r1c2: "a", r2c1: "b" } };
    expect(scopeCells(b, "region", "r1c1")).toEqual(["r1c2"]);
  });
});

describe("auto marks", () => {
  it("are derived from placements, so removing a piece removes its crosses", () => {
    const b = murdoku();
    let state = place(b, emptyState(b), "r1c1", "Joost");
    expect(autoMarks(b, state)).toEqual(new Set(["r1c4", "r2c1", "r3c1", "r4c1"]));
    state = place(b, state, "r1c1", "Joost");
    expect(autoMarks(b, state).size).toBe(0);
  });

  it("are off when switched off", () => {
    const b = murdoku();
    const state = { ...place(b, emptyState(b), "r1c1", "Joost"), auto: false };
    expect(autoMarks(b, state).size).toBe(0);
  });

  it("mark a full line only once it holds its count", () => {
    const b = stars();
    let state = place(b, emptyState(b), "r1c1", "star");
    expect(autoMarks(b, state).has("r1c4")).toBe(false);
    state = place(b, state, "r1c3", "star");
    expect(autoMarks(b, state).has("r1c4")).toBe(true);
  });
});

describe("palette crosses", () => {
  it("name the items the board already holds, so the palette can grey them", () => {
    const b = murdoku();
    let state = emptyState(b);
    expect(usedItems(b, state).size).toBe(0);
    state = place(b, state, "r1c1", "Joost");
    expect(usedItems(b, state)).toEqual(new Set(["Joost"]));
  });

  it("include givens as well as the player's placements", () => {
    const b = { ...murdoku(), givens: { r1c1: "Joost" } };
    let state = emptyState(b);
    expect(usedItems(b, state)).toEqual(new Set(["Joost"]));
    state = place(b, state, "r3c4", "Ingrid");
    expect(usedItems(b, state)).toEqual(new Set(["Joost", "Ingrid"]));
    state = clearCell(b, state, "r3c4");
    expect(usedItems(b, state)).toEqual(new Set(["Joost"]));
    expect(usedItems(b, { ...state, auto: false }).size).toBe(0);
  });

  it("follow auto-mark and never cross an item that may repeat", () => {
    const b = murdoku();
    const off = { ...place(b, emptyState(b), "r1c1", "Joost"), auto: false };
    expect(usedItems(b, off).size).toBe(0);

    const stars2 = stars();
    const placedStar = place(stars2, emptyState(stars2), "r1c1", "star");
    expect(usedItems(stars2, placedStar).size).toBe(0);
  });
});

describe("placing", () => {
  it("moves a piece that may appear once", () => {
    const b = murdoku();
    let state = place(b, emptyState(b), "r1c1", "Joost");
    state = place(b, state, "r3c1", "Joost");
    expect(state.placed).toEqual({ r3c1: "Joost" });
  });

  it("never touches blocked cells", () => {
    const b = murdoku();
    const state = emptyState(b);
    expect(place(b, state, "r1c2", "Joost")).toBe(state);
    expect(setCross(b, state, "r1c2")).toBe(state);
  });

  it("keeps manual crosses apart from auto marks", () => {
    const b = murdoku();
    let state = setCross(b, emptyState(b), "r1c4");
    state = place(b, state, "r1c1", "Joost");
    state = place(b, state, "r1c1", "Joost");
    expect(state.crosses).toEqual(["r1c4"]);
  });

  it("replaces a placed piece with a manual cross", () => {
    const b = murdoku();
    const state = place(b, emptyState(b), "r1c1", "Joost");
    const crossed = setCross(b, state, "r1c1");
    expect(crossed.placed).toEqual({});
    expect(crossed.crosses).toEqual(["r1c1"]);
  });
});

describe("check", () => {
  it("requires editable clue cells too and lets the player fill them", () => {
    const b: Bundle = {
      ...murdoku(),
      family: "calcudoku",
      size: [2, 2],
      palette: ["1", "2"].map((id) => ({ id, label: id, symbol: id })),
      placement: { perCell: 1, blocked: [] },
      autoMark: { default: false, mark: "cross", onPlace: [] },
      givens: {},
      solution: { r1c1: "2", r1c2: "1", r2c1: "1", r2c2: "2" },
    };
    let state = emptyState(b);
    for (const cell of ["r1c2", "r2c1", "r2c2"]) {
      state = place(b, state, cell, b.solution![cell]);
    }
    expect(check(b, state)).toEqual({ status: "incomplete", missing: 1 });
    state = place(b, state, "r1c1", "1");
    expect(check(b, state)).toEqual({ status: "wrong", wrong: 1 });
    state = place(b, state, "r1c1", "2");
    expect(check(b, state)).toEqual({ status: "solved" });
  });

  it("tells solved, incomplete and wrong apart", () => {
    const b = murdoku();
    let state = place(b, emptyState(b), "r1c1", "Joost");
    expect(check(b, state)).toEqual({ status: "incomplete", missing: 1 });
    state = place(b, state, "r3c1", "Ingrid");
    expect(check(b, state)).toEqual({ status: "wrong", wrong: 1 });
    state = place(b, state, "r3c4", "Ingrid");
    expect(check(b, state)).toEqual({ status: "solved" });
  });
});

function assignment(): Bundle {
  return {
    ...murdoku(),
    family: "rooms",
    size: [2, 2],
    palette: undefined,
    placement: { blocked: [] },
    autoMark: undefined,
    givens: {},
    solution: { Ada: "a", Ben: "b" },
    assign: {
      items: [
        { id: "Ada", label: "Ada", symbol: "Ad" },
        { id: "Ben", label: "Ben", symbol: "Be" },
      ],
      targets: [
        {
          id: "a", label: "Living room", capacity: 2,
          box: [0, 0, 100, 50], cells: ["r1c1", "r1c2"], slots: [[10, 20, 12], [26, 20, 12]],
        },
        {
          id: "b", label: "Hall", capacity: 1,
          box: [0, 50, 100, 50], cells: ["r2c1", "r2c2"], slots: [[10, 70, 12]],
        },
      ],
      instructions: "Assign people.",
    },
  };
}

describe("assignment puzzles", () => {
  it("keys the board by item and values it by container", () => {
    const b = assignment();
    expect(allCells(b)).toEqual(["Ada", "Ben"]);
    expect(locked(b, "Ada")).toBe(false);
    expect(locked(b, "Zed")).toBe(true);
    let state = assignPerson(b, emptyState(b), "Ada", "a");
    expect(state.placed).toEqual({ Ada: "a" });
    expect(roomOccupants(b, state, "a")).toEqual(["Ada"]);
    state = assignPerson(b, state, "Ada", "b");
    expect(state.placed).toEqual({ Ada: "b" });
    expect(assignPerson(b, state, "Ada", "b").placed).toEqual({});
    expect(place(b, state, "Ben", "a").placed).toEqual({ Ada: "b", Ben: "a" });
  });

  it("reports capacity from the visible state and warnings setting only", () => {
    const b = assignment();
    let state = assignPerson(b, emptyState(b), "Ada", "b");
    expect(capacityConflict(b, state, "b")).toBeNull();
    state = assignPerson(b, state, "Ben", "b");
    expect(capacityConflict(b, state, "b")).toEqual({ room: "b", count: 2, capacity: 1 });
    expect(capacityConflict(b, { ...state, warnings: false }, "b")).toBeNull();
  });

  it("checks against the stored solution and restores only real items and rooms", () => {
    const b = assignment();
    let state = assignPerson(b, emptyState(b), "Ada", "a");
    expect(check(b, state)).toEqual({ status: "incomplete", missing: 1 });
    state = assignPerson(b, state, "Ben", "a");
    expect(check(b, state)).toEqual({ status: "wrong", wrong: 1 });
    state = assignPerson(b, state, "Ben", "b");
    expect(check(b, state)).toEqual({ status: "solved" });
    const restored = restore(b, { placed: { Ada: "a", Ben: "nope", Zed: "b" } });
    expect(restored.placed).toEqual({ Ada: "a" });
  });
});

describe("rectangles givens", () => {
  it("locks numbered cells, excludes them from check, and keeps them through clear and undo", () => {
    const b = rectangles();
    const history = new History(emptyState(b));

    expect(locked(b, "r1c1")).toBe(true);
    expect(place(b, history.current, "r1c1", "r2c2")).toBe(history.current);
    expect(setCross(b, history.current, "r1c1")).toBe(history.current);
    expect(clearCell(b, history.current, "r1c1")).toBe(history.current);
    expect(check(b, history.current)).toEqual({ status: "incomplete", missing: 2 });
    expect(occupied(b, history.current)).toEqual(b.givens);

    history.push(place(b, history.current, "r1c2", "r1c1"));
    expect(check(b, history.current)).toEqual({ status: "incomplete", missing: 1 });
    expect(history.undo()).toBe(true);
    expect(occupied(b, history.current)).toEqual(b.givens);

    history.push(place(b, history.current, "r1c2", "r1c1"));
    history.push(place(b, history.current, "r2c1", "r2c2"));
    expect(check(b, history.current)).toEqual({ status: "solved" });
    expect(occupied(b, emptyState(b))).toEqual(b.givens);
  });
});

describe("history and storage", () => {
  it("undoes and redoes", () => {
    const b = murdoku();
    const history = new History(emptyState(b));
    history.push(place(b, history.current, "r1c1", "Joost"));
    expect(history.undo()).toBe(true);
    expect(history.current.placed).toEqual({});
    expect(history.redo()).toBe(true);
    expect(history.current.placed).toEqual({ r1c1: "Joost" });
  });

  it("drops saved moves that no longer fit the puzzle", () => {
    const b = murdoku();
    const state = restore(b, {
      placed: { r1c1: "Joost", r1c2: "Ingrid", r9c9: "Joost", r2c2: "Nobody" },
      crosses: ["r1c1", "r2c2", "r1c3"],
      usedClues: [0, 5],
      auto: false,
    });
    expect(state).toEqual({
      placed: { r1c1: "Joost" },
      crosses: ["r2c2"],
      notes: {},
      usedClues: [0],
      auto: false,
      warnings: true,
    });
  });

  it("defaults warnings on for new and older saved games", () => {
    const b = digits();
    expect(emptyState(b).warnings).toBe(true);
    expect(restore(b, { auto: false }).warnings).toBe(true);
    expect(restore(b, { warnings: "false" }).warnings).toBe(true);
  });

  it("saves the warnings choice independently from auto-mark and supports undo", () => {
    const b = digits();
    const history = new History(emptyState(b));
    history.push({ ...history.current, warnings: false });
    const restored = restore(b, JSON.parse(JSON.stringify(history.current)));
    expect(restored.warnings).toBe(false);
    expect(restored.auto).toBe(true);
    expect(history.undo()).toBe(true);
    expect(history.current.warnings).toBe(true);
    expect(history.redo()).toBe(true);
    expect(history.current.warnings).toBe(false);
  });
});

function digits(): Bundle {
  return {
    ...murdoku(),
    family: "sudoku",
    palette: ["1", "2", "3", "4"].map((d) => ({ id: d, label: d, symbol: d })),
    placement: { perCell: 1, blocked: [] },
    autoMark: { default: true, mark: "cross", onPlace: [] },
    givens: { r1c1: "1" },
    solution: { r1c2: "2" },
    notes: true,
    peers: [
      { cells: ["r1c1", "r1c2", "r1c3", "r1c4"] },
      { cells: ["r1c1", "r2c2"], items: ["3"] },
    ],
  };
}

describe("joined shapes", () => {
  function ships(): Bundle {
    return {
      ...digits(),
      palette: [{ id: "ship", label: "Ship", symbol: "■" }],
      joins: [{ item: "ship", shapes: { single: "<svg/>", middle: "<svg/>", north: "<svg/>", south: "<svg/>", east: "<svg/>", west: "<svg/>" } }],
    };
  }

  function withShips(bundle: Bundle, cells: string[]) {
    let state = emptyState(bundle);
    for (const cell of cells) state = place(bundle, state, cell, "ship");
    return state;
  }

  it("turns a lone piece into one shape and a run into caps", () => {
    const bundle = ships();
    expect(joinedShape(bundle, withShips(bundle, ["r3c1"]), "r3c1", "ship")).toBe("single");
    const pair = withShips(bundle, ["r3c1", "r3c2"]);
    // The cap faces away from the neighbour, like the legend's ship ends.
    expect(joinedShape(bundle, pair, "r3c1", "ship")).toBe("west");
    expect(joinedShape(bundle, pair, "r3c2", "ship")).toBe("east");
    const run = withShips(bundle, ["r3c1", "r3c2", "r3c3"]);
    expect(["r3c1", "r3c2", "r3c3"].map((cell) => joinedShape(bundle, run, cell, "ship")))
      .toEqual(["west", "middle", "east"]);
    const down = withShips(bundle, ["r2c1", "r3c1"]);
    expect(joinedShape(bundle, down, "r2c1", "ship")).toBe("north");
    expect(joinedShape(bundle, down, "r3c1", "ship")).toBe("south");
  });

  it("keeps an illegal bend plain and leaves other items alone", () => {
    const bundle = ships();
    const bend = withShips(bundle, ["r3c1", "r3c2", "r2c1"]);
    expect(joinedShape(bundle, bend, "r3c1", "ship")).toBe("middle");
    expect(joinedShape(bundle, withShips(bundle, ["r3c1"]), "r3c1", "other")).toBeNull();
    const plain = { ...digits(), joins: undefined };
    expect(joinedShape(plain, withShips(plain, ["r3c1"]), "r3c1", "ship")).toBeNull();
  });
});

describe("placement conflicts", () => {
  it("can be disabled independently from auto-mark without changing placements", () => {
    const b = digits();
    const state = place(b, { ...emptyState(b), warnings: false }, "r1c2", "1");
    expect(state.placed.r1c2).toBe("1");
    expect(state.auto).toBe(true);
    expect(placementConflict(b, state, "r1c2", "1")).toBeNull();
    expect(placementConflict(b, { ...state, warnings: true, auto: false }, "r1c2", "1")?.cell)
      .toBe("r1c1");
  });

  it("uses visible givens and exported rule descriptions, not the solution", () => {
    const b = digits();
    b.peers = [{ cells: ["r1c1", "r2c3"], description: "anti-knight rule" }];
    expect(placementConflict(b, emptyState(b), "r2c3", "1")).toEqual({
      cell: "r1c1", description: "anti-knight rule",
    });
    expect(placementConflict(b, emptyState(b), "r1c2", "1")).toBeNull();
    expect(placementConflict(b, emptyState(b), "r2c3", "2")).toBeNull();
  });

  it("includes player placements and disappears when they are removed", () => {
    const b = { ...digits(), givens: {} };
    const state = place(b, emptyState(b), "r1c1", "2");
    expect(placementConflict(b, state, "r1c2", "2")?.cell).toBe("r1c1");
    expect(placementConflict(b, place(b, state, "r1c1", "2"), "r1c2", "2")).toBeNull();
  });

  it("respects item-specific groups and excludes the cell itself", () => {
    const b = digits();
    let state = place(b, emptyState(b), "r1c1", "3");
    expect(placementConflict(b, state, "r2c2", "1")).toBeNull();
    b.givens = {};
    state = place(b, emptyState(b), "r1c1", "3");
    expect(placementConflict(b, state, "r2c2", "3")?.cell).toBe("r1c1");
    expect(placementConflict(b, state, "r1c1", "3")).toBeNull();
  });
});

describe("pencil marks", () => {
  it("toggle in palette order and only on free cells", () => {
    const b = digits();
    let state = toggleNote(b, emptyState(b), "r1c2", "3");
    state = toggleNote(b, state, "r1c2", "2");
    expect(state.notes).toEqual({ r1c2: ["2", "3"] });
    state = toggleNote(b, state, "r1c2", "2");
    state = toggleNote(b, state, "r1c2", "3");
    expect(state.notes).toEqual({});
    expect(toggleNote(b, state, "r1c1", "2")).toBe(state);
  });

  it("are struck by a peer holding the same digit, and come back when it goes", () => {
    const b = digits();
    let state = toggleNote(b, emptyState(b), "r1c3", "1");
    state = toggleNote(b, state, "r1c3", "2");
    state = toggleNote(b, state, "r2c2", "3");
    expect(struckNotes(b, state)).toEqual(new Map([["r1c3", new Set(["1"])]]));
    state = place(b, state, "r1c1", "3");
    expect(struckNotes(b, state).get("r2c2")).toBeUndefined();
    state = place(b, state, "r1c4", "2");
    expect(struckNotes(b, state).get("r1c3")).toEqual(new Set(["1", "2"]));
    state = place(b, state, "r1c4", "2");
    expect(struckNotes(b, state).get("r1c3")).toEqual(new Set(["1"]));
    expect(struckNotes(b, { ...state, auto: false }).size).toBe(0);
  });

  it("only strike a digit its peer group covers", () => {
    const b = { ...digits(), givens: {} };
    let state = toggleNote(b, emptyState(b), "r2c2", "3");
    state = toggleNote(b, state, "r2c2", "4");
    state = place(b, state, "r1c1", "4");
    expect(struckNotes(b, state).size).toBe(0);
    state = place(b, state, "r1c1", "3");
    expect(struckNotes(b, state).get("r2c2")).toEqual(new Set(["3"]));
  });

  it("are cleared with the cell and survive storage", () => {
    const b = digits();
    const state = toggleNote(b, emptyState(b), "r1c3", "4");
    expect(clearCell(b, state, "r1c3").notes).toEqual({});
    const saved = JSON.parse(JSON.stringify({ ...state, notes: { ...state.notes, r1c1: ["2"], r1c4: ["9", "2"] } }));
    expect(restore(b, saved).notes).toEqual({ r1c3: ["4"], r1c4: ["2"] });
  });
});

describe("peer light", () => {
  it("lights the cells a bulb sees", () => {
    const b: Bundle = {
      ...murdoku(),
      family: "akari",
      palette: [{ id: "bulb", label: "Light", symbol: "o" }],
      placement: { perCell: 1, blocked: ["r1c3"] },
      autoMark: { default: true, mark: "light", onPlace: [{ scope: "peers" }] },
      peers: [{ cells: ["r1c1", "r1c2"] }, { cells: ["r1c1", "r2c1", "r3c1"] }],
    };
    const state = place(b, emptyState(b), "r1c1", "bulb");
    expect(autoMarks(b, state)).toEqual(new Set(["r1c2", "r2c1", "r3c1"]));
  });
});

describe("restore", () => {
  it("survives storage it did not write", () => {
    const b = digits();
    for (const saved of [
      { placed: "r1c2", crosses: "r1c3", usedClues: 3, notes: [] },
      { placed: { r1c2: 7, r1c3: "2" }, crosses: ["r1c4", "r1c4", 5], notes: { r1c2: "2" } },
      null,
      42,
    ]) {
      const state = restore(b, saved);
      expect(Array.isArray(state.crosses)).toBe(true);
      expect(Array.isArray(state.usedClues)).toBe(true);
    }
    expect(restore(b, { placed: { r1c2: 7, r1c3: "2" }, crosses: ["r1c4", "r1c4", 5] })).toMatchObject({
      placed: { r1c3: "2" },
      crosses: ["r1c4"],
    });
  });
});
