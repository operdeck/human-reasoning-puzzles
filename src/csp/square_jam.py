"""Square Jam: cover the grid with coloured squares, no four of which share a corner.

    Family: square-jam
    Grid:
    . . . A
    . . . .
    B . . .
    . . . A
    Givens:
    r3c3 yellow

Every cell is the top-left corner of at most one square, so each cell is a
variable whose values are `none` or a coloured square starting there. Every cell
is covered exactly once. Squares that share a side differ in colour; a given
colours the square over its cell, and cells with the same letter share a colour.
At an inner grid point, four distinct squares meet exactly when no square holds
two of the four cells around it, so at least one such square must be chosen.
"""

import re
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass

from .coloured_shikaku import placement, unpack
from .core import Kind, LiteralId, Model, Step
from .mapcolour import COLOURS
from .puzzlefile import read_sections
from .rectangles import BIGGEST, Cell, Rect, cell_name, cells_of

FAMILY = "square-jam"
NONE = "none"
LETTER = re.compile(r"[A-Z]")


@dataclass(frozen=True)
class Puzzle:
    rows: int
    cols: int
    letters: dict[Cell, str]
    givens: dict[Cell, str]

    @property
    def cells(self) -> list[Cell]:
        return [(r, c) for r in range(self.rows) for c in range(self.cols)]

    def squares(self, cell: Cell) -> Iterator[tuple[Rect, str]]:
        """Every coloured square with its top-left corner on `cell` that fits its givens."""
        top, left = cell
        for size in range(1, min(self.rows - top, self.cols - left) + 1):
            rect = (top, left, top + size - 1, left + size - 1)
            colours = {self.givens[at] for at in cells_of(rect) if at in self.givens}
            if len(colours) > 1:
                break  # a bigger square still holds both givens
            for colour in COLOURS:
                if not colours or colour in colours:
                    yield rect, colour


def corners(rows: int, cols: int) -> Iterator[tuple[Cell, Cell, Cell, Cell]]:
    """The four cells round every inner grid point, top-left first."""
    for r in range(rows - 1):
        for c in range(cols - 1):
            yield (r, c), (r, c + 1), (r + 1, c), (r + 1, c + 1)


def parse(text: str) -> Puzzle:
    sections = read_sections(text)
    if [name.casefold() for name in sections.get("Family", [])] != [FAMILY]:
        raise ValueError(f"Family must be '{FAMILY}'")
    grid = [row.split() for row in sections.get("Grid", [])]
    if not 2 <= len(grid) <= BIGGEST or not 2 <= len(grid[0]) <= BIGGEST:
        raise ValueError(f"Grid must have 2 to {BIGGEST} rows and columns")
    rows, cols = len(grid), len(grid[0])
    letters: dict[Cell, str] = {}
    cells: dict[str, Cell] = {}
    for r, row in enumerate(grid):
        if len(row) != cols:
            raise ValueError(f"Grid row {r + 1} must have {cols} cells")
        for c, token in enumerate(row):
            cells[cell_name((r, c))] = (r, c)
            if token == ".":
                continue
            if not LETTER.fullmatch(token):
                raise ValueError(f"bad cell {token!r} at {cell_name((r, c))}: expected '.' or A-Z")
            letters[r, c] = token
    givens: dict[Cell, str] = {}
    for line in sections.get("Givens", []):
        words = line.split()
        if len(words) != 2 or words[0] not in cells or words[1] not in COLOURS:
            raise ValueError(f"bad given {line!r}: expected a board cell and {'|'.join(COLOURS)}")
        cell = cells[words[0]]
        if cell in givens:
            raise ValueError(f"colour is given twice at {words[0]}")
        givens[cell] = words[1]
    return Puzzle(rows, cols, letters, givens)


def cell_assignment(solution: Mapping[str, str]) -> dict[str, str]:
    """The colour of every cell covered by a chosen square."""
    return {
        cell_name(cell): colour
        for value in solution.values()
        if value != NONE
        for rect, colour in (unpack(value),)
        for cell in cells_of(rect)
    }


def compile_puzzle(text: str) -> tuple[Model, Puzzle]:
    """One variable per cell: `none` or the coloured square whose top-left corner it is."""
    puzzle = parse(text)
    model = Model()
    cover: dict[Cell, list[LiteralId]] = {cell: [] for cell in puzzle.cells}
    holds: dict[LiteralId, set[Cell]] = {}
    colour_of: dict[LiteralId, str] = {}
    for cell in puzzle.cells:
        name = cell_name(cell)
        options = [model.literal(name, NONE)]
        for rect, colour in puzzle.squares(cell):
            lit = model.literal(name, placement(rect, colour))
            options.append(lit)
            holds[lit] = set(cells_of(rect))
            colour_of[lit] = colour
            for covered in holds[lit]:
                cover[covered].append(lit)
        model.constrain(
            f"{name} starts one square or none",
            Kind.EXACTLY_ONE,
            options,
            defines=name,
            family="each cell starts at most one square",
        )
    for cell, options in cover.items():
        if not options:
            raise ValueError(f"no coloured square can cover {cell_name(cell)}")
        model.constrain(
            f"{cell_name(cell)} is covered by one square",
            Kind.EXACTLY_ONE,
            options,
            family="each cell is in one square",
        )
    for block in corners(puzzle.rows, puzzle.cols):
        around = set(block)
        joining = [lit for lit, cells in holds.items() if len(cells & around) >= 2]
        if not joining:
            raise ValueError(
                f"four squares must meet at the corner of {cell_name(block[0])} "
                f"and {cell_name(block[3])}"
            )
        model.constrain(
            f"no four squares meet at the corner of {cell_name(block[0])} "
            f"and {cell_name(block[3])}",
            Kind.COUNT,
            joining,
            allowed_counts=range(1, len(joining) + 1),
            family="no four squares share a corner",
        )
    for r, c in puzzle.cells:
        for other in ((r, c + 1), (r + 1, c)):
            if other not in cover:
                continue
            by_colour: dict[str, list[LiteralId]] = defaultdict(list)
            for lit in cover[r, c]:
                if other not in holds[lit]:
                    by_colour[colour_of[lit]].append(lit)
            for lit in cover[other]:
                if (r, c) not in holds[lit]:
                    by_colour[colour_of[lit]].append(lit)
            for colour, lits in by_colour.items():
                model.constrain(
                    f"the squares of {cell_name((r, c))} and {cell_name(other)} "
                    f"are not both {colour}",
                    Kind.AT_MOST_ONE,
                    lits,
                    family="side-neighbouring squares have different colours",
                )
    by_letter: dict[str, list[Cell]] = defaultdict(list)
    for cell, letter in puzzle.letters.items():
        by_letter[letter].append(cell)
    for letter, members in by_letter.items():
        first = members[0]
        for other in members[1:]:
            for colour in COLOURS:
                same = [lit for lit in cover[first] if colour_of[lit] == colour]
                different = [lit for lit in cover[other] if colour_of[lit] != colour]
                if same and different:
                    model.constrain(
                        f"letter {letter}: if {cell_name(first)} is {colour}, "
                        f"so is {cell_name(other)}",
                        Kind.AT_MOST_ONE,
                        same + different,
                        family="matching letters have the same colour",
                    )
    return model, puzzle


def render(puzzle: Puzzle, model: Model, title: str, steps: Sequence[Step] = ()) -> str:
    """Each cell's letter (or `.`) with the initial of its known colour."""
    chosen = {
        name: value
        for cell in puzzle.cells
        if (value := model.chosen(name := cell_name(cell))) is not None
    }
    colours = cell_assignment(chosen)
    fixed = {cell_name(cell): colour for cell, colour in puzzle.givens.items()}
    changed = {
        cell_name(cell)
        for step in steps
        if step.asserted and step.value != NONE
        for cell in cells_of(unpack(str(step.value))[0])
    }
    out = [f"\n{title}"]
    for r in range(puzzle.rows):
        row = []
        for c in range(puzzle.cols):
            name = cell_name((r, c))
            colour = colours.get(name) or fixed.get(name, "")
            label = puzzle.letters.get((r, c), ".")
            shown = f"{label}:{colour[0].upper()}" if colour else label
            row.append(f"{shown:>5}{'*' if name in changed else ' '}")
        out.append("".join(row))
    return "\n".join(out)
