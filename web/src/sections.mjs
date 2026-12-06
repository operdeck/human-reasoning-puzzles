// Link targets and grouping for the index's family sections, shared by the app and
// the prerendered pages so `#family-bridges` works with and without JavaScript.
//
// The app routes puzzles through the hash, so section anchors carry a prefix no
// puzzle id uses. This file is plain ESM so `scripts/prerender.mjs` can share it.

export const SECTION_PREFIX = "family-";

/**
 * The anchor id of an index section: "Murdoku · Japanese food" becomes
 * "family-murdoku-japanese-food".
 * @param {string} label
 * @returns {string}
 */
export function sectionAnchor(label) {
  const slug = label
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return `${SECTION_PREFIX}${slug}`;
}

/**
 * Group the export's puzzles into the index's family sections, in reading order:
 * one per section label, so a Murdoku series and a Sudoku variant each count as
 * a section of their own.
 *
 * @template {{ section: string }} T
 * @param {readonly T[]} puzzles
 * @returns {{ label: string, anchor: string, entries: T[] }[]}
 */
export function familySections(puzzles) {
  /** @type {Map<string, T[]>} */
  const byLabel = new Map();
  for (const puzzle of puzzles) {
    const list = byLabel.get(puzzle.section) ?? [];
    list.push(puzzle);
    byLabel.set(puzzle.section, list);
  }
  return [...byLabel].map(([label, entries]) => ({ label, anchor: sectionAnchor(label), entries }));
}
