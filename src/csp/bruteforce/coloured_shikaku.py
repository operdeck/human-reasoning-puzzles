"""Search board covers and colours directly, apart from the deduction engine."""

from ..coloured_shikaku import parse, placement
from ..rectangles import Cell, Rect, cell_name, cells_of

type Option = tuple[Rect, str, int, int]


def solutions(text: str, limit: int = 2) -> list[dict[str, str]]:
    puzzle = parse(text)
    board = (1 << (puzzle.rows * puzzle.cols)) - 1

    def mask(cells: set[Cell]) -> int:
        return sum(
            1 << (r * puzzle.cols + c)
            for r, c in cells
            if 0 <= r < puzzle.rows and 0 <= c < puzzle.cols
        )

    options: dict[Cell, list[Option]] = {}
    for cell in puzzle.markers:
        options[cell] = []
        for rect, colour in puzzle.candidates(cell):
            covered = set(cells_of(rect))
            neighbours = {
                (r + dr, c + dc)
                for r, c in covered
                for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0))
            } - covered
            options[cell].append((rect, colour, mask(covered), mask(neighbours)))
    chosen: dict[str, str] = {}
    found: list[dict[str, str]] = []

    def search(remaining: dict[Cell, list[Option]], taken: int) -> None:
        if not remaining:
            if taken == board:
                found.append(chosen.copy())
            return
        possible = taken
        for candidates in remaining.values():
            if not candidates:
                return
            for _, _, covered, _ in candidates:
                possible |= covered
        if possible != board:
            return
        cell = min(remaining, key=lambda cell: len(remaining[cell]))
        letter = puzzle.markers[cell].letter
        for rect, colour, covered, neighbours in remaining[cell]:
            chosen[cell_name(cell)] = placement(rect, colour)
            search(
                {
                    other: [
                        option
                        for option in candidates
                        if not option[2] & covered
                        and not (option[1] == colour and option[2] & neighbours)
                        and (
                            letter is None
                            or puzzle.markers[other].letter != letter
                            or option[1] == colour
                        )
                    ]
                    for other, candidates in remaining.items()
                    if other != cell
                },
                taken | covered,
            )
            del chosen[cell_name(cell)]
            if len(found) >= limit:
                return

    if limit > 0:
        search(options, 0)
    return found
