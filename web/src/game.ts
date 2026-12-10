// Game state and rules that know nothing of puzzle families: everything
// family-specific comes from the bundle that `csp --export` writes.

import type { StatusRule } from "./status";

export type CellId = string;

export interface PaletteItem {
  id: string;
  label: string;
  symbol: string;
  svg?: string;
  colour?: string;
  description?: string;
}

export interface Scope {
  scope: "row" | "col" | "region" | "neighbors4" | "neighbors8" | "king" | "knight" | "peers";
  whenFull?: number;
}

/** Cells that may hold each of `items` (default: every palette item) at most once. */
export interface PeerGroup {
  cells: CellId[];
  items?: string[];
  description?: string;
}

export interface Named {
  name: string;
  text: string;
  svg?: string;
}

export interface ClueEntry {
  id: string;
  text: string;
  sources: string[];
  item?: string;
}

export interface Segment {
  id: string;
  endpoints: [CellId, CellId];
  values: string[];
  drawings: Record<string, string>;
  target: [number, number, number, number];
  hitWidth: number;
  conflicts: string[];
}

export interface Links {
  nodes: { id: CellId; total?: number; max?: number; anchor?: string }[];
  segments: Segment[];
  connected?: boolean;
  instructions?: string;
}

export interface AssignItem {
  id: string;
  label: string;
  symbol?: string;
  svg?: string;
}

export interface AssignTarget {
  id: string;
  label: string;
  capacity: number;
  box: [number, number, number, number];
  cells: CellId[];
  colour?: string;
  properties?: string[];
  slots?: [number, number, number][];
}

/** Containers (targets) for items (people), independent of a cell grid. */
export interface Assign {
  items: AssignItem[];
  targets: AssignTarget[];
  instructions?: string;
}

export interface Bundle {
  schema: number;
  id: string;
  family: string;
  section?: string;
  number?: number;
  title: string;
  grade: string;
  deductive: boolean;
  static: string;
  license: string;
  language: string;
  size: [number, number];
  playable: boolean;
  unsupported?: string;
  palette?: PaletteItem[];
  placement?: { perItem?: number; perCell?: number; blocked: CellId[] };
  autoMark?: { default: boolean; mark: "cross" | "light"; onPlace: Scope[] };
  peers?: PeerGroup[];
  pairs?: { cells: [CellId, CellId]; op: "less" | "double" | "equal" | "different" | "consecutive" }[];
  limits?: { cells: CellId[]; item: string; target: number }[];
  pathAdjacency?: "king" | "orthogonal";
  /**
   * Palette items whose touching cells draw as one continuous shape: the player
   * swaps each cell's drawing for the segment its neighbours call for, so a run
   * reads as one ship with a rounded bow and stern. `shapes` holds the six SVGs.
   */
  joins?: { item: string; shapes: Record<string, string> }[];
  tilePairs?: { cells: [CellId, CellId]; items: [string, string]; key: [number, number] }[];
  regionBorders?: [string, string][];
  filledAfterEmpty?: Record<CellId, CellId>;
  notes?: boolean;
  totals?: Record<string, number>;
  givens?: Record<CellId, string>;
  solution?: Record<CellId, string>;
  regions?: Record<CellId, string>;
  cellDetails?: Record<CellId, string[]>;
  detailTargets?: { x: number; y: number; radius: number; lines: string[] }[];
  textNames?: string[];
  headings?: Record<string, string>;
  intro?: string[];
  combineExtras?: boolean;
  rules: string[];
  clues: string[];
  clueEntries?: ClueEntry[];
  key: Named[];
  question: string;
  reveal?: string;
  attributes?: Named[];
  roles?: Named[];
  objects?: Named[];
  solutionSteps?: { paragraphs: string[]; complete: boolean };
  links?: Links;
  assign?: Assign;
  status?: StatusRule[];
}

export interface State {
  placed: Record<CellId, string>;
  crosses: CellId[];
  notes: Record<CellId, string[]>;
  usedClues: number[];
  auto: boolean;
  warnings: boolean;
}

export function emptyState(bundle: Bundle): State {
  return {
    placed: {}, crosses: [], notes: {}, usedClues: [],
    auto: bundle.autoMark?.default ?? false, warnings: true,
  };
}

export function cellId(row: number, col: number): CellId {
  return `r${row}c${col}`;
}

export function parseCell(id: CellId): [number, number] {
  const match = /^r(\d+)c(\d+)$/.exec(id);
  if (!match) throw new Error(`not a cell id: ${id}`);
  return [Number(match[1]), Number(match[2])];
}

export function allCells(bundle: Bundle): CellId[] {
  if (bundle.assign) return bundle.assign.items.map((item) => item.id);
  if (bundle.links) return bundle.links.segments.map((segment) => segment.id);
  const [rows, cols] = bundle.size;
  const out: CellId[] = [];
  for (let r = 1; r <= rows; r++) for (let c = 1; c <= cols; c++) out.push(cellId(r, c));
  return out;
}

/** Cells the player can never change: blocked squares and givens. */
export function locked(bundle: Bundle, cell: CellId): boolean {
  return (bundle.assign !== undefined && !bundle.assign.items.some((item) => item.id === cell))
    || (bundle.links !== undefined && !bundle.links.segments.some((segment) => segment.id === cell))
    || (bundle.placement?.blocked ?? []).includes(cell) || cell in (bundle.givens ?? {});
}

/** Set a segment count; zero is absence, never a stored piece or a cell coordinate. */
export function setSegment(bundle: Bundle, state: State, id: string, value: string): State {
  const segment = bundle.links?.segments.find((candidate) => candidate.id === id);
  if (!segment || !segment.values.includes(value) || locked(bundle, id)) return state;
  const placed = { ...state.placed };
  if (value === "0") delete placed[id];
  else placed[id] = value;
  return { ...state, placed, crosses: state.crosses.filter((other) => other !== id) };
}

export function cycleSegment(bundle: Bundle, state: State, id: string): State {
  const values = bundle.links?.segments.find((segment) => segment.id === id)?.values;
  if (!values?.length) return state;
  const next = values[(values.indexOf(state.placed[id] ?? "0") + 1) % values.length];
  return setSegment(bundle, state, id, next);
}

/** Crossing and node-capacity feedback from visible rules only, including replacements. */
export function segmentConflict(bundle: Bundle, state: State, id: string):
  { kind: "crossing" | "total"; at: string } | null {
  if (!state.warnings) return null;
  const links = bundle.links;
  const segment = links?.segments.find((candidate) => candidate.id === id);
  if (!links || !segment || !Number(state.placed[id])) return null;
  const crossing = segment.conflicts.find((other) => Number(state.placed[other]) > 0);
  if (crossing) return { kind: "crossing", at: crossing };
  for (const endpoint of segment.endpoints) {
    const node = links.nodes.find((node) => node.id === endpoint);
    const total = node?.max ?? node?.total;
    const count = links.segments.filter((edge) => edge.endpoints.includes(endpoint))
      .reduce((sum, edge) => sum + Number(state.placed[edge.id] ?? 0), 0);
    if (total !== undefined && count > total) return { kind: "total", at: endpoint };
  }
  return null;
}

const KNIGHT = [[1, 2], [2, 1], [-1, 2], [-2, 1], [1, -2], [2, -1], [-1, -2], [-2, -1]];

const peerIndex = new WeakMap<Bundle, Map<CellId, PeerGroup[]>>();

/** The cells that may not hold `item` too once `cell` holds it, by the bundle's peer groups. */
export function peerCells(bundle: Bundle, cell: CellId, item: string): CellId[] {
  let index = peerIndex.get(bundle);
  if (!index) {
    index = new Map();
    for (const group of bundle.peers ?? []) {
      for (const member of group.cells) index.set(member, [...(index.get(member) ?? []), group]);
    }
    peerIndex.set(bundle, index);
  }
  const out = new Set<CellId>();
  for (const group of index.get(cell) ?? []) {
    if (group.items && !group.items.includes(item)) continue;
    for (const other of group.cells) if (other !== cell) out.add(other);
  }
  return [...out];
}

/** Explain an equal-item conflict without consulting the hidden solution. */
export function placementConflict(bundle: Bundle, state: State, cell: CellId, item: string):
  { cell: CellId; description?: string } | null {
  if (!state.warnings) return null;
  const pieces = occupied(bundle, state);
  for (const group of bundle.peers ?? []) {
    if (!group.cells.includes(cell) || (group.items && !group.items.includes(item))) continue;
    const other = group.cells.find((peer) => peer !== cell && pieces[peer] === item);
    if (other) return { cell: other, description: group.description };
  }
  const neighbour = conflictingRegionColour(bundle, pieces, cell, item);
  if (neighbour) return { cell: neighbour };
  const pair = incompatiblePair(bundle, pieces, cell, item);
  if (pair) return { cell: pair, description: bundle.language === "nl" ? "gedrukte relatie" : "printed relation" };
  if (bundle.pathAdjacency) {
    const near = scopeCells(bundle, bundle.pathAdjacency === "king" ? "neighbors8" : "neighbors4", cell);
    const other = Object.entries(pieces).find(([at, value]) => at !== cell &&
      (value === item || (Math.abs(Number(value) - Number(item)) === 1 && !near.includes(at))));
    if (other) return other[1] === item ? { cell: other[0] }
      : { cell: other[0], description: bundle.language === "nl"
        ? "opeenvolgende waarden moeten elkaar raken" : "consecutive values must touch" };
  }
  return null;
}

export function conflictingRegionColour(
  bundle: Bundle, pieces: Record<CellId, string>, cell: CellId, item: string,
): CellId | undefined {
  const region = bundle.regions?.[cell];
  if (!region || !bundle.regionBorders) return undefined;
  const adjacent = bundle.regionBorders.filter((border) => border.includes(region))
    .map(([a, b]) => a === region ? b : a);
  return Object.keys(pieces).find((at) =>
    pieces[at] === item && adjacent.includes(bundle.regions?.[at] ?? ""));
}

function incompatiblePair(
  bundle: Bundle, pieces: Record<CellId, string>, cell: CellId, item: string,
): CellId | undefined {
  for (const { cells: [first, second], op } of bundle.pairs ?? []) {
    if (cell !== first && cell !== second) continue;
    const other = cell === first ? second : first;
    if (!(other in pieces)) continue;
    const a = cell === first ? item : pieces[first];
    const b = cell === second ? item : pieces[second];
    const holds = op === "equal" ? a === b : op === "different" ? a !== b
      : op === "less" ? Number(a) < Number(b)
      : op === "double" ? Math.max(Number(a), Number(b)) === 2 * Math.min(Number(a), Number(b))
      : Math.abs(Number(a) - Number(b)) === 1;
    if (!holds) return other;
  }
  return undefined;
}

/** The cells of `scope` that contain `cell`, without `cell` itself; `item` is what `cell` holds. */
export function scopeCells(bundle: Bundle, scope: Scope["scope"], cell: CellId, item = ""): CellId[] {
  const [row, col] = parseCell(cell);
  const [rows, cols] = bundle.size;
  const inside = ([r, c]: number[]) => r >= 1 && r <= rows && c >= 1 && c <= cols;
  const offsets = (list: number[][]) =>
    list.map(([dr, dc]) => [row + dr, col + dc]).filter(inside).map(([r, c]) => cellId(r, c));
  switch (scope) {
    case "row":
      return Array.from({ length: cols }, (_, c) => cellId(row, c + 1)).filter((other) => other !== cell);
    case "col":
      return Array.from({ length: rows }, (_, r) => cellId(r + 1, col)).filter((other) => other !== cell);
    case "region": {
      const region = bundle.regions?.[cell];
      if (region === undefined) return [];
      return allCells(bundle).filter((other) => other !== cell && bundle.regions?.[other] === region);
    }
    case "neighbors4":
      return offsets([[1, 0], [-1, 0], [0, 1], [0, -1]]);
    case "neighbors8":
    case "king":
      return offsets([[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]);
    case "knight":
      return offsets(KNIGHT);
    case "peers":
      return peerCells(bundle, cell, item);
  }
}

/** Every placement on the board: the puzzle's givens and the player's pieces. */
export function occupied(bundle: Bundle, state: State): Record<CellId, string> {
  return { ...state.placed, ...(bundle.givens ?? {}) };
}

export function roomOccupants(bundle: Bundle, state: State, room: string): string[] {
  return bundle.assign?.items
    .map((item) => item.id)
    .filter((item) => state.placed[item] === room) ?? [];
}

export interface CapacityConflict {
  room: string;
  count: number;
  capacity: number;
}

/** Capacity feedback from the visible bundle only, never the stored solution. */
export function capacityConflict(
  bundle: Bundle,
  state: State,
  room: string,
): CapacityConflict | null {
  const target = bundle.assign?.targets.find((candidate) => candidate.id === room);
  if (!target || !state.warnings) return null;
  const count = roomOccupants(bundle, state, room).length;
  return count > target.capacity ? { room, count, capacity: target.capacity } : null;
}

/** Give `person` to `room`, or take them out if they are already there. */
export function assignPerson(
  bundle: Bundle,
  state: State,
  person: string,
  room: string,
): State {
  if (!bundle.assign || locked(bundle, person)
    || !bundle.assign.targets.some((target) => target.id === room)) return state;
  const placed = { ...state.placed };
  if (placed[person] === room) delete placed[person];
  else placed[person] = room;
  return { ...state, placed };
}

/**
 * The cells auto-marked with a cross: derived from the placements, never stored,
 * so removing a piece or undoing a move cleans up its crosses by itself.
 */
export function autoMarks(bundle: Bundle, state: State): Set<CellId> {
  const marks = new Set<CellId>();
  if (!state.auto || !bundle.autoMark) return marks;
  const pieces = occupied(bundle, state);
  for (const [cell, item] of Object.entries(pieces)) {
    for (const rule of bundle.autoMark.onPlace) {
      const others = scopeCells(bundle, rule.scope, cell, item);
      if (rule.whenFull !== undefined) {
        const count = 1 + others.filter((other) => other in pieces).length;
        if (count < rule.whenFull) continue;
      }
      for (const other of others) marks.add(other);
    }
  }
  for (const cell of Object.keys(pieces)) marks.delete(cell);
  for (const cell of bundle.placement?.blocked ?? []) marks.delete(cell);
  return marks;
}

/**
 * Which drawing a cell of a joined item shows: the segment its orthogonal
 * neighbours call for. A run of ships grows a rounded bow and stern this way,
 * while the palette button stays one plain square.
 */
export function joinedShape(
  bundle: Bundle,
  state: State,
  cell: CellId,
  item: string,
): "single" | "middle" | "north" | "south" | "east" | "west" | null {
  if (!bundle.joins?.some((join) => join.item === item)) return null;
  const pieces = occupied(bundle, state);
  const [row, col] = parseCell(cell);
  const holds = (dr: number, dc: number) => pieces[cellId(row + dr, col + dc)] === item;
  const north = holds(-1, 0);
  const south = holds(1, 0);
  const west = holds(0, -1);
  const east = holds(0, 1);
  // A cell with a neighbour in both directions is a bend, which no ship may be:
  // draw it as a middle segment and leave the conflict to the clash outline.
  if ((north || south) && (west || east)) return "middle";
  if (north || south) {
    if (north && south) return "middle";
    // The cap faces away from the neighbour: a ship growing south has its bow north.
    return north ? "south" : "north";
  }
  if (west || east) {
    if (west && east) return "middle";
    return west ? "east" : "west";
  }
  return "single";
}

/**
 * The palette items the board already holds, so the palette can cross them out
 * like an auto-marked cell.
 *
 * Only when auto-mark is switched on — the same toggle that greys the cells a
 * piece rules out — and only for items that appear at most once per board. A
 * mine or a star may be placed many times, so its button is never crossed.
 */
export function usedItems(bundle: Bundle, state: State): Set<string> {
  if (bundle.assign) return new Set();
  if (!state.auto || !bundle.autoMark || bundle.placement?.perItem !== 1) return new Set();
  return new Set(Object.values(occupied(bundle, state)));
}

/**
 * Pencil marks ruled out by a placement: `cell` maps to the noted items that a
 * peer already holds. Derived like the auto marks, so they come back on undo.
 */
export function struckNotes(bundle: Bundle, state: State): Map<CellId, Set<string>> {
  const struck = new Map<CellId, Set<string>>();
  if (!state.auto) return struck;
  const pieces = occupied(bundle, state);
  for (const [cell, items] of Object.entries(state.notes)) {
    if (cell in pieces) continue;
    for (const item of items) {
      if (peerCells(bundle, cell, item).some((other) => pieces[other] === item)
        || incompatiblePair(bundle, pieces, cell, item)) {
        if (!struck.has(cell)) struck.set(cell, new Set());
        struck.get(cell)!.add(item);
      }
    }
  }
  return struck;
}

/** Add or remove the pencil mark `item` on an empty `cell`. */
export function toggleNote(bundle: Bundle, state: State, cell: CellId, item: string): State {
  if (!bundle.notes || locked(bundle, cell) || cell in state.placed) return state;
  const current = state.notes[cell] ?? [];
  const order = (bundle.palette ?? []).map((entry) => entry.id);
  const next = current.includes(item)
    ? current.filter((other) => other !== item)
    : [...current, item].sort((a, b) => order.indexOf(a) - order.indexOf(b));
  const notes = { ...state.notes };
  if (next.length > 0) notes[cell] = next;
  else delete notes[cell];
  return { ...state, notes };
}

/** Place `item` on `cell`, or take it off if it is already there. */
export function place(bundle: Bundle, state: State, cell: CellId, item: string): State {
  if (locked(bundle, cell)) return state;
  if (bundle.assign) return assignPerson(bundle, state, cell, item);
  if (bundle.links) return setSegment(bundle, state, cell, state.placed[cell] === item ? "0" : item);
  const placed = { ...state.placed };
  if (placed[cell] === item) {
    delete placed[cell];
  } else {
    if (bundle.placement?.perItem === 1) {
      for (const [other, there] of Object.entries(placed)) if (there === item) delete placed[other];
    }
    placed[cell] = item;
  }
  return { ...state, placed, crosses: state.crosses.filter((other) => other !== cell) };
}

/** Empty `cell`: no piece, no manual cross and no pencil marks. */
export function clearCell(bundle: Bundle, state: State, cell: CellId): State {
  if (locked(bundle, cell)) return state;
  const placed = { ...state.placed };
  delete placed[cell];
  const notes = { ...state.notes };
  delete notes[cell];
  return { ...state, placed, notes, crosses: state.crosses.filter((other) => other !== cell) };
}

/** Set or remove a manual cross; `on` undefined toggles it and replaces any piece. */
export function setCross(bundle: Bundle, state: State, cell: CellId, on?: boolean): State {
  if (bundle.assign || locked(bundle, cell)) return state;
  const has = state.crosses.includes(cell);
  const want = on ?? !has;
  if (want === has && (!want || !(cell in state.placed))) return state;
  const placed = { ...state.placed };
  if (want) delete placed[cell];
  const crosses = [...state.crosses.filter((other) => other !== cell)];
  if (want) crosses.push(cell);
  return { ...state, placed, crosses };
}

export function toggleClue(state: State, index: number): State {
  const usedClues = state.usedClues.includes(index)
    ? state.usedClues.filter((other) => other !== index)
    : [...state.usedClues, index].sort((a, b) => a - b);
  return { ...state, usedClues };
}

export type Verdict =
  | { status: "solved" }
  | { status: "incomplete"; missing: number }
  | { status: "wrong"; wrong: number };

/** Compare the player's pieces with the solution; crosses count as empty. */
export function check(bundle: Bundle, state: State): Verdict {
  // Assignment bundles compare the stored person -> container solution. The
  // solver proves the solution unique, so an equal assignment is the only valid
  // answer; there is no alternative-looking arrangement to accept.
  const solution = bundle.solution ?? {};
  const givens = bundle.givens ?? {};
  let wrong = 0;
  let missing = 0;
  for (const [cell, item] of Object.entries(state.placed)) {
    if (cell in givens) continue;
    if (solution[cell] !== item) wrong++;
  }
  for (const [cell, item] of Object.entries(solution)) {
    if (cell in givens) continue;
    if (state.placed[cell] === undefined && item !== undefined) missing++;
  }
  if (wrong > 0) return { status: "wrong", wrong };
  if (missing > 0) return { status: "incomplete", missing };
  return { status: "solved" };
}

/** Undo and redo over whole states. */
export class History {
  private past: State[] = [];
  private future: State[] = [];

  constructor(public current: State) {}

  push(next: State): boolean {
    if (JSON.stringify(next) === JSON.stringify(this.current)) return false;
    this.past.push(this.current);
    this.future = [];
    this.current = next;
    return true;
  }

  undo(): boolean {
    const previous = this.past.pop();
    if (!previous) return false;
    this.future.push(this.current);
    this.current = previous;
    return true;
  }

  redo(): boolean {
    const next = this.future.pop();
    if (!next) return false;
    this.past.push(this.current);
    this.current = next;
    return true;
  }

  get canUndo(): boolean {
    return this.past.length > 0;
  }

  get canRedo(): boolean {
    return this.future.length > 0;
  }
}

/** Read a saved state, ignoring anything that no longer fits the puzzle. */
export function restore(bundle: Bundle, saved: unknown): State {
  const state = emptyState(bundle);
  if (typeof saved !== "object" || saved === null) return state;
  const raw = saved as Record<keyof State, unknown>;
  const assign = bundle.assign;
  const keys = new Set(assign ? assign.items.map((item) => item.id) : allCells(bundle));
  const values = new Set(
    assign ? assign.targets.map((target) => target.id) : (bundle.palette ?? []).map((item) => item.id),
  );
  const free = (key: unknown): key is CellId =>
    typeof key === "string" && keys.has(key) && !locked(bundle, key);
  if (typeof raw.placed === "object" && raw.placed !== null) {
    for (const [key, value] of Object.entries(raw.placed)) {
      if (free(key) && typeof value === "string" && values.has(value)) state.placed[key] = value;
    }
  }
  if (!assign && Array.isArray(raw.crosses)) {
    state.crosses = [...new Set(raw.crosses)].filter((cell) => free(cell) && !(cell in state.placed));
  }
  if (!assign && bundle.notes && typeof raw.notes === "object" && raw.notes !== null) {
    for (const [cell, noted] of Object.entries(raw.notes)) {
      if (!keys.has(cell) || locked(bundle, cell) || !Array.isArray(noted)) continue;
      const kept = [...values].filter((item) => noted.includes(item));
      if (kept.length > 0) state.notes[cell] = kept;
    }
  }
  if (Array.isArray(raw.usedClues)) {
    state.usedClues = [...new Set(raw.usedClues)]
      .filter((n): n is number => Number.isInteger(n) && n >= 0 && n < bundle.clues.length)
      .sort((a, b) => a - b);
  }
  if (typeof raw.auto === "boolean") state.auto = raw.auto;
  if (typeof raw.warnings === "boolean") state.warnings = raw.warnings;
  return state;
}
