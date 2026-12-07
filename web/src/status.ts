import { occupied, type Bundle, type CellId, type State } from "./game";

/** A printed clue the exporter lets Auto-mark judge; the meaning is in the data, not here. */
export type StatusRule =
  | {
      kind: "cage";
      cells: CellId[];
      op: "=" | "+" | "x" | "-" | "/";
      target: number;
      distinct?: boolean;
      label: string;
    }
  | { kind: "count"; surface: CellId; cells: CellId[]; item: string; target: number };

export type Status = "met" | "broken";

/** One coloured clue: the cells its outline covers, and why. */
export interface ClueStatus {
  cells: CellId[];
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
  return rule.cells.filter((cell) => pieces[cell] === rule.item).length;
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
  for (const node of bundle.links?.nodes ?? []) {
    if (node.total === undefined) continue;
    const total = nodeTotal(bundle, state, node.id);
    if (total < node.total) continue;
    const met = total === node.total;
    out.push({
      cells: [node.id],
      status: met ? "met" : "broken",
      text: met
        ? said(bundle, `island ${node.id}: target met`, `eiland ${node.id}: doel bereikt`)
        : said(bundle, `island ${node.id}: too many bridges`, `eiland ${node.id}: te veel bruggen`),
    });
  }
  for (const rule of bundle.status ?? []) {
    if (rule.kind === "count") {
      const total = counted(bundle, state, rule);
      if (total < rule.target) continue;
      const met = total === rule.target;
      out.push({
        cells: [rule.surface],
        status: met ? "met" : "broken",
        text: met
          ? said(bundle, `clue ${rule.surface}: target met`, `aanwijzing ${rule.surface}: doel bereikt`)
          : said(bundle, `clue ${rule.surface}: too many`, `aanwijzing ${rule.surface}: te veel`),
      });
      continue;
    }
    const values = digits(bundle, state, rule.cells);
    if (values.some((value) => value === null)) continue;
    const met = cageHolds(rule, values as number[]);
    out.push({
      cells: rule.cells,
      status: met ? "met" : "broken",
      text: met
        ? said(bundle, `cage ${rule.label}: total matches`, `kooi ${rule.label}: klopt`)
        : said(bundle, `cage ${rule.label}: total does not match`, `kooi ${rule.label}: klopt niet`),
    });
  }
  return out;
}

/**
 * A warning about a printed clue the entry at `cell` just broke, using entered values only:
 * a count above its number, a partial sum or product already past its target, a repeat in a
 * no-repeat cage, or a full cage that does not make its target.
 */
export function clueConflict(bundle: Bundle, state: State, cell: CellId): string | null {
  if (!state.warnings) return null;
  for (const rule of bundle.status ?? []) {
    if (!rule.cells.includes(cell)) continue;
    if (rule.kind === "count") {
      if (counted(bundle, state, rule) > rule.target) {
        return said(
          bundle,
          `Clue ${rule.surface} allows only ${rule.target}.`,
          `Aanwijzing ${rule.surface} staat er maar ${rule.target} toe.`,
        );
      }
      continue;
    }
    const values = digits(bundle, state, rule.cells);
    const entered = values.filter((value): value is number => value !== null);
    if (rule.distinct && new Set(entered).size !== entered.length) {
      return said(bundle, `Cage ${rule.label} repeats a digit.`, `Kooi ${rule.label} herhaalt een cijfer.`);
    }
    if (entered.length === values.length) {
      if (!cageHolds(rule, entered)) {
        return said(
          bundle,
          `Cage ${rule.label}: these digits do not make ${rule.target}.`,
          `Kooi ${rule.label}: deze cijfers maken geen ${rule.target}.`,
        );
      }
      continue;
    }
    const positive = entered.every((value) => value > 0);
    const partial = rule.op === "+" || rule.op === "x" ? arithmetic(rule.op, entered) : null;
    if (positive && partial !== null && partial > rule.target) {
      return said(
        bundle,
        `Cage ${rule.label}: the digits entered already pass ${rule.target}.`,
        `Kooi ${rule.label}: de ingevulde cijfers komen al boven ${rule.target}.`,
      );
    }
  }
  return null;
}
