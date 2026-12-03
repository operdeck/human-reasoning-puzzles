"""Independent Slitherlink search: edge domains, clue and point counts, one loop."""

from collections import deque

from ..slitherlink import parse

ON, OFF, BOTH = 1, 2, 3


def solutions(text: str, limit: int = 2) -> list[dict[str, bool]]:
    """Find up to `limit` loops that satisfy every number and every lattice point."""
    if limit <= 0:
        return []
    puzzle = parse(text)
    edges = list(puzzle.edges())
    names = [name for name, _first, _second in edges]
    index = {name: position for position, name in enumerate(names)}
    at_cell = [
        (value, [index[name] for name in puzzle.cell_edges(cell)])
        for cell, value in puzzle.numbered()
    ]
    at_point = [[index[name] for name in puzzle.point_edges(point)] for point in puzzle.points()]
    found: list[dict[str, bool]] = []

    def propagate(domains: list[int]) -> bool:
        changed = True
        while changed:
            changed = False
            for value, cells in at_cell:
                on = sum(domains[i] == ON for i in cells)
                possible = sum(domains[i] & ON != 0 for i in cells)
                if not on <= value <= possible:
                    return False
                for i in cells:
                    if domains[i] == BOTH and (on == value or possible == value):
                        domains[i] = OFF if on == value else ON
                        changed = True
            for cells in at_point:
                on = sum(domains[i] == ON for i in cells)
                undecided = [i for i in cells if domains[i] == BOTH]
                # A point is either off (0) or an end of the line (2), never 1 or more.
                if on > 2 or (on == 1 and not undecided):
                    return False
                if on == 0 and len(undecided) == 1:
                    domains[undecided[0]] = OFF
                    changed = True
                elif on == 2:
                    for i in undecided:
                        domains[i] = OFF
                        changed = True
                elif on == 1 and len(undecided) == 1:
                    domains[undecided[0]] = ON
                    changed = True
        return True

    def one_loop(domains: list[int]) -> bool:
        used = [edges[i] for i, domain in enumerate(domains) if domain == ON]
        if not used:
            return True
        adjacency: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for _name, first, second in used:
            adjacency.setdefault(first, []).append(second)
            adjacency.setdefault(second, []).append(first)
        if any(len(near) != 2 for near in adjacency.values()):
            return False
        seen = {next(iter(adjacency))}
        queue = deque(seen)
        while queue:
            for near in adjacency[queue.popleft()]:
                if near not in seen:
                    seen.add(near)
                    queue.append(near)
        return seen == set(adjacency)

    def search(domains: list[int]) -> None:
        if len(found) >= limit or not propagate(domains):
            return
        choices = [i for i, domain in enumerate(domains) if domain == BOTH]
        if not choices:
            if one_loop(domains):
                found.append({name: domains[i] == ON for i, name in enumerate(names)})
            return
        edge = choices[0]
        for value in (ON, OFF):
            branch = list(domains)
            branch[edge] = value
            search(branch)
            if len(found) >= limit:
                return

    search([BOTH] * len(names))
    return found
