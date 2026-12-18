"""Tile a board with coloured tetrominoes, each containing exactly one active marker."""

import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from itertools import combinations

from . import grid_position as grid
from .core import Kind, LiteralId, Model, Step
from .grid_position import Cell, Position
from .icons import symbol
from .mapcolour import COLOURS
from .puzzlefile import read_sections

FAMILY = "unique-marker"
INACTIVE = "inactive"
type Piece = frozenset[Cell]


def _orientations() -> tuple[Piece, ...]:
    shapes = {frozenset({(0, 0)})}
    for _ in range(3):
        grown = set()
        for shape in shapes:
            for cell in shape:
                for other in grid.neighbours(cell):
                    if other not in shape:
                        added = shape | {other}
                        top = min(r for r, _ in added)
                        left = min(c for _, c in added)
                        grown.add(frozenset((r - top, c - left) for r, c in added))
        shapes = grown
    return tuple(sorted(shapes, key=lambda shape: sorted(shape)))


ORIENTATIONS = _orientations()


@lru_cache(maxsize=32)
def placements(rows: int, cols: int) -> tuple[Piece, ...]:
    return tuple(
        frozenset((r + dr, c + dc) for dr, dc in shape)
        for shape in ORIENTATIONS
        for r in range(rows - max(dr for dr, _ in shape))
        for c in range(cols - max(dc for _, dc in shape))
    )


@dataclass(frozen=True)
class Puzzle:
    rows: int
    cols: int
    markers: dict[Position, str]

    @property
    def cells(self) -> list[Cell]:
        return [(r, c) for r in range(self.rows) for c in range(self.cols)]

    def active_marker(self, piece: Piece) -> Position | None:
        active = [position for position in self.markers if piece.issuperset(position)]
        return active[0] if len(active) == 1 else None


def parse(text: str) -> Puzzle:
    sections = read_sections(text)
    if [value.casefold() for value in sections.get("Family", [])] != [FAMILY]:
        raise ValueError(f"Family must be '{FAMILY}'")
    size = " ".join(sections.get("Size", []))
    match = re.fullmatch(r"([1-9][0-9]*)x([1-9][0-9]*)", size)
    if not match:
        raise ValueError("Size must be ROWSxCOLS")
    rows, cols = map(int, match.groups())
    if not (2 <= rows <= 16 and 2 <= cols <= 16) or rows * cols % 4:
        raise ValueError("Size needs 2 to 16 cells per side and a cell count divisible by 4")
    markers = {}
    for line in sections.get("Markers", []):
        words = line.split()
        if len(words) != 2:
            raise ValueError(f"invalid marker {line!r}: expected a position and a clue")
        position = grid.parse_position(words[0], rows, cols)
        clue = words[1]
        if clue not in (*COLOURS, "?") and not re.fullmatch(r"[A-Z]", clue):
            raise ValueError(f"invalid marker clue {clue!r}: expected a colour, A-Z or ?")
        if position in markers:
            raise ValueError(f"duplicate marker at {grid.name(position)}")
        markers[position] = clue
    return Puzzle(rows, cols, markers)


def placement(piece: Piece, colour: str) -> str:
    return f"{','.join(grid.name((cell,)) for cell in sorted(piece))}/{colour}"


def unpack(value: str) -> tuple[Piece, str]:
    cells, colour = value.split("/")
    return frozenset(grid.parse_position(cell, 16, 16)[0] for cell in cells.split(",")), colour


def cell_assignment(solution: Mapping[str, str]) -> dict[str, str]:
    return {
        grid.name((cell,)): colour
        for value in solution.values()
        if value != INACTIVE
        for piece, colour in (unpack(value),)
        for cell in piece
    }


def compile_puzzle(text: str) -> tuple[Model, Puzzle]:
    puzzle = parse(text)
    model = Model()
    options: dict[Position, dict[str, list[LiteralId]]] = {
        marker: defaultdict(list) for marker in puzzle.markers
    }
    cover: dict[Cell, dict[str, list[LiteralId]]] = {
        cell: defaultdict(list) for cell in puzzle.cells
    }
    holds = {}
    for piece in placements(puzzle.rows, puzzle.cols):
        marker = puzzle.active_marker(piece)
        if marker is None:
            continue
        clue = puzzle.markers[marker]
        for colour in (clue,) if clue in COLOURS else COLOURS:
            lit = model.literal(grid.name(marker), placement(piece, colour))
            holds[lit] = piece
            options[marker][colour].append(lit)
            for cell in piece:
                cover[cell][colour].append(lit)
    for marker, colours in options.items():
        name = grid.name(marker)
        lits = [lit for group in colours.values() for lit in group]
        if len(marker) == 2:
            lits.append(model.literal(name, INACTIVE))
        if not lits:
            raise ValueError(f"no tetromino belongs to cell marker {name}")
        model.constrain(
            f"marker {name} has one placement"
            + (" or lies on a border" if len(marker) == 2 else ""),
            Kind.EXACTLY_ONE,
            lits,
            defines=name,
            family="each tetromino has one active marker",
        )
    for cell, colours in cover.items():
        name = grid.name((cell,))
        if not colours:
            raise ValueError(f"no tetromino covers {name}")
        model.constrain(
            f"{name} belongs to one tetromino",
            Kind.EXACTLY_ONE,
            [lit for group in colours.values() for lit in group],
            family="each cell belongs to one tetromino",
        )
        for other in grid.neighbours(cell):
            if other <= cell or other not in cover:
                continue
            for colour in COLOURS:
                left = [lit for lit in colours.get(colour, ()) if other not in holds[lit]]
                right = [lit for lit in cover[other].get(colour, ()) if cell not in holds[lit]]
                if left and right:
                    model.constrain(
                        f"tetrominoes at {name} and {grid.name((other,))} are not both {colour}",
                        Kind.AT_MOST_ONE,
                        left + right,
                        family="side-neighbouring tetrominoes have different colours",
                    )

    letters: dict[str, list[Position]] = defaultdict(list)
    for marker, clue in puzzle.markers.items():
        if len(clue) == 1 and clue != "?":
            letters[clue].append(marker)
    # An inactive marker cannot act as the representative for the other occurrences.
    for letter, markers in letters.items():
        for first, second in combinations(markers, 2):
            for colour, same in options[first].items():
                different = [
                    lit for c, group in options[second].items() if c != colour for lit in group
                ]
                if different:
                    model.constrain(
                        f"letter {letter}: if {grid.name(first)} is {colour}, "
                        f"then {grid.name(second)} is {colour} or inactive",
                        Kind.AT_MOST_ONE,
                        same + different,
                        family="matching active letters have the same colour",
                    )
    return model, puzzle


def render(puzzle: Puzzle, model: Model, title: str, steps: Sequence[Step] = ()) -> str:
    chosen = {
        name: str(value)
        for marker in puzzle.markers
        if (value := model.chosen(name := grid.name(marker))) is not None
    }
    colours = cell_assignment(chosen)
    changed = cell_assignment({step.var: str(step.value) for step in steps if step.asserted})
    out = [f"\n{title}"]
    for r in range(puzzle.rows):
        row = []
        for c in range(puzzle.cols):
            name = grid.name(((r, c),))
            clue = puzzle.markers.get(((r, c),), ".")
            if clue == "?":
                clue = symbol("dot_black")
            colour = colours.get(name, "")
            label = f"{clue}:{colour[0].upper()}" if colour else clue
            row.append(f"{label:>7}{'*' if name in changed else ' '}")
        out.append("".join(row))
    for pos, clue in puzzle.markers.items():
        if len(pos) == 2:
            name = grid.name(pos)
            value = chosen.get(name)
            state = " (border)" if value == INACTIVE else f" ({unpack(value)[1]})" if value else ""
            out.append(f"  {name}: {symbol('dot_black') if clue == '?' else clue}{state}")
    return "\n".join(out)
