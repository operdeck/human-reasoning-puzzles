"""Hitori by plain search: shade or open each cell in reading order."""

from collections import deque

from ..hitori import Cell, cell_name, parse


def solutions(text: str, limit: int = 2) -> list[dict[str, bool]]:
    """Find up to `limit` shadings that satisfy the three rules."""
    if limit <= 0:
        return []
    puzzle = parse(text)
    order = puzzle.cells
    shaded: dict[Cell, bool] = {}
    found: list[dict[str, bool]] = []

    def line_ok(cell: Cell) -> bool:
        """At most one unshaded cell per repeated number, in both of its lines."""
        value = puzzle.value(cell)
        row, col = cell
        for cells in (
            [(row, c) for c in range(puzzle.size)],
            [(r, col) for r in range(puzzle.size)],
        ):
            same = [other for other in cells if puzzle.value(other) == value]
            if sum(shaded.get(other) is False for other in same) > 1:
                return False
        return True

    def neighbours_ok(cell: Cell) -> bool:
        """Two shaded cells never share an edge."""
        return not (
            shaded[cell] is True
            and any(shaded.get(near) is True for near in puzzle.neighbours(cell))
        )

    def connectable() -> bool:
        """Every unshaded cell can still reach the others through unshaded or open cells."""
        open_cells = [cell for cell in order if shaded.get(cell) is False]
        if not open_cells:
            return True
        allowed = {cell for cell in order if shaded.get(cell) is not True}
        seen = {open_cells[0]}
        queue = deque([open_cells[0]])
        while queue:
            for near in puzzle.neighbours(queue.popleft()):
                if near in allowed and near not in seen:
                    seen.add(near)
                    queue.append(near)
        return all(cell in seen for cell in open_cells)

    def search(index: int) -> None:
        if index == len(order):
            found.append({cell_name(cell): value for cell, value in shaded.items()})
            return
        cell = order[index]
        for value in (False, True):
            shaded[cell] = value
            if line_ok(cell) and neighbours_ok(cell) and connectable():
                search(index + 1)
            del shaded[cell]
            if len(found) >= limit:
                return

    search(0)
    return found
