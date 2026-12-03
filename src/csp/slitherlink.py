"""Slitherlink: one closed loop on the grid lines, counted by the cell numbers.

Each number says how many of its cell's four sides lie on the loop. Every lattice
point either has no line through it or exactly two, and all drawn edges form one
closed loop.

    Family: slitherlink
    Size: 5
    Grid:
    . 3 . . 2
    2 . . 3 .
    ...

The board is the lattice *between* the cells: one Boolean per grid edge, a count
per numbered cell and per lattice point, and one connectivity graph over the
points a line passes through.
"""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from .core import Kind, Model, Step
from .puzzlefile import read_sections

type Point = tuple[int, int]
type Cell = tuple[int, int]

SIZES = range(3, 13)

BOLD = "\033[1m"
NEW = "\033[38;5;21m"
RESET = "\033[0m"

# A point's character by its drawn directions, in the order north, east, south, west.
_POINT_CHARS = {
    "": "·",
    "N": "╵",
    "E": "╶",
    "S": "╷",
    "W": "╴",
    "NE": "└",
    "NS": "│",
    "NW": "┘",
    "ES": "┌",
    "EW": "─",
    "SW": "┐",
    "NES": "├",
    "NEW": "┴",
    "NSW": "┤",
    "ESW": "┬",
    "NESW": "┼",
}


def point_name(point: Point) -> str:
    return f"p{point[0] + 1}c{point[1] + 1}"


def edge_name(horizontal: bool, row: int, col: int) -> str:
    """`h` joins the point right of `(row, col)`; `v` the point below it."""
    return f"{'h' if horizontal else 'v'}{row + 1}c{col + 1}"


@dataclass(frozen=True)
class Puzzle:
    """The clue grid; the loop itself is what the solver has to draw."""

    clues: tuple[tuple[int | None, ...], ...]

    @property
    def size(self) -> int:
        return len(self.clues)

    def clue(self, cell: Cell) -> int | None:
        return self.clues[cell[0]][cell[1]]

    def points(self) -> tuple[Point, ...]:
        return tuple((r, c) for r in range(self.size + 1) for c in range(self.size + 1))

    def cells(self) -> tuple[Cell, ...]:
        return tuple((r, c) for r in range(self.size) for c in range(self.size))

    def edges(self) -> Iterator[tuple[str, Point, Point]]:
        """Every lattice edge once, with its name and its two lattice points."""
        for row in range(self.size + 1):
            for col in range(self.size):
                yield edge_name(True, row, col), (row, col), (row, col + 1)
        for row in range(self.size):
            for col in range(self.size + 1):
                yield edge_name(False, row, col), (row, col), (row + 1, col)

    def cell_edges(self, cell: Cell) -> tuple[str, ...]:
        """Top, bottom, left and right edge of one cell."""
        row, col = cell
        return (
            edge_name(True, row, col),
            edge_name(True, row + 1, col),
            edge_name(False, row, col),
            edge_name(False, row, col + 1),
        )

    def point_edges(self, point: Point) -> tuple[str, ...]:
        """The up to four edges meeting at one lattice point."""
        row, col = point
        names = []
        if row > 0:
            names.append(edge_name(False, row - 1, col))
        if row < self.size:
            names.append(edge_name(False, row, col))
        if col > 0:
            names.append(edge_name(True, row, col - 1))
        if col < self.size:
            names.append(edge_name(True, row, col))
        return tuple(names)

    def numbered(self) -> tuple[tuple[Cell, int], ...]:
        found = []
        for cell in self.cells():
            value = self.clue(cell)
            if value is not None:
                found.append((cell, value))
        return tuple(found)


def cell_name(cell: Cell) -> str:
    return f"r{cell[0] + 1}c{cell[1] + 1}"


def parse(text: str) -> Puzzle:
    """Read a Slitherlink file: a `Size:` and a square `Grid:` of clues and dots."""
    section = read_sections(text)
    for required in ("Family", "Size", "Grid"):
        if required not in section:
            raise ValueError(f"puzzle file is missing a {required}: section")
    if len(section["Family"]) != 1 or section["Family"][0].casefold() != "slitherlink":
        raise ValueError("Family must be 'slitherlink'")
    try:
        n = int(section["Size"][0])
    except (IndexError, ValueError) as exc:
        raise ValueError("Size must be an integer") from exc
    if n not in SIZES:
        raise ValueError(
            f"Slitherlink boards are {SIZES.start}x{SIZES.start} to {SIZES[-1]}x{SIZES[-1]}"
        )
    rows = [line.split() for line in section["Grid"]]
    if len(rows) != n or any(len(row) != n for row in rows):
        raise ValueError(f"Grid is not {n}x{n}")
    clues: list[tuple[int | None, ...]] = []
    for row in rows:
        parsed: list[int | None] = []
        for token in row:
            if token == ".":
                parsed.append(None)
            elif len(token) == 1 and token.isdigit() and int(token) <= 3:
                parsed.append(int(token))
            else:
                raise ValueError(f"bad Slitherlink clue {token!r}, expected '.' or 0..3")
        clues.append(tuple(parsed))
    return Puzzle(tuple(clues))


def compile_puzzle(text: str) -> tuple[Model, Puzzle]:
    """One Boolean per edge, a count per clue and point, and one loop."""
    puzzle = parse(text)
    model = Model()
    for name, _first, _second in puzzle.edges():
        model.constrain(
            f"{name} is on the loop or not",
            Kind.EXACTLY_ONE,
            [model.literal(name, True), model.literal(name, False)],
            defines=name,
            family="each grid edge is on the loop or not",
        )
    for cell, value in puzzle.numbered():
        model.constrain(
            f"{value} sides of {cell_name(cell)} are on the loop",
            Kind.COUNT,
            [model.literal(edge, True) for edge in puzzle.cell_edges(cell)],
            allowed_counts=(value,),
            family="each number counts the loop sides of its cell",
        )
    for point in puzzle.points():
        model.constrain(
            f"{point_name(point)} meets the line zero or two times",
            Kind.COUNT,
            [model.literal(edge, True) for edge in puzzle.point_edges(point)],
            allowed_counts=(0, 2),
            family="every lattice point meets the line zero or two times",
        )
    used: dict[Point, int] = {}
    for point in puzzle.points():
        name = f"{point_name(point)} is on the line"
        present = model.literal(name, True)
        model.constrain(
            f"{name} is true or false",
            Kind.EXACTLY_ONE,
            [present, model.literal(name, False)],
            defines=name,
            hidden=True,
            family="lattice points on the line",
        )
        model.constrain(
            f"{name} matches its edges",
            Kind.COUNT,
            [model.literal(edge, True) for edge in puzzle.point_edges(point)],
            allowed_counts=(1, 2),
            reified_by=present,
            family="lattice points on the line",
        )
        used[point] = present
    model.connect(
        "all edges form one loop",
        {point_name(point): used[point] for point in puzzle.points()},
        [
            (point_name(first), point_name(second), model.literal(edge, True))
            for edge, first, second in puzzle.edges()
        ],
        family="the edges form one closed loop",
    )
    return model, puzzle


def render(puzzle: Puzzle, model: Model, title: str, steps: Sequence[Step] = ()) -> str:
    """The loop drawn with box characters, a dot for a ruled-out edge, `?` unknown."""
    changed = {step.var for step in steps if step.asserted}
    size = 2 * puzzle.size + 1
    grid = [[" " for _ in range(size)] for _ in range(size)]
    hot: set[tuple[int, int]] = set()
    for name, first, second in puzzle.edges():
        row, col = first[0] + second[0], first[1] + second[1]
        chosen = model.chosen(name)
        if chosen is None:
            grid[row][col] = "?"
        else:
            grid[row][col] = ("─" if first[0] == second[0] else "│") if chosen else "·"
        if name in changed:
            hot.add((row, col))
    for point in puzzle.points():
        row, col = point
        incident = {
            "N": edge_name(False, row - 1, col) if row > 0 else None,
            "E": edge_name(True, row, col) if col < puzzle.size else None,
            "S": edge_name(False, row, col) if row < puzzle.size else None,
            "W": edge_name(True, row, col - 1) if col > 0 else None,
        }
        directions, unknown = [], False
        for direction, edge in incident.items():
            if edge is None:
                continue
            chosen = model.chosen(edge)
            if chosen is None:
                unknown = True
            elif chosen:
                directions.append(direction)
        grid[2 * row][2 * col] = (
            "?"
            if unknown
            else _POINT_CHARS["".join(direction for direction in "NESW" if direction in directions)]
        )
        if any(name in changed for name in incident.values() if name is not None):
            hot.add((2 * row, 2 * col))
    for cell, value in puzzle.numbered():
        grid[2 * cell[0] + 1][2 * cell[1] + 1] = str(value)
    out = [f"\n{BOLD}{title}{RESET}"]
    for row, marks in enumerate(grid):
        line = "".join(
            f"{NEW}{mark}{RESET}" if (row, col) in hot else mark for col, mark in enumerate(marks)
        )
        out.append(line)
    return "\n".join(out)
