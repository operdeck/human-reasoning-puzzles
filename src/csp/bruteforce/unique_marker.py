"""Independent first-uncovered-cell search for Unique Marker covers and colours."""

from collections import defaultdict

from .. import grid_position as grid
from ..grid_position import Cell, Position
from ..mapcolour import COLOURS
from ..unique_marker import INACTIVE, Piece, parse, placement, placements


def solutions(text: str, limit: int = 2) -> list[dict[str, str]]:
    puzzle = parse(text)
    candidates: dict[Cell, list[tuple[Piece, Position]]] = defaultdict(list)
    for piece in placements(puzzle.rows, puzzle.cols):
        marker = puzzle.active_marker(piece)
        if marker is not None:
            for cell in piece:
                candidates[cell].append((piece, marker))
    cells = puzzle.cells
    painted: dict[Cell, str] = {}
    letters: dict[str, str] = {}
    chosen: dict[str, str] = {}
    markers = {grid.name(pos): INACTIVE for pos in puzzle.markers}
    found: list[dict[str, str]] = []

    def search() -> None:
        cell = next((cell for cell in cells if cell not in painted), None)
        if cell is None:
            found.append(markers | chosen)
            return
        for piece, marker in candidates[cell]:
            if not piece.isdisjoint(painted):
                continue
            clue = puzzle.markers[marker]
            name = grid.name(marker)
            is_letter = len(clue) == 1 and clue != "?"
            forced = letters.get(clue) if is_letter else clue if clue in COLOURS else None
            forbidden = {
                painted[n] for square in piece for n in grid.neighbours(square) if n in painted
            }
            for colour in (forced,) if forced else COLOURS:
                if colour in forbidden:
                    continue
                learned = is_letter and clue not in letters
                if learned:
                    letters[clue] = colour
                painted.update(dict.fromkeys(piece, colour))
                chosen[name] = placement(piece, colour)
                search()
                del chosen[name]
                for square in piece:
                    del painted[square]
                if learned:
                    del letters[clue]
                if len(found) >= limit:
                    return

    if limit > 0:
        search()
    return found
