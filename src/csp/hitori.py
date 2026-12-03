"""Hitori: shade cells so no row or column repeats an unshaded number.

Every cell starts with a number. Shade some cells so that

* no row or column shows the same number twice among its unshaded cells,
* two shaded cells never share an edge, and
* the unshaded cells stay one orthogonally connected region.

    Family: hitori
    Size: 5
    Grid:
    1 2 3 4 5
    5 4 3 2 1
    ...

A repeated number in a line leaves only one of its cells unshaded, which is a
count; neighbouring cells may not both be shaded, which is "at most one"; and
the unshaded region is the graph constraint Bridges already uses.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from .core import Kind, Model, Step
from .puzzlefile import read_sections

type Cell = tuple[int, int]

SIZES = range(4, 13)

BOLD = "\033[1m"
NEW = "\033[38;5;21m"
RESET = "\033[0m"

SHADED = "■"
OPEN = "·"
UNKNOWN = "?"


def cell_name(cell: Cell) -> str:
    return f"r{cell[0] + 1}c{cell[1] + 1}"


@dataclass(frozen=True)
class Puzzle:
    """The number grid; the shading is what the solver has to find."""

    numbers: tuple[tuple[int, ...], ...]

    @property
    def size(self) -> int:
        return len(self.numbers)

    @property
    def cells(self) -> tuple[Cell, ...]:
        return tuple((r, c) for r in range(self.size) for c in range(self.size))

    def value(self, cell: Cell) -> int:
        return self.numbers[cell[0]][cell[1]]

    def neighbours(self, cell: Cell) -> tuple[Cell, ...]:
        """The up to four orthogonally adjacent cells."""
        row, col = cell
        return tuple(
            (row + dr, col + dc)
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
            if 0 <= row + dr < self.size and 0 <= col + dc < self.size
        )

    def adjacent_pairs(self) -> tuple[tuple[Cell, Cell], ...]:
        """Every pair of cells that share an edge, each pair once."""
        return tuple(
            (cell, near) for cell in self.cells for near in self.neighbours(cell) if cell < near
        )

    def lines(self) -> Iterator[tuple[str, tuple[Cell, ...]]]:
        """Each row and column with the words a clue uses for it."""
        for r in range(self.size):
            yield f"row {r + 1}", tuple((r, c) for c in range(self.size))
        for c in range(self.size):
            yield f"column {c + 1}", tuple((r, c) for r in range(self.size))

    def repeats(self) -> Iterator[tuple[str, int, tuple[Cell, ...]]]:
        """A number that occurs more than once in a line, with the cells it fills."""
        for where, line in self.lines():
            values = sorted({self.value(cell) for cell in line})
            for value in values:
                cells = tuple(cell for cell in line if self.value(cell) == value)
                if len(cells) > 1:
                    yield where, value, cells


def parse(text: str) -> Puzzle:
    """Read a Hitori file: a `Size:` and a square `Grid:` of numbers."""
    section = read_sections(text)
    for required in ("Family", "Size", "Grid"):
        if required not in section:
            raise ValueError(f"puzzle file is missing a {required}: section")
    if len(section["Family"]) != 1 or section["Family"][0].casefold() != "hitori":
        raise ValueError("Family must be 'hitori'")
    try:
        n = int(section["Size"][0])
    except (IndexError, ValueError) as exc:
        raise ValueError("Size must be an integer") from exc
    if n not in SIZES:
        raise ValueError(
            f"Hitori boards are {SIZES.start}x{SIZES.start} to {SIZES[-1]}x{SIZES[-1]}"
        )
    rows = [line.split() for line in section["Grid"]]
    if len(rows) != n or any(len(row) != n for row in rows):
        raise ValueError(f"Grid is not {n}x{n}")
    numbers: list[tuple[int, ...]] = []
    for row in rows:
        parsed: list[int] = []
        for token in row:
            if not token.isdigit() or not 1 <= int(token) <= 99:
                raise ValueError(f"bad Hitori number {token!r}, expected a number from 1 to 99")
            parsed.append(int(token))
        numbers.append(tuple(parsed))
    return Puzzle(tuple(numbers))


def compile_puzzle(text: str) -> tuple[Model, Puzzle]:
    """One Boolean per cell (True is shaded), the three rules, and connectivity."""
    puzzle = parse(text)
    model = Model()
    for cell in puzzle.cells:
        name = cell_name(cell)
        model.constrain(
            f"{name} is shaded or unshaded",
            Kind.EXACTLY_ONE,
            [model.literal(name, True), model.literal(name, False)],
            defines=name,
            family="each cell is shaded or unshaded",
        )
    for where, value, cells in puzzle.repeats():
        model.constrain(
            f"at most one {value} in {where}",
            Kind.COUNT,
            [model.literal(cell_name(cell), True) for cell in cells],
            allowed_counts=range(len(cells) - 1, len(cells) + 1),
            family="no number repeats in an unshaded line",
        )
    for first, second in puzzle.adjacent_pairs():
        model.constrain(
            f"{cell_name(first)} and {cell_name(second)} are never both shaded",
            Kind.AT_MOST_ONE,
            [model.literal(cell_name(first), True), model.literal(cell_name(second), True)],
            family="shaded cells never touch",
        )
    model.connect(
        "the unshaded cells are connected",
        {cell_name(cell): model.literal(cell_name(cell), False) for cell in puzzle.cells},
        [(cell_name(first), cell_name(second), None) for first, second in puzzle.adjacent_pairs()],
        family="the unshaded cells are connected",
    )
    return model, puzzle


def render(puzzle: Puzzle, model: Model, title: str, steps: Sequence[Step] = ()) -> str:
    """The numbers, with a filled square for shaded, a dot for open and `?` unknown."""
    changed = {step.var for step in steps if step.asserted}
    out = [f"\n{BOLD}{title}{RESET}"]
    for r in range(puzzle.size):
        marks = []
        for c in range(puzzle.size):
            name = cell_name((r, c))
            chosen = model.chosen(name)
            mark = SHADED if chosen is True else OPEN if chosen is False else UNKNOWN
            marks.append(f"{NEW if name in changed else ''}{puzzle.numbers[r][c]}{mark}{RESET}")
        out.append(" ".join(marks))
    return "\n".join(out)
