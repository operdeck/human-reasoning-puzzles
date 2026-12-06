import { describe, expect, it } from "vitest";
import { SECTION_PREFIX, familySections, sectionAnchor } from "./sections.mjs";

describe("sectionAnchor", () => {
  it("turns section labels into prefixed, readable link targets", () => {
    expect(sectionAnchor("Bridges")).toBe("family-bridges");
    expect(sectionAnchor("Tents and Trees")).toBe("family-tents-and-trees");
    expect(sectionAnchor("Even/Odd Sudoku")).toBe("family-even-odd-sudoku");
    expect(sectionAnchor("Murdoku · Japanese food")).toBe("family-murdoku-japanese-food");
    expect(sectionAnchor("Café · Été")).toBe("family-cafe-ete");
    expect(sectionAnchor("Bridges").startsWith(SECTION_PREFIX)).toBe(true);
  });
});

describe("familySections", () => {
  const puzzles = [
    { id: "a", section: "Murdoku · Demo" },
    { id: "b", section: "Murdoku · Demo" },
    { id: "c", section: "Bridges" },
    { id: "d", section: "Murdoku · Japan" },
  ];

  it("keeps the export's reading order and makes one section per label", () => {
    expect(
      familySections(puzzles).map(({ label, anchor, entries }) => [label, anchor, entries.length]),
    ).toEqual([
      ["Murdoku · Demo", "family-murdoku-demo", 2],
      ["Bridges", "family-bridges", 1],
      ["Murdoku · Japan", "family-murdoku-japan", 1],
    ]);
  });

  it("keeps each section's puzzles in the order they were given", () => {
    expect(familySections(puzzles)[0].entries.map((puzzle) => puzzle.id)).toEqual(["a", "b"]);
  });
});
