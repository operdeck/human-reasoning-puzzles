import { cellId, occupied, parseCell, scopeCells, type Bundle, type CellId, type State } from "./game";

/** A printed clue the exporter lets Auto-mark judge; the meaning is in the data, not here. */
type RuleBase = {
  /**
   * Whether a satisfied clue may show as met (green). A clue drawn over or around the
   * digits themselves (a cage, a Kakuro run, an arrow) exports `met: false`: it reports
   * only a broken state, because green there would claim the digits are right when it
   * only means the local sum holds. A clue printed apart from them (a sign, an edge
   * number, an island) turns green.
   */
  met?: boolean;
};

export type StatusRule = RuleBase &
  (
    | {
        kind: "cage";
        cells: CellId[];
        op: "=" | "+" | "x" | "-" | "/";
        target: number;
        distinct?: boolean;
        label: string;
        anchor?: string;
      }
    | ({
        kind: "count";
        cells: CellId[];
        item: string;
        target: number;
        weights?: number[];
      } & ({ surface: CellId; anchor?: never } | { anchor: string; surface?: never }))
    | {
        kind: "skyscraper" | "sandwich" | "arrow" | "parity";
        cells: CellId[];
        target: number;
        anchor: string;
      }
    | {
        kind: "pair";
        cells: CellId[];
        op: "less" | "greater" | "double" | "equal" | "different" | "consecutive";
        anchor: string;
      }
    | { kind: "matches"; cells: CellId[]; items: string[][]; target: number; anchor: string }
    | { kind: "runs"; cells: CellId[]; runs: number[]; item: string; anchor: string }
    | { kind: "binary"; cells: CellId[]; axis: "row" | "column"; anchor: string }
    | { kind: "rectangle"; item: string; target: number }
    | { kind: "component-area"; surface: CellId; markers: CellId[]; target: number; anchor: string }
  );

export type Status = "met" | "broken";

/** One coloured clue: the cells its outline covers, and why. */
export interface ClueStatus {
  cells: CellId[];
  anchor?: string;
  status: Status;
  text: string;
}

function digits(bundle: Bundle, state: State, cells: CellId[]): (number | null)[] {
  const pieces = occupied(bundle, state);
  return cells.map((cell) => (cell in pieces ? Number(pieces[cell]) : null));
}

function arithmetic(op: string, values: number[]): number | null {
  if (op === "=") return values[0];
  if (op === "+") return values.reduce((a, b) => a + b, 0);
  if (op === "x") return values.reduce((a, b) => a * b, 1);
  if (values.length !== 2) return null;
  const [high, low] = values[0] >= values[1] ? values : [values[1], values[0]];
  if (op === "-") return high - low;
  return low !== 0 && high % low === 0 ? high / low : null;
}

function cageHolds(rule: Extract<StatusRule, { kind: "cage" }>, values: number[]): boolean {
  if (rule.distinct && new Set(values).size !== values.length) return false;
  return arithmetic(rule.op, values) === rule.target;
}

function counted(bundle: Bundle, state: State, rule: Extract<StatusRule, { kind: "count" }>): number {
  const pieces = occupied(bundle, state);
  return rule.cells.reduce((total, cell, index) =>
    total + (pieces[cell] === rule.item ? (rule.weights?.[index] ?? 1) : 0), 0);
}

/** Whether two digits keep a relation a printed sign states. */
function pairHolds(op: string, first: number, second: number): boolean {
  if (op === "less") return first < second;
  if (op === "greater") return first > second;
  if (op === "consecutive") return Math.abs(first - second) === 1;
  if (op === "double") return Math.max(first, second) === 2 * Math.min(first, second);
  if (op === "equal") return first === second;
  if (op === "different") return first !== second;
  return true;
}

function lineTotal(kind: "skyscraper" | "sandwich" | "arrow" | "parity", values: number[]): number {
  if (kind === "arrow") return values.slice(1).reduce((sum, value) => sum + value, 0) - values[0];
  if (kind === "parity") return values[0] % 2;
  if (kind === "sandwich") {
    const a = values.indexOf(1), b = values.indexOf(values.length);
    return a < 0 || b < 0 ? -1
      : values.slice(Math.min(a, b) + 1, Math.max(a, b)).reduce((sum, value) => sum + value, 0);
  }
  let tallest = 0, visible = 0;
  for (const value of values) {
    if (value > tallest) {
      tallest = value;
      visible++;
    }
  }
  return visible;
}

function binaryConflict(
  bundle: Bundle, rule: Extract<StatusRule, { kind: "binary" }>,
  values: (string | undefined)[], pieces: Record<CellId, string>,
): boolean {
  if (["0", "1"].some((item) => values.filter((entry) => entry === item).length > values.length / 2)) return true;
  if (values.some((item, i) => item !== undefined && item === values[i + 1] && item === values[i + 2])) return true;
  return values.every((item) => item !== undefined) && (bundle.status ?? []).some((other) =>
    other.kind === "binary" && other !== rule && other.axis === rule.axis
    && other.cells.every((cell, i) => pieces[cell] === values[i]));
}

function runsMatch(values: string[], item: string, target: number[]): boolean {
  const runs: number[] = [];
  let run = 0;
  for (const value of values) {
    if (value === item) run++;
    else if (run) {
      runs.push(run);
      run = 0;
    }
  }
  if (run) runs.push(run);
  return runs.length === target.length && runs.every((length, i) => length === target[i]);
}

function rectangleStatus(rule: Extract<StatusRule, { kind: "rectangle" }>, pieces: Record<CellId, string>) {
  const cells = Object.keys(pieces).filter((cell) => pieces[cell] === rule.item);
  if (cells.length < rule.target) return null;
  const rows = cells.map((cell) => parseCell(cell)[0]);
  const cols = cells.map((cell) => parseCell(cell)[1]);
  const area = (Math.max(...rows) - Math.min(...rows) + 1) * (Math.max(...cols) - Math.min(...cols) + 1);
  return { cells, met: cells.length === rule.target && area === rule.target && cells.includes(rule.item) };
}

function componentArea(
  bundle: Bundle, rule: Extract<StatusRule, { kind: "component-area" }>, pieces: Record<CellId, string>,
) {
  const colour = pieces[rule.surface];
  if (!colour) return null;
  const seen = new Set([rule.surface]);
  const queue = [rule.surface];
  for (const cell of queue) {
    for (const next of scopeCells(bundle, "neighbors4", cell)) {
      if (pieces[next] === colour && !seen.has(next)) {
        seen.add(next);
        queue.push(next);
      }
    }
  }
  const rows = queue.map((cell) => parseCell(cell)[0]);
  const cols = queue.map((cell) => parseCell(cell)[1]);
  const bounds: CellId[] = [];
  for (let r = Math.min(...rows); r <= Math.max(...rows); r++) {
    for (let c = Math.min(...cols); c <= Math.max(...cols); c++) bounds.push(cellId(r, c));
  }
  // The bounding box must fit even if some of its cells are still blank.
  const broken = bounds.length > rule.target || bounds.some((cell) =>
    (pieces[cell] && pieces[cell] !== colour) || (cell !== rule.surface && rule.markers.includes(cell)));
  if (broken) return { bounds, met: false };
  return seen.size === rule.target ? { bounds, met: true } : null;
}

function nodeTotal(bundle: Bundle, state: State, node: CellId): number {
  return (bundle.links?.segments ?? [])
    .filter((segment) => segment.endpoints.includes(node))
    .reduce((sum, segment) => sum + Number(state.placed[segment.id] ?? 0), 0);
}

function said(bundle: Bundle, en: string, nl: string): string {
  return bundle.language === "nl" ? nl : en;
}

/**
 * The Auto-mark colours: a count clue or numbered node is met at its number and broken
 * above it; a cage is judged only once every cell holds a digit. Partial scopes stay neutral.
 */
export function clueStatuses(bundle: Bundle, state: State): ClueStatus[] {
  if (!state.auto) return [];
  const out: ClueStatus[] = [];
  const pieces = occupied(bundle, state);
  const add = (cells: CellId[], met: boolean, anchor?: string, label?: string, redOnly = false) => {
    // A digit clue the player has to work out never claims to be satisfied: green there
    // would say "these digits are right" when all it checked was one local sum.
    if (met && redOnly) return;
    out.push({
      cells, status: met ? "met" : "broken",
      ...(anchor ? { anchor } : {}),
      text: label
        ? (met ? said(bundle, `cage ${label}: total matches`, `kooi ${label}: klopt`)
          : said(bundle, `cage ${label}: total does not match`, `kooi ${label}: klopt niet`))
        : (met ? said(bundle, "Clue satisfied", "Aanwijzing klopt")
          : said(bundle, "Clue not satisfied", "Aanwijzing klopt niet")),
    });
  };
  for (const node of bundle.links?.nodes ?? []) {
    if (node.total === undefined) continue;
    const total = nodeTotal(bundle, state, node.id);
    if (total < node.total) continue;
    const met = total === node.total;
    out.push({
      cells: [node.id],
      ...(node.anchor ? { anchor: node.anchor } : {}),
      status: met ? "met" : "broken",
      text: met
        ? said(bundle, `island ${node.id}: target met`, `eiland ${node.id}: doel bereikt`)
        : said(bundle, `island ${node.id}: too many bridges`, `eiland ${node.id}: te veel bruggen`),
    });
  }
  for (const rule of bundle.status ?? []) {
    if (rule.kind === "rectangle") {
      const shape = rectangleStatus(rule, pieces);
      if (shape) add(shape.cells, shape.met);
      continue;
    }
    if (rule.kind === "component-area") {
      const shape = componentArea(bundle, rule, pieces);
      if (shape) add([], shape.met, rule.anchor);
      continue;
    }
    if (rule.kind === "count") {
      const total = counted(bundle, state, rule);
      if (total < rule.target) continue;
      const met = total === rule.target;
      if (met && rule.met === false) continue;
      out.push({
        cells: rule.surface ? [rule.surface] : [],
        anchor: rule.anchor,
        status: met ? "met" : "broken",
        text: met
          ? said(bundle, `Clue ${rule.target}: target met`, `Aanwijzing ${rule.target}: doel bereikt`)
          : said(bundle, `Clue ${rule.target}: target exceeded`, `Aanwijzing ${rule.target}: te veel`),
      });
      continue;
    }
    if (rule.kind === "binary" || rule.kind === "matches" || rule.kind === "runs") {
      const values = rule.cells.map((cell) => pieces[cell]);
      if (rule.cells.some((cell) => !(cell in pieces))) continue;
      const met = rule.kind === "binary" ? !binaryConflict(bundle, rule, values, pieces)
        : rule.kind === "runs" ? runsMatch(values, rule.item, rule.runs)
        : values.filter((item, i) => rule.items[i].includes(item)).length === rule.target;
      add([], met, rule.anchor, undefined, rule.met === false);
      continue;
    }
    if (rule.kind === "pair") {
      const [first, second] = digits(bundle, state, rule.cells);
      if (first === null || second === null) continue;
      const holds = pairHolds(rule.op, first, second);
      if (holds && rule.met === false) continue;
      out.push({
        cells: [], anchor: rule.anchor, status: holds ? "met" : "broken",
        text: holds ? said(bundle, "Sign holds", "Teken klopt")
          : said(bundle, "Sign broken", "Teken klopt niet"),
      });
      continue;
    }
    const values = digits(bundle, state, rule.cells).filter((value): value is number => value !== null);
    if (values.length !== rule.cells.length) continue;
    const met = rule.kind === "cage" ? cageHolds(rule, values) : lineTotal(rule.kind, values) === rule.target;
    add(
      rule.anchor ? [] : rule.cells, met, rule.anchor,
      rule.kind === "cage" && !rule.anchor ? rule.label : undefined,
      rule.met === false,
    );
  }
  return out;
}

/**
 * A warning about a printed clue the entry at `cell` just broke, using entered values only:
 * a count above its number, a partial sum or product already past its target, a repeat in a
 * no-repeat cage, or a full cage that does not make its target.
 *
 * Every sentence names `cell` first, so the player can see which entry caused it, and then
 * the clue or the other cell it clashes with.
 */
export function clueConflict(bundle: Bundle, state: State, cell: CellId): string | null {
  if (!state.warnings) return null;
  const pieces = occupied(bundle, state);
  const item = pieces[cell];
  if (bundle.filledAfterEmpty?.[cell]) {
    const at = bundle.filledAfterEmpty[cell];
    return said(bundle, `${cell}: ${at} is marked empty, so this cell cannot be filled.`,
      `${cell}: ${at} is leeg gemaakt, dus dit vakje kan niet gevuld zijn.`);
  }
  const limit = (bundle.limits ?? []).find((rule) => rule.item === item && rule.cells.includes(cell)
    && rule.cells.filter((at) => pieces[at] === item).length > rule.target);
  const total = bundle.totals?.[item];
  if (limit || (total !== undefined && Object.values(pieces).filter((value) => value === item).length > total)) {
    return said(bundle, `${cell}: too many placements (limit ${limit?.target ?? total}).`,
      `${cell}: te veel geplaatst (maximum ${limit?.target ?? total}).`);
  }
  const completed = (bundle.tilePairs ?? []).filter((pair) =>
    pair.cells.every((at, index) => pieces[at] === pair.items[index]));
  const tile = completed.find((pair) => pair.cells.includes(cell));
  const twin = tile && completed.find((other) =>
    other !== tile && other.key.every((n, i) => n === tile.key[i]));
  if (tile && twin) {
    return said(bundle,
      `${cell}: domino ${tile.key[0]}-${tile.key[1]} is already placed at ${twin.cells[0]} and ${twin.cells[1]}.`,
      `${cell}: domino ${tile.key[0]}-${tile.key[1]} staat al op ${twin.cells[0]} en ${twin.cells[1]}.`);
  }
  for (const rule of bundle.status ?? []) {
    if (rule.kind === "rectangle") {
      if (item !== rule.item) continue;
      const shape = rectangleStatus(rule, pieces);
      if (!shape || shape.met) continue;
      return shape.cells.length > rule.target
        ? said(bundle, `${cell}: this region is past its area of ${rule.target}.`,
          `${cell}: dit gebied is groter dan zijn oppervlak van ${rule.target}.`)
        : said(bundle, `${cell}: this region is no longer one rectangle around its clue.`,
          `${cell}: dit gebied is geen rechthoek meer rond zijn aanwijzing.`);
    }
    if (rule.kind === "component-area") {
      const shape = componentArea(bundle, rule, pieces);
      if (shape && !shape.met && shape.bounds.includes(cell)) {
        return said(bundle, `${cell}: this entry breaks the area clue at ${rule.surface}.`,
          `${cell}: deze invoer maakt de gebiedsaanwijzing op ${rule.surface} onmogelijk.`);
      }
      continue;
    }
    if (!rule.cells.includes(cell)) continue;
    if (rule.kind === "binary" || rule.kind === "matches" || rule.kind === "runs") {
      const values = rule.cells.map((at) => pieces[at]);
      const conflict = rule.kind === "binary" ? binaryConflict(bundle, rule, values, pieces)
        : rule.cells.every((at) => at in pieces) && (rule.kind === "runs"
          ? !runsMatch(values, rule.item, rule.runs)
          : values.filter((entry, i) => rule.items[i].includes(entry)).length !== rule.target);
      if (conflict) {
        return said(bundle, `${cell}: this entry leaves the line not matching its clue.`,
          `${cell}: deze invoer laat de lijn niet meer kloppen met zijn aanwijzing.`);
      }
      continue;
    }
    if (rule.kind === "count") {
      if (item === rule.item && counted(bundle, state, rule) > rule.target) {
        const line = rule.anchor?.match(/^(row|column)-(\d+)$/);
        if (line) {
          const where = said(bundle,
            `${line[1] === "row" ? "row" : "column"} ${Number(line[2]) + 1}`,
            `${line[1] === "row" ? "rij" : "kolom"} ${Number(line[2]) + 1}`);
          return said(bundle, `${cell}: ${where} allows only ${rule.target}.`,
            `${cell}: ${where} staat er maximaal ${rule.target} toe.`);
        }
        const clue = rule.surface ?? rule.anchor;
        return said(bundle, `${cell}: the clue at ${clue} allows only ${rule.target}.`,
          `${cell}: de aanwijzing op ${clue} staat er maximaal ${rule.target} toe.`);
      }
      continue;
    }
    if (rule.kind === "pair") {
      if (!rule.cells.includes(cell)) continue;
      const [first, second] = digits(bundle, state, rule.cells);
      if (first === null || second === null) continue;
      if (pairHolds(rule.op, first, second)) continue;
      const other = rule.cells[0] === cell ? rule.cells[1] : rule.cells[0];
      return said(bundle, `${cell}: this digit breaks the printed sign to ${other}.`,
        `${cell}: dit cijfer breekt het getekende teken naar ${other}.`);
    }
    const values = digits(bundle, state, rule.cells);
    const entered = values.filter((value): value is number => value !== null);
    if (rule.kind !== "cage") {
      const bulb = values[0];
      if (rule.kind === "arrow" && bulb !== null
        && values.slice(1).reduce<number>((sum, value) => sum + (value ?? 0), 0) > bulb) {
        return said(bundle,
          `${cell}: the arrow's digits already add up to more than the bulb at ${rule.cells[0]}.`,
          `${cell}: de cijfers op de pijl tellen al op tot meer dan de cirkel op ${rule.cells[0]}.`);
      }
      if (entered.length === values.length && lineTotal(rule.kind, entered) !== rule.target) {
        const got = lineTotal(rule.kind, entered);
        return said(bundle,
          `${cell}: this completes the clue with ${got} instead of ${rule.target}.`,
          `${cell}: hiermee komt de aanwijzing op ${got} in plaats van ${rule.target}.`);
      }
      continue;
    }
    if (rule.distinct && new Set(entered).size !== entered.length) {
      return said(bundle, `${cell}: cage ${rule.label} repeats a digit.`,
        `${cell}: kooi ${rule.label} herhaalt een cijfer.`);
    }
    if (entered.length === values.length) {
      if (!cageHolds(rule, entered)) {
        const got = arithmetic(rule.op, entered);
        return said(
          bundle,
          `${cell}: cage ${rule.label} makes ${got} instead of ${rule.target}.`,
          `${cell}: kooi ${rule.label} komt op ${got} in plaats van ${rule.target}.`,
        );
      }
      continue;
    }
    const positive = entered.every((value) => value > 0);
    const partial = rule.op === "+" || rule.op === "x" ? arithmetic(rule.op, entered) : null;
    if (positive && partial !== null && partial > rule.target) {
      return said(
        bundle,
        `${cell}: cage ${rule.label} is already at ${partial}, past its ${rule.target}.`,
        `${cell}: kooi ${rule.label} staat al op ${partial}, boven zijn ${rule.target}.`,
      );
    }
  }
  return null;
}
