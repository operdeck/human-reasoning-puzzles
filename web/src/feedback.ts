// Auto-mark and Warnings: feedback that reads the visible rules and the player's
// current entries only. Nothing here looks at the stored solution, the solver or
// any completion search, and nothing here changes a move's legality.
//
// Families differ only in the metadata their bundle carries. Every rule kind
// below is a primitive the exporter writes; there is no family name in this file.

import { occupied, parseCell, type Bundle, type CellId, type State } from "./game";

export interface CountRule {
  kind: "count";
  cells: CellId[];
  allowed: number[];
  label: string;
  items?: string[];
  target?: number;
  meter?: boolean;
  warn?: boolean;
  at?: CellId;
  mark?: boolean;
  overOnly?: boolean;
}

export interface SumRule {
  kind: "sum";
  cells: CellId[];
  target: number;
  op: "sum" | "product";
  label: string;
  weights?: number[];
  meter?: boolean;
  warn?: boolean;
  at?: CellId;
  unique?: boolean;
}

export interface TotalRule {
  kind: "total";
  items: string[];
  target: number;
  label: string;
  meter?: boolean;
  warn?: boolean;
  whenFull?: boolean;
}

export interface PairsRule {
  kind: "pairs";
  groups: { cells: CellId[]; pair: string; halves?: string[] }[];
  total: number;
  label: string;
  meter?: boolean;
}

export interface GenericRule {
  kind: string;
  label?: string;
  cells?: CellId[];
  lines?: (CellId[] | { label: string; cells: CellId[] })[];
  pairs?: ({ first: CellId; second: CellId; kind: string } | string[])[];
  adjacency?: "neighbors4" | "king";
  path?: [CellId, boolean][];
  target?: number;
  size?: number;
  runs?: number[];
  parity?: "even" | "odd";
  items?: string[];
  at?: CellId;
  meter?: boolean;
  warn?: boolean;
  mark?: boolean;
  item?: string;
  op?: string;
  scopes?: ("row" | "col" | "region")[];
  seen?: { always?: string[]; direct?: string[]; reflected?: string[] };
  groups?: { cells: CellId[]; pair: string }[];
  total?: number;
  whenFull?: boolean;
  unique?: boolean;
}

export type FeedbackRule = CountRule | SumRule | TotalRule | PairsRule | GenericRule;

export interface Strike {
  kind: "inequality" | "distinct";
  pairs: unknown[];
}

export interface Feedback {
  rules: FeedbackRule[];
  strikes?: Strike[];
  paletteOmitUsed?: boolean;
  values?: Record<CellId, string>;
}

/** A progress badge: the current total against a clue's target. */
export interface Meter {
  /** The cell the badge sits on; empty when the badge belongs under the board. */
  at?: CellId;
  label: string;
  text: string;
  state: "below" | "at" | "over";
}

export interface FeedbackResult {
  meters: Meter[];
  warnings: string[];
  marks: Set<CellId>;
  strikes: Map<CellId, Set<string>>;
}

type Values = Record<CellId, string | undefined>;

function valuesOf(bundle: Bundle, state: State): Values {
  return { ...state.placed, ...(bundle.givens ?? {}) };
}

function numberOf(bundle: Bundle, id: string | undefined, cell: CellId): number | undefined {
  const printed = bundle.feedback?.values?.[cell];
  if (printed !== undefined) return Number(printed);
  if (id === undefined) return undefined;
  const parsed = Number(id);
  return Number.isFinite(parsed) ? parsed : undefined;
}

function itemLabel(bundle: Bundle, item: string): string {
  return bundle.palette?.find((entry) => entry.id === item)?.label ?? item;
}

function runsOf(flags: boolean[]): number[] {
  const runs: number[] = [];
  let length = 0;
  for (const flag of flags) {
    if (flag) length++;
    else if (length) {
      runs.push(length);
      length = 0;
    }
  }
  if (length) runs.push(length);
  return runs;
}

function visibleCount(seen: number[]): number {
  let best = 0;
  let count = 0;
  for (const value of seen) {
    if (value > best) {
      best = value;
      count++;
    }
  }
  return count;
}

function isRectangle(cells: CellId[]): boolean {
  if (cells.length === 0) return false;
  const points = cells.map(parseCell);
  const rows = points.map(([row]) => row);
  const cols = points.map(([, col]) => col);
  const top = Math.min(...rows);
  const bottom = Math.max(...rows);
  const left = Math.min(...cols);
  const right = Math.max(...cols);
  if ((bottom - top + 1) * (right - left + 1) !== cells.length) return false;
  const seen = new Set(cells);
  for (let row = top; row <= bottom; row++) {
    for (let col = left; col <= right; col++) if (!seen.has(`r${row}c${col}`)) return false;
  }
  return true;
}

function meterState(count: number, target: number): Meter["state"] {
  return count > target ? "over" : count === target ? "at" : "below";
}
interface Sink {
  nl: boolean;
  /** Every entry the board holds: givens plus what the player placed. */
  values: Values;
  meters: Meter[];
  warnings: string[];
  marks: Set<CellId>;
  strikes: Map<CellId, Set<string>>;
}

function sentence(sink: Sink, en: string, nl: string): string {
  return sink.nl ? nl : en;
}

function meter(
  rule: { at?: CellId; label?: string; meter?: boolean },
  cells: CellId[],
  count: number,
  target: number,
  sink: Sink,
): void {
  if (!rule.meter) return;
  sink.meters.push({
    at: rule.at ?? cells[0],
    label: rule.label ?? "",
    text: `${count}/${target}`,
    state: meterState(count, target),
  });
}

function strike(sink: Sink, cell: CellId, item: string): void {
  if (!sink.strikes.has(cell)) sink.strikes.set(cell, new Set());
  sink.strikes.get(cell)!.add(item);
}

function overReason(sink: Sink, label: string, count: number, target: number): string {
  return sentence(
    sink,
    `${label}: ${count} of ${target} — over.`,
    `${label}: ${count} van ${target} — te veel.`,
  );
}

function wrongReason(sink: Sink, label: string, count: number, target: number): string {
  return sentence(
    sink,
    `${label}: ${count} instead of ${target}.`,
    `${label}: ${count} in plaats van ${target}.`,
  );
}

function countRule(bundle: Bundle, state: State, rule: CountRule, sink: Sink): void {
  const values = sink.values;
  const palette = (bundle.palette ?? []).map((entry) => entry.id);
  const items = rule.items ?? palette;
  const holding = rule.cells.filter((cell) => items.includes(values[cell] ?? ""));
  const filled = rule.cells.length > 0 && rule.cells.every((cell) => values[cell] !== undefined);
  const ceiling = Math.max(...rule.allowed, 0);
  const target = rule.target ?? ceiling;
  meter(rule, rule.cells, holding.length, target, sink);
  if (rule.warn === false || !state.warnings) {
    if (rule.mark) for (const cell of holding) sink.marks.add(cell);
    return;
  }
  if (holding.length > ceiling) {
    sink.warnings.push(overReason(sink, rule.label, holding.length, ceiling));
  } else if (filled && !rule.allowed.includes(holding.length) && !rule.overOnly) {
    sink.warnings.push(wrongReason(sink, rule.label, holding.length, target));
  }
  if (rule.mark) for (const cell of holding) sink.marks.add(cell);
}

function sumRule(bundle: Bundle, state: State, rule: SumRule, sink: Sink): void {
  const values = sink.values;
  const known = rule.cells.map((cell, index) => {
    // A weighted line marks its cells (Kakurasu); there the weight is the value.
    const raw = rule.weights
      ? values[cell] !== undefined
        ? 1
        : undefined
      : numberOf(bundle, values[cell], cell);
    const weight = rule.weights?.[index] ?? 1;
    return { cell, raw, weighted: raw === undefined ? undefined : raw * weight };
  });
  const placed = known.filter((entry) => entry.weighted !== undefined);
  const product = rule.op === "product";
  const total = product
    ? placed.reduce((result, entry) => result * entry.weighted!, 1)
    : placed.reduce((result, entry) => result + entry.weighted!, 0);
  const complete = rule.cells.length > 0 && placed.length === rule.cells.length;
  if (complete || rule.meter) meter(rule, rule.cells, total, rule.target, sink);
  if (rule.warn === false || !state.warnings) return;
  if (rule.unique) {
    const seen = new Set<number>();
    for (const { cell, raw } of placed) {
      if (raw === undefined) continue;
      if (seen.has(raw)) {
        sink.warnings.push(
          sentence(sink, `${rule.label}: ${raw} appears twice.`, `${rule.label}: ${raw} staat er twee keer in.`),
        );
        sink.marks.add(cell);
        break;
      }
      seen.add(raw);
    }
  }
  if (!complete) {
    // Only a sum of non-negative values is already too much before it is full.
    if (!product && total > rule.target) {
      sink.warnings.push(overReason(sink, rule.label, total, rule.target));
    }
    return;
  }
  if (total !== rule.target) sink.warnings.push(wrongReason(sink, rule.label, total, rule.target));
}

function everyCellPlaced(bundle: Bundle, state: State): boolean {
  const [rows, cols] = bundle.size;
  for (let row = 1; row <= rows; row++) {
    for (let col = 1; col <= cols; col++) {
      const cell = `r${row}c${col}`;
      if ((bundle.placement?.blocked ?? []).includes(cell)) continue;
      if (state.placed[cell] === undefined && bundle.givens?.[cell] === undefined) return false;
    }
  }
  return true;
}

function totalRule(bundle: Bundle, state: State, rule: TotalRule, sink: Sink): void {
  const board = occupied(bundle, state);
  const count = Object.values(board).filter((item) => rule.items.includes(item)).length;
  const full = everyCellPlaced(bundle, state);
  if (rule.whenFull && !full) return;
  meter(rule, [], count, rule.target, sink);
  if (rule.warn === false || !state.warnings) return;
  if (count > rule.target) sink.warnings.push(overReason(sink, rule.label, count, rule.target));
  else if (full && count !== rule.target) {
    sink.warnings.push(wrongReason(sink, rule.label, count, rule.target));
  }
}

function pairsRule(_bundle: Bundle, state: State, rule: PairsRule, sink: Sink): void {
  const values = sink.values;
  // A group is finished only when its cells hold the two matching halves, so a
  // half placed for another corridor never counts as this domino.
  const done = rule.groups.filter((group) =>
    group.cells.every((cell, index) => {
      const held = values[cell];
      const halves = group.halves;
      return held !== undefined && (halves === undefined || held === halves[index]);
    }),
  );
  meter(rule, [], done.length, rule.total, sink);
  if (!state.warnings) return;
  const used = new Map<string, CellId[]>();
  for (const group of done) {
    const before = used.get(group.pair);
    if (before) {
      sink.warnings.push(
        sentence(
          sink,
          `${rule.label}: domino ${group.pair} appears twice (${before[0]} and ${group.cells[0]}).`,
          `${rule.label}: domino ${group.pair} staat er twee keer (${before[0]} en ${group.cells[0]}).`,
        ),
      );
    } else {
      used.set(group.pair, group.cells);
    }
  }
}

function filled(values: Values, cells: CellId[]): boolean {
  return cells.length > 0 && cells.every((cell) => values[cell] !== undefined);
}

function numbers(bundle: Bundle, values: Values, cells: CellId[]): (number | undefined)[] {
  return cells.map((cell) => numberOf(bundle, values[cell], cell));
}

function visibilityRule(bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const cells = rule.cells ?? [];
  const target = rule.target ?? 0;
  if (!filled(values, cells)) return;
  const seen = numbers(bundle, values, cells).map((value) => value ?? 0);
  const count = visibleCount(seen);
  meter({ ...rule, meter: true }, cells, count, target, sink);
  if (state.warnings && count !== target) {
    sink.warnings.push(wrongReason(sink, rule.label ?? "", count, target));
  }
}

function sandwichRule(bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const cells = rule.cells ?? [];
  const target = rule.target ?? 0;
  const size = rule.size ?? 0;
  if (!filled(values, cells)) return;
  const seen = numbers(bundle, values, cells);
  const low = seen.indexOf(1);
  const high = seen.indexOf(size);
  const count = low < 0 || high < 0 ? 0 : seen.slice(Math.min(low, high) + 1, Math.max(low, high))
    .reduce<number>((sum, value) => sum + (value ?? 0), 0);
  meter({ ...rule, meter: true }, cells, count, target, sink);
  if (state.warnings && low >= 0 && high >= 0 && count !== target) {
    sink.warnings.push(wrongReason(sink, rule.label ?? "", count, target));
  }
}

function arrowRule(bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const cells = rule.cells ?? [];
  if (cells.length < 2) return;
  const [bulb, ...tail] = numbers(bundle, values, cells);
  const known = tail.filter((value): value is number => value !== undefined);
  const total = known.reduce((sum, value) => sum + value, 0);
  if (bulb !== undefined) meter({ ...rule, meter: true }, cells, total, bulb, sink);
  if (!state.warnings || bulb === undefined) return;
  if (known.length === tail.length && total !== bulb) {
    sink.warnings.push(wrongReason(sink, rule.label ?? "", total, bulb));
  } else if (total > bulb) {
    sink.warnings.push(overReason(sink, rule.label ?? "", total, bulb));
  }
}

function parityRule(bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const cell = (rule.cells ?? [])[0];
  if (cell === undefined) return;
  const value = numberOf(bundle, values[cell], cell);
  if (value === undefined) return;
  const odd = rule.parity === "odd";
  const ok = value % 2 === (odd ? 1 : 0);
  meter({ ...rule, meter: true }, [cell], ok ? 1 : 0, 1, sink);
  if (state.warnings && !ok) {
    sink.warnings.push(
      sentence(
        sink,
        `${rule.label}: ${cell} holds ${value}.`,
        `${rule.label}: ${cell} heeft ${value}.`,
      ),
    );
  }
}

function runsRule(_bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const cells = rule.cells ?? [];
  if (!filled(values, cells)) return;
  const got = runsOf(cells.map((cell) => values[cell] !== undefined));
  const want = rule.runs ?? [];
  const same = got.length === want.length && got.every((length, index) => length === want[index]);
  meter({ ...rule, meter: true }, cells, same ? 1 : 0, 1, sink);
  if (state.warnings && !same) {
    sink.warnings.push(
      sentence(
        sink,
        `${rule.label}: runs ${got.join(" ") || "0"} instead of ${want.join(" ") || "0"}.`,
        `${rule.label}: reeksen ${got.join(" ") || "0"} in plaats van ${want.join(" ") || "0"}.`,
      ),
    );
  }
}

function sightRule(_bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const path = rule.path ?? [];
  const cells = path.map(([cell]) => cell);
  if (!filled(values, cells)) return;
  const seen = rule.seen ?? {};
  const count = path.filter(([cell, flipped]) => {
    const item = values[cell];
    if (item === undefined) return false;
    if ((seen.always ?? []).includes(item)) return true;
    if (flipped) return (seen.reflected ?? []).includes(item);
    return (seen.direct ?? []).includes(item);
  }).length;
  const target = rule.target ?? 0;
  meter({ ...rule, meter: true }, cells, count, target, sink);
  if (state.warnings && count !== target) {
    sink.warnings.push(wrongReason(sink, rule.label ?? "", count, target));
  }
}

function orderRule(_bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const cells = rule.cells ?? [];
  const filledCount = cells.filter((cell) => values[cell] !== undefined).length;
  meter({ ...rule, meter: true }, cells, filledCount, cells.length, sink);
  if (!state.warnings) return;
  let gap = false;
  for (const cell of cells) {
    if (values[cell] === undefined) gap = true;
    else if (gap) {
      sink.warnings.push(
        sentence(
          sink,
          `${rule.label}: ${cell} is filled after an empty cell.`,
          `${rule.label}: ${cell} is gevuld na een leeg vak.`,
        ),
      );
      return;
    }
  }
}

function sequenceRule(bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const king = rule.adjacency === "king";
  const at = new Map<number, CellId>();
  for (const [cell, item] of Object.entries(values)) {
    const value = numberOf(bundle, item, cell);
    if (value === undefined) continue;
    const before = at.get(value);
    if (before !== undefined && state.warnings) {
      sink.warnings.push(
        sentence(
          sink,
          `${rule.label}: ${value} appears twice (${before} and ${cell}).`,
          `${rule.label}: ${value} staat er twee keer (${before} en ${cell}).`,
        ),
      );
      return;
    }
    at.set(value, cell);
  }
  if (!state.warnings) return;
  for (const [value, cell] of at) {
    const next = at.get(value + 1);
    if (next === undefined) continue;
    const [row, col] = parseCell(cell);
    const [row2, col2] = parseCell(next);
    const dr = Math.abs(row - row2);
    const dc = Math.abs(col - col2);
    const touches = king ? Math.max(dr, dc) === 1 : dr + dc === 1;
    if (!touches) {
      sink.warnings.push(
        sentence(
          sink,
          `${rule.label}: ${value} and ${value + 1} do not touch (${cell}, ${next}).`,
          `${rule.label}: ${value} en ${value + 1} raken elkaar niet (${cell}, ${next}).`,
        ),
      );
    }
  }
}

function repeatRule(bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const shaded = new Set(rule.items ?? []);
  for (const line of rule.lines ?? []) {
    const cells = Array.isArray(line) ? line : line.cells;
    const seen = new Map<string, CellId>();
    for (const cell of cells) {
      if (shaded.has(values[cell] ?? "")) continue;
      const printed = bundle.feedback?.values?.[cell];
      if (printed === undefined) continue;
      const before = seen.get(printed);
      if (before === undefined) {
        seen.set(printed, cell);
        continue;
      }
      sink.marks.add(before);
      sink.marks.add(cell);
      if (state.warnings) {
        const label = Array.isArray(line) ? rule.label ?? "" : line.label;
        sink.warnings.push(
          sentence(
            sink,
            `${label}: ${printed} appears twice (${before} and ${cell}).`,
            `${label}: ${printed} staat er twee keer (${before} en ${cell}).`,
          ),
        );
      }
      break;
    }
  }
}

function adjacentRule(bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const items = rule.items;
  for (const pair of rule.pairs ?? []) {
    const [first, second] = Array.isArray(pair) ? pair : [pair.first, pair.second];
    const a = values[first];
    const b = values[second];
    if (a === undefined || b === undefined || a !== b) continue;
    if (items && !items.includes(a)) continue;
    sink.marks.add(first);
    sink.marks.add(second);
    if (state.warnings) {
      sink.warnings.push(
        sentence(
          sink,
          `${rule.label}: ${itemLabel(bundle, a)} sits side by side at ${first} and ${second}.`,
          `${rule.label}: ${itemLabel(bundle, a)} staat naast elkaar op ${first} en ${second}.`,
        ),
      );
    }
  }
}

function distinctRule(_bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  for (const pair of rule.pairs ?? []) {
    const [first, second] = Array.isArray(pair) ? pair : [pair.first, pair.second];
    const a = values[first];
    const b = values[second];
    if (a !== undefined) strike(sink, second, a);
    if (b !== undefined) strike(sink, first, b);
    if (a === undefined || b === undefined || a !== b) continue;
    sink.marks.add(first);
    sink.marks.add(second);
    if (state.warnings) {
      sink.warnings.push(
        sentence(
          sink,
          `${rule.label}: ${first} and ${second} are neighbours with the same colour.`,
          `${rule.label}: ${first} en ${second} zijn buren met dezelfde kleur.`,
        ),
      );
    }
  }
}

function linesRule(_bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const lines = (rule.lines ?? []).map((line) =>
    Array.isArray(line) ? { label: "", cells: line } : line,
  );
  if (!state.warnings) return;
  for (let index = 0; index < lines.length; index++) {
    for (let other = index + 1; other < lines.length; other++) {
      const first = lines[index];
      const second = lines[other];
      if (!filled(values, first.cells) || !filled(values, second.cells)) continue;
      const same = first.cells.every((cell, at) => values[cell] === values[second.cells[at]]);
      if (!same) continue;
      sink.warnings.push(
        sentence(
          sink,
          `${first.label} and ${second.label} read the same.`,
          `${first.label} en ${second.label} lezen hetzelfde.`,
        ),
      );
    }
  }
}

function holds(a: number, b: number, kind: string): boolean {
  if (kind === "lt") return a < b;
  if (kind === "consecutive") return Math.abs(a - b) === 1;
  if (kind === "ratio") return Math.max(a, b) === 2 * Math.min(a, b);
  if (kind === "equal") return a === b;
  return a !== b;
}

function compatible(candidate: number, placed: number, kind: string, first: boolean): boolean {
  return first ? holds(candidate, placed, kind) : holds(placed, candidate, kind);
}

function inequalityRule(bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const palette = (bundle.palette ?? []).map((entry) => Number(entry.id)).filter(Number.isFinite);
  for (const pair of rule.pairs ?? []) {
    if (Array.isArray(pair)) continue;
    const first = values[pair.first];
    const second = values[pair.second];
    const a = numberOf(bundle, first, pair.first);
    const b = numberOf(bundle, second, pair.second);
    // A placed value rules out candidates in its partner, in the notes only.
    if (b !== undefined) {
      for (const candidate of palette) {
        if (!compatible(candidate, b, pair.kind, true)) strike(sink, pair.first, String(candidate));
      }
    }
    if (a !== undefined) {
      for (const candidate of palette) {
        if (!compatible(candidate, a, pair.kind, false)) strike(sink, pair.second, String(candidate));
      }
    }
    if (a === undefined || b === undefined) continue;
    sink.marks.add(pair.first);
    sink.marks.add(pair.second);
    if (state.warnings && !holds(a, b, pair.kind)) {
      sink.warnings.push(
        sentence(
          sink,
          `${rule.label ?? ""}: ${pair.first} and ${pair.second} break their clue (${pair.kind}).`,
          `${rule.label ?? ""}: ${pair.first} en ${pair.second} botsen met hun aanwijzing (${pair.kind}).`,
        ),
      );
    }
  }
}

function onceRule(bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const [rows, cols] = bundle.size;
  const cells: CellId[] = [];
  for (let row = 1; row <= rows; row++) {
    for (let col = 1; col <= cols; col++) cells.push(`r${row}c${col}`);
  }
  for (const scope of rule.scopes ?? []) {
    const groups = new Map<string, CellId[]>();
    for (const cell of cells) {
      if (values[cell] === undefined) continue;
      const [row, col] = parseCell(cell);
      const key = scope === "row" ? `row ${row}` : scope === "col" ? `col ${col}` : `region ${bundle.regions?.[cell] ?? ""}`;
      groups.set(key, [...(groups.get(key) ?? []), cell]);
    }
    for (const [key, holding] of groups) {
      if (holding.length < 2) continue;
      for (const cell of holding) sink.marks.add(cell);
      if (!state.warnings) continue;
      sink.warnings.push(
        sentence(
          sink,
          `${key} holds more than one piece: ${holding.join(", ")}.`,
          `${key} bevat meer dan één stuk: ${holding.join(", ")}.`,
        ),
      );
    }
  }
}

function areaRule(_bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const item = rule.item ?? "";
  const target = rule.target ?? 0;
  const holding = (rule.cells ?? []).filter((cell) => values[cell] === item);
  const shaped = holding.length === target ? isRectangle(holding) : holding.length < target;
  if (rule.meter) {
    sink.meters.push({
      at: rule.at,
      label: rule.label ?? "",
      text: `${holding.length}/${target}`,
      // At the target area the badge is only green when the cells form the shape.
      state: holding.length > target || !shaped ? "over" : holding.length === target ? "at" : "below",
    });
  }
  if (!state.warnings) return;
  if (holding.length > target) {
    sink.warnings.push(overReason(sink, rule.label ?? "", holding.length, target));
  } else if (holding.length === target && !shaped) {
    sink.warnings.push(
      sentence(
        sink,
        `${rule.label}: the cells do not form one rectangle.`,
        `${rule.label}: de vakken vormen geen rechthoek.`,
      ),
    );
  }
}

function cageRule(bundle: Bundle, state: State, rule: GenericRule, sink: Sink): void {
  const values = sink.values;
  const cells = rule.cells ?? [];
  if (!filled(values, cells)) return;
  const seen = numbers(bundle, values, cells).map((value) => value ?? 0);
  const target = rule.target ?? 0;
  let total = 0;
  if (rule.op === "exact") total = seen[0] ?? 0;
  else if (rule.op === "-") total = Math.abs((seen[0] ?? 0) - (seen[1] ?? 0));
  else if (rule.op === "/") total = Math.max(...seen) / Math.min(...seen);
  else total = seen.reduce((sum, value) => sum + value, 0);
  if (!state.warnings || total === target) return;
  // Name the cells' own values: a quotient or a difference is not a value a
  // single cell "should have been", and saying so would read as hint.
  const [first, second] = seen;
  if (rule.op === "exact") {
    sink.warnings.push(
      sentence(
        sink,
        `${rule.label}: ${cells[0]} holds ${first}, not ${target}.`,
        `${rule.label}: ${cells[0]} heeft ${first}, niet ${target}.`,
      ),
    );
    return;
  }
  if (rule.op === "-" || rule.op === "/") {
    sink.warnings.push(
      sentence(
        sink,
        rule.op === "-"
          ? `${rule.label}: ${first} and ${second} do not differ by ${target}.`
          : `${rule.label}: ${first} and ${second} do not divide to ${target}.`,
        rule.op === "-"
          ? `${rule.label}: ${first} en ${second} verschillen niet met ${target}.`
          : `${rule.label}: ${first} en ${second} delen niet tot ${target}.`,
      ),
    );
    return;
  }
  sink.warnings.push(wrongReason(sink, rule.label ?? "", total, target));
}

/**
 * Everything the two toggles control, computed from the bundle's own rules and
 * the player's current entries. Meter lists are empty while Auto-mark is off and
 * warnings are empty while Warnings is off, so a toggle changes only its own layer.
 */
export function feedback(bundle: Bundle, state: State): FeedbackResult {
  const result: FeedbackResult = { meters: [], warnings: [], marks: new Set(), strikes: new Map() };
  const sink: Sink = {
    nl: bundle.language === "nl",
    values: valuesOf(bundle, state),
    meters: result.meters,
    warnings: result.warnings,
    marks: result.marks,
    strikes: result.strikes,
  };
  for (const rule of bundle.feedback?.rules ?? []) {
    dispatch(bundle, state, state.auto ? rule : { ...rule, meter: false }, sink);
  }
  peerReasons(bundle, state, sink);
  linkReasons(bundle, state, sink);
  assignReasons(bundle, state, sink);
  if (!state.auto) {
    result.marks = new Set();
    result.strikes = new Map();
  }
  return result;
}

function dispatch(bundle: Bundle, state: State, rule: FeedbackRule, sink: Sink): void {
  switch (rule.kind) {
    case "count":
      return countRule(bundle, state, rule as CountRule, sink);
    case "sum":
      return sumRule(bundle, state, rule as SumRule, sink);
    case "total":
      return totalRule(bundle, state, rule as TotalRule, sink);
    case "pairs":
      return pairsRule(bundle, state, rule as PairsRule, sink);
    case "visibility":
      return visibilityRule(bundle, state, rule, sink);
    case "sandwich":
      return sandwichRule(bundle, state, rule, sink);
    case "arrow":
      return arrowRule(bundle, state, rule, sink);
    case "parity":
      return parityRule(bundle, state, rule, sink);
    case "runs":
      return runsRule(bundle, state, rule, sink);
    case "sight":
      return sightRule(bundle, state, rule, sink);
    case "order":
      return orderRule(bundle, state, rule, sink);
    case "sequence":
      return sequenceRule(bundle, state, rule, sink);
    case "repeat":
      return repeatRule(bundle, state, rule, sink);
    case "adjacent":
      return adjacentRule(bundle, state, rule, sink);
    case "distinct":
      return distinctRule(bundle, state, rule, sink);
    case "lines":
      return linesRule(bundle, state, rule, sink);
    case "inequality":
      return inequalityRule(bundle, state, rule, sink);
    case "once":
      return onceRule(bundle, state, rule, sink);
    case "area":
      return areaRule(bundle, state, rule, sink);
    case "cage":
      return cageRule(bundle, state, rule, sink);
    default:
      return;
  }
}

/** Two equal pieces in a group that holds each item once. */
function peerReasons(bundle: Bundle, state: State, sink: Sink): void {
  if (!state.warnings) return;
  const board = occupied(bundle, state);
  const everyItem = (bundle.palette ?? []).map((entry) => entry.id);
  for (const group of bundle.peers ?? []) {
    for (const item of group.items ?? everyItem) {
      const holding = group.cells.filter((cell) => board[cell] === item);
      if (holding.length < 2) continue;
      const reason = group.description ? ` (${group.description})` : "";
      sink.warnings.push(
        sentence(
          sink,
          `${itemLabel(bundle, item)} appears ${holding.length} times in the same group: ${holding.join(", ")}${reason}.`,
          `${itemLabel(bundle, item)} staat ${holding.length} keer in dezelfde groep: ${holding.join(", ")}${reason}.`,
        ),
      );
    }
  }
}

/** A bridge crossing another, or an island carrying more bridges than its total. */
function linkReasons(bundle: Bundle, state: State, sink: Sink): void {
  if (!state.warnings) return;
  const links = bundle.links;
  if (!links) return;
  const linked = (id: string) => Number(state.placed[id] ?? 0);
  const order = new Map(links.segments.map((segment, index) => [segment.id, index]));
  for (const segment of links.segments) {
    if (!linked(segment.id)) continue;
    const crossing = segment.conflicts.find((other) => linked(other) > 0);
    if (crossing && (order.get(segment.id) ?? 0) < (order.get(crossing) ?? 0)) {
      sink.warnings.push(
        sentence(
          sink,
          `Connection ${segment.id} crosses ${crossing}.`,
          `Verbinding ${segment.id} kruist ${crossing}.`,
        ),
      );
    }
  }
  for (const node of links.nodes) {
    if (node.total === undefined) continue;
    const count = links.segments
      .filter((segment) => segment.endpoints.includes(node.id))
      .reduce((sum, segment) => sum + linked(segment.id), 0);
    if (count > node.total) {
      sink.warnings.push(
        sentence(
          sink,
          `${node.id} has ${count} connections, more than ${node.total}.`,
          `${node.id} heeft ${count} verbindingen, meer dan ${node.total}.`,
        ),
      );
    }
  }
}

/** A room that is full or over capacity: stated, never blocked. */
function assignReasons(bundle: Bundle, state: State, sink: Sink): void {
  if (!state.warnings) return;
  for (const target of bundle.assign?.targets ?? []) {
    const count = Object.values(state.placed).filter((room) => room === target.id).length;
    if (count < target.capacity) continue;
    sink.warnings.push(
      sentence(
        sink,
        `${target.label} is full (${count}/${target.capacity}).`,
        `${target.label} is vol (${count}/${target.capacity}).`,
      ),
    );
  }
}

/** The progress badges Auto-mark draws; empty while the toggle is off. */
export function feedbackMeters(bundle: Bundle, state: State): Meter[] {
  return state.auto ? feedback(bundle, state).meters : [];
}

/** The reasons Warnings states, in the puzzle's language. */
export function warningReasons(bundle: Bundle, state: State): string[] {
  return feedback(bundle, state).warnings;
}

/** Cells Auto-mark crosses because a rule they break names them. */
export function feedbackMarks(bundle: Bundle, state: State): Set<CellId> {
  return state.auto ? feedback(bundle, state).marks : new Set();
}

/** Palette items a placed neighbour rules out, for the pencil overlay only. */
export function candidateStrikes(bundle: Bundle, state: State): Map<CellId, Set<string>> {
  if (!state.auto) return new Map();
  return feedback(bundle, state).strikes;
}

