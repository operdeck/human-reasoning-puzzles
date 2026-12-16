"""Coloured Shikaku: rectangular exact cover with a colour on each placement."""

import re
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass

from .core import Kind, LiteralId, Model, Step
from .mapcolour import COLOURS
from .puzzlefile import read_sections
from .rectangles import (
    BIGGEST,
    Cell,
    Rect,
    cell_name,
    cells_of,
    parse_rect,
    rect_name,
    rects_through,
)

FAMILY = "coloured-shikaku"
MARKER = re.compile(r"(\?|[1-9][0-9]*)(?::([A-Z]))?")


@dataclass(frozen=True)
class Marker:
    area: int | None
    letter: str | None

    def label(self) -> str:
        return (str(self.area) if self.area is not None else "?") + (self.letter or "")


@dataclass(frozen=True)
class Puzzle:
    rows: int
    cols: int
    markers: dict[Cell, Marker]
    givens: dict[Cell, str]

    def candidates(self, cell: Cell) -> Iterator[tuple[Rect, str]]:
        """One marker, the printed area if any, and no conflicting given colour."""
        for rect in rects_through(cell, self.rows, self.cols, self.markers[cell].area):
            covered = cells_of(rect)
            if any(other != cell and other in self.markers for other in covered):
                continue
            colours = {self.givens[other] for other in covered if other in self.givens}
            if len(colours) <= 1:
                for colour in COLOURS:
                    if not colours or colour in colours:
                        yield rect, colour


def parse(text: str) -> Puzzle:
    sections = read_sections(text)
    if [name.casefold() for name in sections.get("Family", [])] != [FAMILY]:
        raise ValueError(f"Family must be '{FAMILY}'")
    grid = [row.split() for row in sections.get("Clues", [])]
    if not 2 <= len(grid) <= BIGGEST or not 2 <= len(grid[0]) <= BIGGEST:
        raise ValueError(f"Clues must have 2 to {BIGGEST} rows and columns")
    rows, cols = len(grid), len(grid[0])
    markers: dict[Cell, Marker] = {}
    cells: dict[str, Cell] = {}
    for r, row in enumerate(grid):
        if len(row) != cols:
            raise ValueError(f"Clues row {r + 1} must have {cols} cells")
        for c, token in enumerate(row):
            at = cell_name((r, c))
            cells[at] = (r, c)
            if token == ".":
                continue
            match = MARKER.fullmatch(token)
            if match is None:
                raise ValueError(
                    f"bad marker {token!r} at {at}: expected an area or '?', optionally ':A'"
                )
            area, letter = match.groups()
            number = None if area == "?" else int(area)
            if number is not None and number > rows * cols:
                raise ValueError(f"marker area at {at} exceeds the board")
            markers[r, c] = Marker(number, letter)
    if not markers:
        raise ValueError("Clues must contain at least one marker")
    givens: dict[Cell, str] = {}
    for line in sections.get("Givens", []):
        words = line.split()
        if len(words) != 2 or words[0] not in cells or words[1] not in COLOURS:
            raise ValueError(f"bad given {line!r}: expected a board cell and {'|'.join(COLOURS)}")
        cell = cells[words[0]]
        if cell in givens:
            raise ValueError(f"colour is given twice at {words[0]}")
        givens[cell] = words[1]
    return Puzzle(rows, cols, markers, givens)


def placement(rect: Rect, colour: str) -> str:
    return f"{rect_name(rect)}/{colour}"


def unpack(value: str) -> tuple[Rect, str]:
    shape, colour = value.split("/")
    return parse_rect(shape), colour


def cell_assignment(solution: Mapping[str, str]) -> dict[str, str]:
    return {
        cell_name(cell): colour
        for value in solution.values()
        for rect, colour in (unpack(value),)
        for cell in cells_of(rect)
    }


def _sides(rect: Rect, rows: int, cols: int) -> Iterator[tuple[Cell, str, int]]:
    top, left, bottom, right = rect
    for r in range(top, bottom + 1):
        if left:
            yield (r, left - 1), "right", 1
        if right + 1 < cols:
            yield (r, right), "right", 0
    for c in range(left, right + 1):
        if top:
            yield (top - 1, c), "down", 1
        if bottom + 1 < rows:
            yield (bottom, c), "down", 0


def compile_puzzle(text: str) -> tuple[Model, Puzzle]:
    """Cover every cell once; opposing faces and repeated letters constrain colours."""
    puzzle = parse(text)
    model = Model()
    cover: dict[Cell, list[LiteralId]] = {
        (r, c): [] for r in range(puzzle.rows) for c in range(puzzle.cols)
    }
    sides: dict[tuple[Cell, str, str], tuple[list[LiteralId], list[LiteralId]]] = defaultdict(
        lambda: ([], [])
    )
    letters: dict[str, list[tuple[str, dict[str, list[LiteralId]]]]] = defaultdict(list)

    for cell, marker in puzzle.markers.items():
        name = cell_name(cell)
        by_colour: dict[str, list[LiteralId]] = {colour: [] for colour in COLOURS}
        for rect, colour in puzzle.candidates(cell):
            lit = model.literal(name, placement(rect, colour))
            by_colour[colour].append(lit)
            for covered in cells_of(rect):
                cover[covered].append(lit)
            for edge, direction, side in _sides(rect, puzzle.rows, puzzle.cols):
                sides[edge, direction, colour][side].append(lit)
        if marker.letter:
            letters[marker.letter].append((name, by_colour))

    for cell, options in cover.items():
        name = cell_name(cell)
        if not options:
            raise ValueError(f"no coloured rectangle can cover {name}")
        model.constrain(
            f"{name} belongs to one rectangle",
            Kind.EXACTLY_ONE,
            options,
            defines=name if cell in puzzle.markers else None,
            family="each cell is in one rectangle",
        )
    # Candidates on the same side of an edge already overlap. Forbidding two
    # of either side additionally rules out two same-colour rectangles meeting there.
    for (edge, direction, colour), (before, after) in sides.items():
        if before and after:
            model.constrain(
                f"rectangles meeting {direction} of {cell_name(edge)} cannot both be {colour}",
                Kind.AT_MOST_ONE,
                before + after,
                family="side-neighbouring rectangles have different colours",
            )
    for letter, occurrences in letters.items():
        first, colours = occurrences[0]
        for other, other_colours in occurrences[1:]:
            for colour in COLOURS:
                different = [
                    lit for c, lits in other_colours.items() if c != colour for lit in lits
                ]
                if colours[colour] and different:
                    model.constrain(
                        f"letter {letter}: if {first} is {colour}, so is {other}",
                        Kind.AT_MOST_ONE,
                        colours[colour] + different,
                        family="matching letters have the same colour",
                    )
    return model, puzzle


def render(puzzle: Puzzle, model: Model, title: str, steps: Sequence[Step] = ()) -> str:
    names = [cell_name(cell) for cell in puzzle.markers]
    values = cell_assignment({name: value for name in names if (value := model.chosen(name))})
    fixed = {cell_name(cell): colour for cell, colour in puzzle.givens.items()}
    changed = {
        cell_name(cell)
        for step in steps
        if step.asserted
        for cell in cells_of(unpack(step.value)[0])
    }
    out = [f"\n{title}"]
    for r in range(puzzle.rows):
        row = []
        for c in range(puzzle.cols):
            cell = (r, c)
            name = cell_name(cell)
            colour = values.get(name) or fixed.get(name, "")
            label = puzzle.markers[cell].label() if cell in puzzle.markers else "."
            shown = f"{label}:{colour[0].upper()}" if colour else label
            row.append(f"{shown:>7}{'*' if name in changed else ' '}")
        out.append("".join(row))
    return "\n".join(out)
