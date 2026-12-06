// Auto-mark and Warnings: feedback that reads the visible rules and the player's
// current entries only. Nothing here looks at the stored solution, the solver or
// any completion search, and nothing here changes a move's legality.

import {
  occupied,
  roomOccupants,
  type Bundle,
  type CellId,
  type State,
} from "./game";

/** A palette item's name as the player reads it, not its internal id. */
export function itemLabel(bundle: Bundle, item: string): string {
  return bundle.palette?.find((entry) => entry.id === item)?.label ?? item;
}

function places(cells: CellId[]): string {
  return cells.join(", ");
}

/**
 * The reasons Warnings states beside the board, in the puzzle's language.
 *
 * Every reason is a direct conflict in what is on the board now: two equal
 * pieces in a group that holds each item once, a bridge that crosses another,
 * an island or a room over its stated total. Nothing is inferred, and nothing
 * is reported about a scope that is merely unfinished.
 */
export function warningReasons(bundle: Bundle, state: State): string[] {
  if (!state.warnings) return [];
  const nl = bundle.language === "nl";
  const reasons: string[] = [];
  const pieces = occupied(bundle, state);
  const everyItem = (bundle.palette ?? []).map((entry) => entry.id);
  for (const group of bundle.peers ?? []) {
    for (const item of group.items ?? everyItem) {
      const holding = group.cells.filter((cell) => pieces[cell] === item);
      if (holding.length < 2) continue;
      const reason = group.description ? ` (${group.description})` : "";
      reasons.push(
        nl
          ? `${itemLabel(bundle, item)} staat ${holding.length} keer in dezelfde groep: ${places(holding)}${reason}.`
          : `${itemLabel(bundle, item)} appears ${holding.length} times in the same group: ${places(holding)}${reason}.`,
      );
    }
  }
  const links = bundle.links;
  if (links) {
    const linked = (id: string) => Number(state.placed[id] ?? 0);
    // Report each crossing pair once, from the pair member that comes first in
    // the bundle's segment order, so the message never depends on which of the
    // two the player placed last.
    const order = new Map(links.segments.map((segment, index) => [segment.id, index]));
    for (const segment of links.segments) {
      if (!linked(segment.id)) continue;
      const crossing = segment.conflicts.find((other) => linked(other) > 0);
      if (crossing && (order.get(segment.id) ?? 0) < (order.get(crossing) ?? 0)) {
        reasons.push(
          nl
            ? `Verbinding ${segment.id} kruist ${crossing}.`
            : `Connection ${segment.id} crosses ${crossing}.`,
        );
      }
    }
    for (const node of links.nodes) {
      if (node.total === undefined) continue;
      const count = links.segments
        .filter((segment) => segment.endpoints.includes(node.id))
        .reduce((sum, segment) => sum + linked(segment.id), 0);
      if (count > node.total) {
        reasons.push(
          nl
            ? `${node.id} heeft ${count} verbindingen, meer dan ${node.total}.`
            : `${node.id} has ${count} connections, more than ${node.total}.`,
        );
      }
    }
  }
  for (const target of bundle.assign?.targets ?? []) {
    const count = roomOccupants(bundle, state, target.id).length;
    if (count < target.capacity) continue;
    reasons.push(
      nl
        ? `${target.label} is vol (${count}/${target.capacity}).`
        : `${target.label} is full (${count}/${target.capacity}).`,
    );
  }
  return reasons;
}
