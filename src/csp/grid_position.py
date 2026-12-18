"""Cell and side-midpoint coordinates shared by grid puzzle formats."""

import re

type Cell = tuple[int, int]
type Position = tuple[Cell, ...]


def parse_position(text: str, rows: int, cols: int) -> Position:
    """Read a cell or an unordered edge between two adjacent board cells."""
    parts = text.split("-")
    if len(parts) not in (1, 2):
        raise ValueError(f"invalid position {text!r}")
    cells = []
    for part in parts:
        match = re.fullmatch(r"r([1-9][0-9]*)c([1-9][0-9]*)", part)
        if match is None:
            raise ValueError(f"invalid cell in position {text!r}")
        r, c = (int(value) - 1 for value in match.groups())
        if not (0 <= r < rows and 0 <= c < cols):
            raise ValueError(f"position {text!r} is off the board")
        cells.append((r, c))
    if len(cells) == 2 and cells[1] not in neighbours(cells[0]):
        raise ValueError(f"edge {text!r} needs two side-adjacent cells")
    return tuple(sorted(cells))


def name(position: Position) -> str:
    return "-".join(f"r{r + 1}c{c + 1}" for r, c in position)


def neighbours(cell: Cell) -> tuple[Cell, ...]:
    r, c = cell
    return (r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)
