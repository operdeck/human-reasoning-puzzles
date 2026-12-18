"""Build original puzzles from scratch: a new random solution, then givens removed
while the answer stays unique.

`puzzle_lab.generate` re-masks a seed file, so its candidates share the seed's
solution and layout. Use these builders when an example needs its own board.
"""

import itertools
import math
import random
import re
import string
import zlib
from collections import Counter
from collections.abc import Callable, Iterable
from functools import partial

from csp import (
    battleships,
    bridges,
    bruteforce,
    coloured_shikaku,
    dominosa,
    grid_position,
    hidato,
    hitori,
    kakuro,
    magnets,
    mapcolour,
    mosaic,
    pattern,
    rectangles,
    rooms,
    slitherlink,
    square_jam,
    thermometers,
    towers,
    undead,
    unique_marker,
)
from csp.puzzlefile import detect

type Cell = tuple[int, int]
type Rect = tuple[int, int, int, int]
type Pair = tuple[Cell, Cell]

FAMILIES = (
    "binairo",
    "tango",
    "queens",
    "suguru",
    "minesweeper",
    "akari",
    "sudoku",
    "killer",
    "arrow",
    "evenodd",
    "sandwich",
    "skyscrapersudoku",
    "futoshiki",
    "calcudoku",
    "starbattle",
    "tents",
    "battleships",
    "towers",
    "mosaic",
    "dominosa",
    "rectangles",
    "coloured-shikaku",
    "square-jam",
    "unique-marker",
    "magnets",
    "undead",
    "pattern",
    "map",
    "thermometers",
    "hidato",
    "numbrix",
    "kakuro",
    "kakurasu",
    "rooms",
    "bridges",
    "hitori",
    "slitherlink",
)
SUDOKU_BOXES = {4: (2, 2), 6: (2, 3), 9: (3, 3)}
REGION_NAMES = [
    "amber",
    "blue",
    "coral",
    "green",
    "violet",
    "silver",
    "gold",
    "teal",
    "rose",
    "olive",
    "navy",
    "peach",
    "lime",
    "plum",
    "sand",
    "sky",
    "mint",
    "rust",
    "grey",
    "clay",
    "cream",
    "jade",
    "ruby",
    "lilac",
    "ochre",
    "pine",
]
STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def is_unique(text: str) -> bool:
    return len(bruteforce.solutions(text, detect(text), limit=2)) == 1


def thin[T](
    items: Iterable[T],
    build: Callable[[set[T]], str],
    rng: random.Random,
    keep_at_least: int = 0,
) -> set[T]:
    """Drop items in random order while the puzzle built from the rest stays unique."""
    kept = set(items)
    order = sorted(kept, key=repr)
    rng.shuffle(order)
    for item in order:
        if len(kept) <= keep_at_least:
            break
        if is_unique(build(kept - {item})):
            kept.discard(item)
    return kept


def _name(cell: Cell) -> str:
    return f"r{cell[0] + 1}c{cell[1] + 1}"


def _cells(size: int) -> list[Cell]:
    return [(row, col) for row in range(size) for col in range(size)]


def binairo_solution(size: int, rng: random.Random) -> list[tuple[int, ...]]:
    """A random valid Binairo grid: balanced, no three in a line, all lines distinct."""
    half = size // 2
    rows = [
        bits
        for bits in itertools.product((0, 1), repeat=size)
        if sum(bits) == half and all(len(set(bits[i : i + 3])) > 1 for i in range(size - 2))
    ]
    grid: list[tuple[int, ...]] = []

    def columns_fit() -> bool:
        for col in range(size):
            line = [row[col] for row in grid]
            if max(line.count(0), line.count(1)) > half:
                return False
            if any(len(set(line[i : i + 3])) == 1 for i in range(len(line) - 2)):
                return False
        return True

    def extend() -> bool:
        if len(grid) == size:
            return len({tuple(row[c] for row in grid) for c in range(size)}) == size
        options = rows[:]
        rng.shuffle(options)
        for row in options:
            if row in grid:
                continue
            grid.append(row)
            if columns_fit() and extend():
                return True
            grid.pop()
        return False

    if not extend():
        raise ValueError(f"no Binairo grid of size {size}")
    return grid


def _binairo_text(
    family: str,
    grid: list[tuple[int, ...]],
    givens: set[Cell],
    signs: Iterable[Pair] = (),
    comment: str = "",
) -> str:
    size = len(grid)
    lines = [f"# {comment}"] if comment else []
    lines += [f"Family: {family}", f"Size: {size}", "Givens:"]
    lines += [
        " ".join(str(grid[r][c]) if (r, c) in givens else "." for c in range(size))
        for r in range(size)
    ]
    signs = sorted(signs)
    equal = [(a, b) for a, b in signs if grid[a[0]][a[1]] == grid[b[0]][b[1]]]
    different = [pair for pair in signs if pair not in equal]
    for title, pairs in (("Equal", equal), ("Different", different)):
        if pairs:
            lines.append(f"{title}:")
            lines += [f"{_name(a)} {_name(b)}" for a, b in pairs]
    return "\n".join(lines) + "\n"


def fresh_binairo(
    size: int,
    rng: random.Random,
    open_share: float,
    family: str = "binairo",
    sign_share: float = 0.25,
    comment: str = "",
) -> str:
    """A new Binairo (or Tango, with signs) with about `open_share` of the cells empty."""
    grid = binairo_solution(size, rng)
    signs: list[Pair] = []
    if family == "tango":
        pairs = [((r, c), (r, c + 1)) for r in range(size) for c in range(size - 1)]
        pairs += [((r, c), (r + 1, c)) for r in range(size - 1) for c in range(size)]
        signs = [pair for pair in pairs if rng.random() < sign_share]
    keep = size * size - round(open_share * size * size)
    givens = set(_cells(size))
    order = sorted(givens)
    rng.shuffle(order)
    for cell in order:
        if len(givens) <= keep:
            break
        if is_unique(_binairo_text(family, grid, givens - {cell}, signs)):
            givens.discard(cell)
    if signs:
        kept = thin(
            signs,
            lambda chosen: _binairo_text(family, grid, givens, chosen),
            rng,
            keep_at_least=max(size, len(signs) // 2),
        )
        signs = [pair for pair in signs if pair in kept]
    return _binairo_text(family, grid, givens, signs, comment)


def _kakurasu_text(grid: list[list[int]], givens: set[Cell], comment: str) -> str:
    size = len(grid)
    row_sums = [sum((col + 1) * grid[row][col] for col in range(size)) for row in range(size)]
    column_sums = [sum((row + 1) * grid[row][col] for row in range(size)) for col in range(size)]
    lines = _header(
        comment,
        "Family: kakurasu",
        f"Size: {size}",
        "RowSums:",
        " ".join(map(str, row_sums)),
        "ColumnSums:",
        " ".join(map(str, column_sums)),
    )
    if givens:
        lines.append("Givens:")
        lines.extend(
            " ".join(str(grid[row][col]) if (row, col) in givens else "." for col in range(size))
            for row in range(size)
        )
    return "\n".join(lines) + "\n"


def fresh_kakurasu(
    size: int, rng: random.Random, attempts: int = 100, comment: str = ""
) -> str | None:
    """A new Kakurasu board with weighted line clues and a unique filling."""
    if size < 2:
        raise ValueError("fresh Kakurasu boards need to be at least 2x2")
    for _ in range(attempts):
        grid = [[rng.randrange(2) for _ in range(size)] for _ in range(size)]
        if any(not any(row) or all(row) for row in grid):
            continue
        if any(
            not any(grid[row][col] for row in range(size))
            or all(grid[row][col] for row in range(size))
            for col in range(size)
        ):
            continue
        cells = set(_cells(size))
        build = partial(_kakurasu_text, grid, comment=comment)
        givens = thin(cells, build, rng)
        if size * size - len(givens) < (size * size + 3) // 4:
            continue
        return build(givens)
    return None


def _region_text(
    family: str, size: int, owner: dict[Cell, int], extra: list[str], comment: str
) -> str:
    count = max(owner.values()) + 1
    if count > len(REGION_NAMES):
        raise ValueError(f"{count} regions is more than the {len(REGION_NAMES)} names")
    ids = [f"{chr(97 + i % 26)}{i // 26 or ''}" for i in range(count)]
    lines = [f"# {comment}"] if comment else []
    lines += [f"Family: {family}", f"Size: {size}", "Regions:"]
    lines += [f"{ids[i]}: {REGION_NAMES[i]}" for i in range(count)]
    lines.append("Grid:")
    lines += [" ".join(ids[owner[(r, c)]] for c in range(size)) for r in range(size)]
    return "\n".join(lines + extra) + "\n"


def _carve(size: int, rng: random.Random, largest: int = 5) -> dict[Cell, int]:
    """Cut the board into connected regions of 3..`largest` cells, merging leftovers."""
    owner: dict[Cell, int] = {}
    count = 0
    for start in _cells(size):
        if start in owner:
            continue
        target = rng.randint(3, largest)
        region = [start]
        owner[start] = count
        while len(region) < target:
            options = [
                (r + dr, c + dc)
                for r, c in region
                for dr, dc in STEPS
                if 0 <= r + dr < size and 0 <= c + dc < size and (r + dr, c + dc) not in owner
            ]
            if not options:
                break
            cell = rng.choice(options)
            owner[cell] = count
            region.append(cell)
        count += 1
    merged = True
    while merged:
        merged = False
        sizes = {i: list(owner.values()).count(i) for i in set(owner.values())}
        for small, cells_in in sizes.items():
            if cells_in >= 3:
                continue
            members = [cell for cell, i in owner.items() if i == small]
            near = {
                owner[(r + dr, c + dc)]
                for r, c in members
                for dr, dc in STEPS
                if owner.get((r + dr, c + dc), small) != small
            }
            near = {i for i in near if sizes[i] + cells_in <= largest + 1}
            if near:
                target = rng.choice(sorted(near))
                for cell in members:
                    owner[cell] = target
                merged = True
                break
    renumber = {old: new for new, old in enumerate(sorted(set(owner.values())))}
    return {cell: renumber[i] for cell, i in owner.items()}


def fresh_suguru(
    size: int, rng: random.Random, attempts: int = 60, comment: str = ""
) -> str | None:
    """A new Suguru: carved regions, a solver-found filling, then minimal givens."""
    for _ in range(attempts):
        owner = _carve(size, rng)
        blank = _region_text("suguru", size, owner, [], comment)
        found = bruteforce.solutions(blank, "suguru", limit=1)
        if not found:
            continue
        values = {
            (int(m.group(1)) - 1, int(m.group(2)) - 1): value
            for key, value in found[0].items()
            if (m := re.fullmatch(r"r(\d+)c(\d+)", key))
        }

        def build(
            givens: set[Cell], owner: dict[Cell, int] = owner, values: dict[Cell, object] = values
        ) -> str:
            rows = [
                " ".join(str(values[(r, c)]) if (r, c) in givens else "." for c in range(size))
                for r in range(size)
            ]
            return _region_text("suguru", size, owner, ["Givens:", *rows], comment)

        return build(thin(set(owner), build, rng))
    return None


def fresh_minesweeper(
    size: int, rng: random.Random, unknown_share: float = 0.5, comment: str = ""
) -> str:
    """Build a Minesweeper board from a new mine layout and hidden safe cells."""
    if size < 4:
        raise ValueError("fresh Minesweeper boards need to be at least 4x4")
    cells = _cells(size)
    mine_count = max(3, round(size * size * 0.14))
    unknown_count = max(mine_count + 1, round(size * size * unknown_share))
    unknown_count = min(size * size - 1, unknown_count)
    mines = set(rng.sample(cells, mine_count))
    safe_cells = [cell for cell in cells if cell not in mines]
    hidden = mines | set(rng.sample(safe_cells, unknown_count - mine_count))
    lines = [f"# {comment}"] if comment else []
    lines += ["Family: minesweeper", f"Size: {size}", "Clues:"]
    for row in range(size):
        clues = []
        for col in range(size):
            cell = (row, col)
            if cell in hidden:
                clues.append(".")
                continue
            count = sum(
                (near_row, near_col) in mines
                for near_row in range(max(0, row - 1), min(size, row + 2))
                for near_col in range(max(0, col - 1), min(size, col + 2))
                if (near_row, near_col) != cell
            )
            clues.append(str(count))
        lines.append(" ".join(clues))
    lines += ["TotalMines:", str(mine_count)]
    return "\n".join(lines) + "\n"


def fresh_akari(size: int, rng: random.Random, tier: str, comment: str = "") -> str | None:
    """Build an Akari board with a new wall layout and clues derived from its solution."""
    if size < 4:
        raise ValueError("fresh Akari boards need to be at least 4x4")
    wall_share = 0.32 if size <= 6 else 0.25
    clue_share = {"easy": 0.9, "medium": 0.75, "hard": 0.75}[tier]
    for _ in range(10):
        board = [
            ["W" if rng.random() < wall_share else "." for _ in range(size)] for _ in range(size)
        ]
        if not any(cell == "W" for row in board for cell in row):
            continue
        blank = f"Family: akari\nSize: {size}\nGrid:\n" + "\n".join(" ".join(row) for row in board)
        solutions = bruteforce.solutions(blank, "akari", limit=1)
        if not solutions:
            continue
        bulbs = {
            (row, col)
            for row in range(size)
            for col in range(size)
            if solutions[0].get(f"r{row + 1}c{col + 1}", False)
        }
        numbered = 0
        for row in range(size):
            for col in range(size):
                if board[row][col] != "W":
                    continue
                count = sum(
                    (near_row, near_col) in bulbs
                    for near_row, near_col in (
                        (row - 1, col),
                        (row + 1, col),
                        (row, col - 1),
                        (row, col + 1),
                    )
                    if 0 <= near_row < size and 0 <= near_col < size
                )
                if rng.random() < clue_share:
                    board[row][col] = str(count)
                    numbered += 1
        if numbered == 0:
            return None
        lines = [f"# {comment}"] if comment else []
        lines += ["Family: akari", f"Size: {size}", "Grid:"]
        lines += [" ".join(row) for row in board]
        return "\n".join(lines) + "\n"
    return None


def latin_square(
    size: int, rng: random.Random, box: tuple[int, int] | None = None
) -> list[list[int]]:
    """A random grid with 1..size once per row and column (and per box, for Sudoku)."""
    grid = [[0] * size for _ in range(size)]

    def allowed(r: int, c: int, value: int) -> bool:
        if value in grid[r] or any(grid[i][c] == value for i in range(r)):
            return False
        if box:
            top, left = r - r % box[0], c - c % box[1]
            block = (
                grid[i][j] for i in range(top, top + box[0]) for j in range(left, left + box[1])
            )
            return value not in block
        return True

    def fill(index: int) -> bool:
        if index == size * size:
            return True
        r, c = divmod(index, size)
        values = list(range(1, size + 1))
        rng.shuffle(values)
        for value in values:
            if allowed(r, c, value):
                grid[r][c] = value
                if fill(index + 1):
                    return True
        grid[r][c] = 0
        return False

    fill(0)
    return grid


def _keep(size: int, open_share: float) -> int:
    return size * size - round(open_share * size * size)


def _given_rows(grid: list[list[int]], givens: set[Cell]) -> list[str]:
    size = len(grid)
    return [
        " ".join(str(grid[r][c]) if (r, c) in givens else "." for c in range(size))
        for r in range(size)
    ]


def _header(comment: str, *lines: str) -> list[str]:
    return ([f"# {comment}"] if comment else []) + list(lines)


def fresh_sudoku(size: int, rng: random.Random, open_share: float, comment: str = "") -> str:
    """A new Sudoku (4x4, 6x6 or 9x9) with about `open_share` of the cells empty."""
    if size not in SUDOKU_BOXES:
        raise ValueError(f"fresh Sudoku boards are {', '.join(map(str, SUDOKU_BOXES))} wide")
    grid = latin_square(size, rng, SUDOKU_BOXES[size])

    def build(givens: set[Cell]) -> str:
        return "\n".join(_header(comment, "Givens:", *_given_rows(grid, givens))) + "\n"

    return build(thin(_cells(size), build, rng, keep_at_least=_keep(size, open_share)))


SUDOKU_VARIANTS = ("killer", "arrow", "evenodd", "sandwich", "skyscrapersudoku")


def _variant_items(
    family: str, grid: list[list[int]], rng: random.Random
) -> list[tuple[str, str, object]]:
    """The rules of one Sudoku variant read off a solved `grid`: (section, key, payload) items.

    Items of one section are written together; `key` orders them and, for the clue lines,
    is the index of the clue.
    """
    size = len(grid)
    out: list[tuple[str, str, object]] = []
    if family == "evenodd":
        for r, c in _cells(size):
            out.append(("Parity", f"{r},{c}", "eo"[grid[r][c] % 2]))
    elif family == "sandwich":
        for i in range(size):
            for name, line in (
                ("SandwichRows", grid[i]),
                ("SandwichColumns", [grid[r][i] for r in range(size)]),
            ):
                a, b = sorted((line.index(1), line.index(size)))
                out.append((name, f"{i}", sum(line[a + 1 : b])))
    elif family == "skyscrapersudoku":
        for i in range(size):
            column = [grid[r][i] for r in range(size)]
            lanes = {
                "SkyscraperTop": column,
                "SkyscraperBottom": column[::-1],
                "SkyscraperLeft": grid[i],
                "SkyscraperRight": grid[i][::-1],
            }
            for name, lane in lanes.items():
                out.append((name, f"{i}", towers.visible(lane)))
    elif family == "killer":
        free = set(_cells(size))
        order = _cells(size)
        rng.shuffle(order)
        for start in order:
            if start not in free:
                continue
            cage = [start]
            free.discard(start)
            while len(cage) < rng.randint(2, 4):
                near = [
                    (r + dr, c + dc)
                    for r, c in cage
                    for dr, dc in STEPS
                    if (r + dr, c + dc) in free
                ]
                if not near:
                    break
                step = rng.choice(near)
                free.discard(step)
                cage.append(step)
            if len(cage) < 2:
                free.add(start)
                continue
            cells = " ".join(_name(cell) for cell in cage)
            out.append(("Killer", cells, f"{sum(grid[r][c] for r, c in cage)}: {cells}"))
    else:  # arrow
        used: set[Cell] = set()
        for bulb in rng.sample(_cells(size), size * size):
            if bulb in used or grid[bulb[0]][bulb[1]] < 3:
                continue
            for _ in range(30):
                path = [bulb]
                for _ in range(rng.randint(2, 3)):
                    near = [
                        (path[-1][0] + dr, path[-1][1] + dc)
                        for dr in (-1, 0, 1)
                        for dc in (-1, 0, 1)
                        if (dr or dc)
                        and 0 <= path[-1][0] + dr < size
                        and 0 <= path[-1][1] + dc < size
                        and (path[-1][0] + dr, path[-1][1] + dc) not in used | set(path)
                    ]
                    if not near:
                        break
                    path.append(rng.choice(near))
                if (
                    len(path) >= 3
                    and sum(grid[r][c] for r, c in path[1:]) == grid[bulb[0]][bulb[1]]
                ):
                    used.update(path)
                    out.append(("Arrows", _name(bulb), " ".join(_name(cell) for cell in path)))
                    break
            if len(out) >= size:
                break
    return out


def fresh_sudoku_variant(
    family: str, size: int, rng: random.Random, open_share: float, comment: str = ""
) -> str | None:
    """A new Killer, Arrow, Even/Odd, Sandwich or Skyscraper Sudoku (4x4 or 6x6; also 9x9 for
    the first three, since sandwich and skyscraper lines are relations over a whole line).

    A random Latin square is the answer; its rules and every digit are given, then dropped in
    random order while the board stays unique, down to a floor set by `open_share`.
    """
    if size not in SUDOKU_BOXES or (size == 9 and family in {"sandwich", "skyscrapersudoku"}):
        raise ValueError(
            f"fresh {family} Sudoku boards are 4 or 6 wide (9 for killer/arrow/evenodd)"
        )
    # Salt the stream with the family, so one seed gives a different answer grid per variant
    # (the same seed for Killer and Sandwich would otherwise draw the same Latin square).
    rng = random.Random(rng.getrandbits(64) ^ zlib.crc32(family.encode()))
    grid = latin_square(size, rng, SUDOKU_BOXES[size])
    rules = _variant_items(family, grid, rng)
    if not rules:
        return None
    rule_items = {("rule", i) for i in range(len(rules))}
    given_items = {("given", r * size + c) for r, c in _cells(size)}

    def build(kept: set[tuple[str, int]]) -> str:
        givens = {divmod(i, size) for kind, i in kept if kind == "given"}
        lines = _header(comment, f"Family: {family}", "Givens:", *_given_rows(grid, givens))
        if size == 6:
            box_rows, box_cols = SUDOKU_BOXES[size]
            lines += ["Boxes:"]
            lines += [
                " ".join(f"{r // box_rows + 1},{c // box_cols + 1}" for c in range(size))
                for r in range(size)
            ]
        chosen = [rules[i] for kind, i in sorted(kept) if kind == "rule"]
        sections: dict[str, list[tuple[str, object]]] = {}
        for section, key, payload in chosen:
            sections.setdefault(section, []).append((key, payload))
        for section, entries in sections.items():
            lines.append(f"{section}:")
            if section == "Parity":
                marks = {tuple(map(int, key.split(","))): str(p) for key, p in entries}
                lines += [
                    " ".join(marks.get((r, c), ".") for c in range(size)) for r in range(size)
                ]
            elif section.startswith(("Sandwich", "Skyscraper")):
                tokens = {int(key): str(p) for key, p in entries}
                lines.append(" ".join(tokens.get(i, ".") for i in range(size)))
            else:
                lines += [str(p) for _, p in entries]
        return "\n".join(lines) + "\n"

    # Givens go first, with every rule present, so the variant's rules carry the puzzle; then
    # rules the answer does not need are dropped, down to a floor set by `open_share`.
    givens = thin(given_items, lambda kept: build(kept | rule_items), rng)
    floor = max(2, round((1 - open_share) * len(rule_items)))
    kept_rules = thin(rule_items, lambda kept: build(givens | kept), rng, keep_at_least=floor)
    return build(givens | kept_rules)


def fresh_futoshiki(
    size: int, rng: random.Random, open_share: float, sign_share: float = 0.3, comment: str = ""
) -> str:
    """A new Futoshiki: a random Latin square, some inequality signs, then fewer givens."""
    grid = latin_square(size, rng)
    pairs = [((r, c), (r, c + 1)) for r in range(size) for c in range(size - 1)]
    pairs += [((r, c), (r + 1, c)) for r in range(size - 1) for c in range(size)]
    signs = {pair for pair in pairs if rng.random() < sign_share}

    def build(givens: set[Cell], chosen: set[Pair] = signs) -> str:
        lines = _header(comment, "Grid:", *_given_rows(grid, givens), "Signs:")
        for a, b in sorted(chosen):
            sign = ">" if grid[a[0]][a[1]] > grid[b[0]][b[1]] else "<"
            lines.append(f"{_name(a)} {sign} {_name(b)}")
        return "\n".join(lines) + "\n"

    givens = thin(_cells(size), build, rng, keep_at_least=_keep(size, open_share))
    kept = thin(signs, lambda chosen: build(givens, chosen), rng, keep_at_least=len(signs) // 2)
    return build(givens, kept)


def _cages(size: int, rng: random.Random, sizes: tuple[int, ...]) -> dict[Cell, int]:
    """Cut the board into connected cages whose sizes are drawn from `sizes`."""
    owner: dict[Cell, int] = {}
    for start in _cells(size):
        if start in owner:
            continue
        cage, target = len(set(owner.values())), rng.choice(sizes)
        members = [start]
        owner[start] = cage
        while len(members) < target:
            options = [
                (r + dr, c + dc)
                for r, c in members
                for dr, dc in STEPS
                if 0 <= r + dr < size and 0 <= c + dc < size and (r + dr, c + dc) not in owner
            ]
            if not options:
                break
            cell = rng.choice(options)
            owner[cell] = cage
            members.append(cell)
    return _merge_single_cell_cages(owner, rng)


def _merge_single_cell_cages(owner: dict[Cell, int], rng: random.Random) -> dict[Cell, int]:
    """Merge each leftover singleton into a touching cage; connectivity is preserved."""
    owner = owner.copy()
    sizes = Counter(owner.values())
    singles = [cell for cell, cage in owner.items() if sizes[cage] == 1]
    rng.shuffle(singles)
    for r, c in singles:
        cage = owner[r, c]
        if sizes[cage] != 1:
            continue
        neighbours = sorted(
            {
                owner[r + dr, c + dc]
                for dr, dc in STEPS
                if (r + dr, c + dc) in owner and owner[r + dr, c + dc] != cage
            }
        )
        if not neighbours:
            raise ValueError("Calcudoku needs at least two cells to avoid single-cell cages")
        target = rng.choice(neighbours)
        owner[r, c] = target
        sizes[target] += 1
        sizes[cage] -= 1
    return owner


def _cage_clue(values: list[int], rng: random.Random) -> str:
    if len(values) == 1:
        return str(values[0])
    if len(values) == 2:
        high, low = max(values), min(values)
        options = [f"{high - low}-", f"{sum(values)}+"]
        if high % low == 0:
            options.append(f"{high // low}/")
        return rng.choice(options)
    product = 1
    for value in values:
        product *= value
    return rng.choice([f"{sum(values)}+", f"{product}x"])


def calcudoku_from_solution(
    grid: list[list[int]],
    owner: dict[Cell, int],
    rng: random.Random,
    comment: str = "",
    clues: dict[int, str] | None = None,
) -> str:
    """Build non-singleton cages, retaining supplied clues only for unchanged cages."""
    merged = _merge_single_cell_cages(owner, rng)
    cages = sorted(set(merged.values()))
    ids = {cage: f"cage{i}" for i, cage in enumerate(cages)}
    size = len(grid)
    lines = _header(comment, f"Size: {size}", "Grid:")
    lines += [" ".join(ids[merged[r, c]] for c in range(size)) for r in range(size)]
    lines.append("Cages:")
    for cage in cages:
        cells = sorted(cell for cell, group in merged.items() if group == cage)
        original = {cell for cell, group in owner.items() if group == cage}
        label = (clues or {}).get(cage) if set(cells) == original else None
        if label is None:
            label = _cage_clue([grid[r][c] for r, c in cells], rng)
        lines.append(f"{ids[cage]}: {label}")
    return "\n".join(lines) + "\n"


def fresh_calcudoku(
    size: int, rng: random.Random, attempts: int = 200, comment: str = ""
) -> str | None:
    """A new Calcudoku: a random Latin square cut into cages with arithmetic clues."""
    if size < 2:
        raise ValueError("fresh Calcudoku boards need to be at least 2x2")
    for _ in range(attempts):
        grid = latin_square(size, rng)
        owner = _cages(size, rng, (2, 2, 2, 3, 3, 4))
        text = calcudoku_from_solution(grid, owner, rng, comment)
        if is_unique(text):
            return text
    return None


def star_placement(size: int, stars: int, rng: random.Random) -> set[Cell] | None:
    """Random cells with `stars` per row and column, none touching, even diagonally."""
    chosen: set[Cell] = set()
    columns = [0] * size

    def fill(row: int) -> bool:
        if row == size:
            return True
        options = [
            combo
            for combo in itertools.combinations(range(size), stars)
            if all(b - a > 1 for a, b in itertools.pairwise(combo))
            and all(columns[c] < stars for c in combo)
            and not any((row - 1, c + d) in chosen for c in combo for d in (-1, 0, 1))
        ]
        rng.shuffle(options)
        for combo in options:
            for c in combo:
                chosen.add((row, c))
                columns[c] += 1
            if fill(row + 1):
                return True
            for c in combo:
                chosen.discard((row, c))
                columns[c] -= 1
        return False

    return chosen if fill(0) and all(count == stars for count in columns) else None


def _star_regions(
    size: int, placement: set[Cell], stars: int, rng: random.Random
) -> dict[Cell, int] | None:
    """Group the stars `stars` at a time into connected regions, then fill the board."""
    owner: dict[Cell, int] = {}
    left = sorted(placement)
    rng.shuffle(left)
    region = 0
    while left:
        group = [left.pop()]
        while len(group) < stars:
            group.append(min(left, key=lambda s: abs(s[0] - group[0][0]) + abs(s[1] - group[0][1])))
            left.remove(group[-1])
        for star in group[1:]:
            path = _path(size, group[0], star, owner, placement)
            if path is None:
                return None
            for cell in path:
                owner[cell] = region
        owner[group[0]] = region
        region += 1
    while len(owner) < size * size:
        options = [
            ((r + dr, c + dc), i)
            for (r, c), i in owner.items()
            for dr, dc in STEPS
            if 0 <= r + dr < size and 0 <= c + dc < size and (r + dr, c + dc) not in owner
        ]
        cell, chosen = rng.choice(options)
        owner[cell] = chosen
    return owner


def _path(
    size: int, start: Cell, goal: Cell, owner: dict[Cell, int], stars: set[Cell]
) -> list[Cell] | None:
    """A shortest free path between two stars that passes no other star or region."""
    previous: dict[Cell, Cell | None] = {start: None}
    queue = [start]
    for cell in queue:
        if cell == goal:
            path = []
            step: Cell | None = cell
            while step is not None:
                path.append(step)
                step = previous[step]
            return path
        r, c = cell
        for dr, dc in STEPS:
            nxt = (r + dr, c + dc)
            if (
                0 <= nxt[0] < size
                and 0 <= nxt[1] < size
                and nxt not in previous
                and nxt not in owner
                and (nxt not in stars or nxt == goal)
            ):
                previous[nxt] = cell
                queue.append(nxt)
    return None


def fresh_starbattle(
    size: int,
    rng: random.Random,
    stars: int,
    open_share: float = 1.0,
    attempts: int = 200,
    comment: str = "",
    *,
    tier: str = "medium",
) -> str | None:
    """A new Queens or Star Battle board with a fresh placement and connected regions."""
    for _ in range(attempts):
        placement = star_placement(size, stars, rng)
        owner = _star_regions(size, placement, stars, rng) if placement else None
        if owner is None or placement is None:
            continue
        blank = _region_text("starbattle", size, owner, [], comment).replace(
            "Regions:", f"Stars: {stars}\nRegions:", 1
        )
        solution = placement

        def build(givens: set[Cell], blank: str = blank, solution: set[Cell] = solution) -> str:
            rows = [
                " ".join(
                    ("*" if (r, c) in solution else ".") if (r, c) in givens else "?"
                    for c in range(size)
                )
                for r in range(size)
            ]
            return blank + "Givens:\n" + "\n".join(rows) + "\n"

        if stars == 1:
            if tier == "easy":
                given = {rng.choice(sorted(solution))}
                candidate = build(given)
                if is_unique(candidate):
                    return candidate
            elif is_unique(blank):
                return blank
            continue
        if open_share >= 1 and is_unique(blank):
            return blank
        keep = _keep(size, open_share) if open_share < 1 else 0
        return build(thin(_cells(size), build, rng, keep_at_least=keep))
    return None


def fresh_tents(
    size: int, rng: random.Random, attempts: int = 400, comment: str = ""
) -> str | None:
    """A new Tents and Trees board: random tent and tree pairs, then row and column counts."""
    for _ in range(attempts):
        tents: set[Cell] = set()
        trees: set[Cell] = set()
        cells = _cells(size)
        rng.shuffle(cells)
        for r, c in cells[: size * size // 4]:
            near = {(r + dr, c + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1)}
            if (r, c) in trees or near & tents:
                continue
            if any((r + dr, c + dc) in trees for dr, dc in STEPS):
                continue
            spots = [
                (r + dr, c + dc)
                for dr, dc in STEPS
                if 0 <= r + dr < size
                and 0 <= c + dc < size
                and (r + dr, c + dc) not in trees
                and not any((r + dr + a, c + dc + b) in tents for a, b in STEPS)
            ]
            if spots:
                tents.add((r, c))
                trees.add(rng.choice(spots))
        lines = _header(comment, "Family: tents", f"Size: {size}", "Trees:")
        lines += [
            " ".join("T" if (r, c) in trees else "." for c in range(size)) for r in range(size)
        ]
        lines += ["RowCounts:", " ".join(str(sum(t[0] == r for t in tents)) for r in range(size))]
        lines += [
            "ColumnCounts:",
            " ".join(str(sum(t[1] == c for t in tents)) for c in range(size)),
        ]
        text = "\n".join(lines) + "\n"
        try:
            if is_unique(text):
                return text
        except ValueError:  # a tree without a free neighbour
            continue
    return None


def fresh_battleships(size: int, rng: random.Random, comment: str = "") -> str | None:
    """Place a fresh non-touching fleet, then thin shaped givens by independent search."""
    fleets = {
        4: (2, 1, 1),
        6: (3, 2, 2, 1, 1, 1),
        8: (4, 3, 2, 2, 1, 1, 1),
        10: (4, 3, 3, 2, 2, 2, 1, 1, 1, 1),
    }
    if size not in fleets:
        raise ValueError("fresh Battleships supports sizes 4, 6, 8 and 10")
    fleet = fleets[size]
    template = battleships.Puzzle(
        size,
        [size] * size,
        [size] * size,
        [[-1] * size for _ in range(size)],
        fleet,
        tuple(tuple("." for _ in range(size)) for _ in range(size)),
    )
    positions = battleships.ships(template)
    for _ in range(100):
        chosen: list[battleships.Ship] = []
        occupied: set[Cell] = set()
        forbidden: set[Cell] = set()
        for length in fleet:
            options = [
                ship
                for ship in positions
                if len(ship.cells) == length and not set(ship.cells) & forbidden
            ]
            if not options:
                break
            ship = rng.choice(options)
            chosen.append(ship)
            occupied.update(ship.cells)
            forbidden.update(ship.cells)
            forbidden.update(ship.halo)
        if len(chosen) != len(fleet):
            continue
        shapes = {
            cell: battleships.segment(ship.cells, cell) for ship in chosen for cell in ship.cells
        }

        def build(
            givens: set[Cell],
            occupied: set[Cell] = occupied,
            shapes: dict[Cell, str] = shapes,
        ) -> str:
            lines = _header(comment, "Family: battleships", f"Size: {size}", "Fleet:")
            lines += [" ".join(map(str, fleet)), "RowCounts:"]
            lines += [" ".join(str(sum(r == row for r, _ in occupied)) for row in range(size))]
            lines += ["ColumnCounts:"]
            lines += [" ".join(str(sum(c == col for _, c in occupied)) for col in range(size))]
            lines += ["Givens:"]
            lines += [
                " ".join(shapes.get((r, c), "0") if (r, c) in givens else "." for c in range(size))
                for r in range(size)
            ]
            return "\n".join(lines) + "\n"

        kept = thin(_cells(size), build, rng)
        return build(kept)
    return None


def fresh_towers(size: int, rng: random.Random, open_share: float, comment: str = "") -> str | None:
    """A new Towers puzzle: a random Latin square with every edge clue stated.

    Random givens are added only if the edges alone leave two answers, and are thinned
    straight away, so the edge clues carry the puzzle. Then clues that uniqueness does not
    need are dropped, down to `_clue_floor`.
    """
    if size not in towers.SIZES:
        raise ValueError(f"fresh Towers boards are {towers.SIZES.start} to {towers.SIZES[-1]} wide")
    grid = latin_square(size, rng)
    columns = [[grid[r][c] for r in range(size)] for c in range(size)]
    views = {
        "Top": columns,
        "Bottom": [column[::-1] for column in columns],
        "Left": grid,
        "Right": [row[::-1] for row in grid],
    }
    every = {(side, i) for side in views for i in range(size)}

    def build(clues: set[tuple[str, int]], givens: set[Cell]) -> str:
        lines = _header(comment, "Family: towers", f"Size: {size}")
        for side, lanes in views.items():
            shown = (
                str(towers.visible(lane)) if (side, i) in clues else "."
                for i, lane in enumerate(lanes)
            )
            lines += [f"{side}:", " ".join(shown)]
        if givens:
            lines += ["Givens:", *_given_rows(grid, givens)]
        return "\n".join(lines) + "\n"

    # Start from every clue and add random givens only if the edges alone leave two answers.
    givens: set[Cell] = set()
    spare = _cells(size)
    rng.shuffle(spare)
    while not is_unique(build(every, givens)):
        givens.add(spare.pop())
    givens = thin(givens, lambda kept: build(every, kept), rng)
    kept = thin(
        every, lambda clues: build(clues, givens), rng, keep_at_least=_clue_floor(size, open_share)
    )
    return build(kept, givens)


def fresh_mosaic(size: int, rng: random.Random, open_share: float, comment: str = "") -> str | None:
    """A new Mosaic: a random colouring, every window count, then counts thinned.

    A colouring whose full set of counts still leaves two answers is redrawn. At least
    `1 - open_share` of the cells keep their number, so a larger `open_share` asks for
    fewer clues and a harder puzzle.
    """
    if size not in mosaic.SIZES:
        raise ValueError(f"fresh Mosaic boards are {mosaic.SIZES.start} to {mosaic.SIZES[-1]} wide")
    template = mosaic.Puzzle([[None] * size for _ in range(size)])
    for _ in range(50):
        black = {cell for cell in _cells(size) if rng.random() < 0.5}
        build = partial(_mosaic_text, template, black, size, comment)
        everything = set(_cells(size))
        if not is_unique(build(everything)):
            continue
        floor = round((1 - open_share) * size * size)
        return build(thin(everything, build, rng, keep_at_least=floor))
    return None


def _mosaic_text(
    template: mosaic.Puzzle, black: set[Cell], size: int, comment: str, clues: set[Cell]
) -> str:
    """A Mosaic file for the colouring `black`, stating the window count of each cell in `clues`."""
    rows = [
        " ".join(
            str(sum(near in black for near in template.window((r, c)))) if (r, c) in clues else "."
            for c in range(size)
        )
        for r in range(size)
    ]
    return "\n".join(_header(comment, "Family: mosaic", f"Size: {size}", "Clues:", *rows)) + "\n"


def fresh_dominosa(size: int, rng: random.Random, comment: str = "") -> str | None:
    """A new Dominosa with highest number `size`: a random tiling, a shuffled domino set.

    The numbers are placed by laying every domino type once on a random tiling, each with a
    random orientation; boards with a second answer are redrawn, a few hundred times.
    """
    if size not in dominosa.MAXIMUM:
        raise ValueError(f"fresh Dominosa goes up to {dominosa.MAXIMUM[-1]} (the highest number)")
    rows, cols = size + 1, size + 2
    for _ in range(300):
        pairs = _random_tiling(rows, cols, rng)
        kinds = [(low, high) for low in range(size + 1) for high in range(low, size + 1)]
        rng.shuffle(kinds)
        numbers = [[0] * cols for _ in range(rows)]
        for ((r0, c0), (r1, c1)), (low, high) in zip(pairs, kinds, strict=True):
            if rng.random() < 0.5:
                low, high = high, low
            numbers[r0][c0], numbers[r1][c1] = low, high
        lines = _header(comment, "Family: dominosa", "Numbers:")
        lines += [" ".join(map(str, row)) for row in numbers]
        text = "\n".join(lines) + "\n"
        if is_unique(text):
            return text
    return None


TIER_GRADES = {
    "easy": frozenset({"single", "count"}),
    "medium": frozenset({"relations", "subsumption", "cover2"}),
    "hard": frozenset({"cover3", "chains", "what_if"}),
}


def _partition(size: int, biggest: int, rng: random.Random) -> list[list[Cell]]:
    """Cut a `size` x `size` board into random rectangles, each at most `2 * biggest` cells."""
    free = {(r, c) for r in range(size) for c in range(size)}
    pieces: list[list[Cell]] = []
    for r, c in _cells(size):
        if (r, c) not in free:
            continue
        shapes = [
            (h, w)
            for h in range(1, min(biggest, size - r) + 1)
            for w in range(1, min(biggest, size - c) + 1)
            if h * w <= biggest * 2
            and all((r + i, c + j) in free for i in range(h) for j in range(w))
        ]
        h, w = rng.choice(shapes)
        pieces.append([(r + i, c + j) for i in range(h) for j in range(w)])
        free.difference_update(pieces[-1])
    return pieces


def fresh_rectangles(
    size: int, rng: random.Random, open_share: float, comment: str = "", tier: str = "easy"
) -> str | None:
    """A new Rectangles board: a random partition into rectangles, one number each.

    The number sits in a random cell of its rectangle. `open_share` stretches the largest
    rectangle (more open means bigger pieces, fewer numbers and a harder board); boards with a
    second answer are redrawn, a few hundred times.
    """
    if size not in range(3, rectangles.BIGGEST + 1):
        raise ValueError(f"fresh Rectangles boards are 3 to {rectangles.BIGGEST} wide")
    biggest = max(3, round(2 + open_share * size))
    for _ in range(300):
        pieces = _partition(size, biggest, rng)
        numbers = [rng.choice(piece) for piece in pieces]
        if not is_unique(_rectangles_text(size, pieces, numbers, comment)):
            continue
        if tier == "hard":
            from csp import climb  # imported late: climb builds on this module

            found = climb.rectangles(size, pieces, numbers, rng, TIER_GRADES[tier], comment)
            if found is not None:
                return found
            continue
        # Harder boards leave more candidate rectangles per number: move numbers about inside
        # their pieces, keeping a move whenever the board stays unique and the total grows.
        best = _candidate_total(_rectangles_text(size, pieces, numbers, comment))
        for _ in range(round(open_share * 200)):
            index = rng.randrange(len(pieces))
            before = numbers[index]
            numbers[index] = rng.choice(pieces[index])
            text = _rectangles_text(size, pieces, numbers, comment)
            total = _candidate_total(text)
            if total >= best and is_unique(text):
                best = total
            else:
                numbers[index] = before
        return _rectangles_text(size, pieces, numbers, comment)
    return None


def _rectangles_text(size: int, pieces: list[list[Cell]], numbers: list[Cell], comment: str) -> str:
    """A Rectangles file whose pieces each carry their area at the cell in `numbers`."""
    clues = [[0] * size for _ in range(size)]
    for piece, (r, c) in zip(pieces, numbers, strict=True):
        clues[r][c] = len(piece)
    rows = [" ".join(str(v) if v else "." for v in row) for row in clues]
    return "\n".join(_header(comment, "Family: rectangles", "Clues:", *rows)) + "\n"


def _candidate_total(text: str) -> int:
    """How many rectangles the numbers of a board could each still be: a cheap difficulty proxy."""
    puzzle = rectangles.parse(text)
    return sum(len(puzzle.candidates(cell)) for cell in puzzle.numbered)


def fresh_coloured_shikaku(
    size: int, rng: random.Random, open_share: float, comment: str = ""
) -> str | None:
    """Plant a coloured tiling, pair some same-colour markers, and thin area and colour clues."""
    if size not in range(3, rectangles.BIGGEST + 1):
        raise ValueError(f"fresh Coloured Shikaku boards are 3 to {rectangles.BIGGEST} wide")
    for _ in range(100):
        pieces = _partition(size, max(2, round(2 + open_share * size)), rng)
        if len(pieces) < 4:
            continue
        markers = [rng.choice(piece) for piece in pieces]
        owner = {cell: str(i) for i, piece in enumerate(pieces) for cell in piece}
        grid = [[owner[r, c] for c in range(size)] for r in range(size)]
        shape = mapcolour.Puzzle(grid, {})
        neighbours: dict[str, set[str]] = {region: set() for region in shape.regions}
        for a, b in shape.borders:
            neighbours[a].add(b)
            neighbours[b].add(a)
        colouring: dict[str, str] = {}
        for region in rng.sample(shape.regions, len(pieces)):
            free = [
                colour
                for colour in mapcolour.COLOURS
                if all(colouring.get(other) != colour for other in neighbours[region])
            ]
            if not free:
                break
            colouring[region] = rng.choice(free)
        if len(colouring) != len(pieces):
            continue
        colours = [colouring[str(i)] for i in range(len(pieces))]
        pairs: list[tuple[int, int]] = []
        for colour in mapcolour.COLOURS:
            group = [i for i, value in enumerate(colours) if value == colour]
            rng.shuffle(group)
            pairs.extend(zip(group[::2], group[1::2], strict=False))
        letters = {i: chr(ord("A") + j) for j, pair in enumerate(pairs[:26]) for i in pair}
        if not letters:
            continue
        areas = [len(piece) for piece in pieces]

        def build(
            numbered: set[int],
            given: set[int],
            markers: list[Cell] = markers,
            areas: list[int] = areas,
            letters: dict[int, str] = letters,
            colours: list[str] = colours,
        ) -> str:
            clues = [["."] * size for _ in range(size)]
            for i, (r, c) in enumerate(markers):
                label = str(areas[i]) if i in numbered else "?"
                clues[r][c] = f"{label}:{letters[i]}" if i in letters else label
            lines = _header(comment, f"Family: {coloured_shikaku.FAMILY}", "Clues:")
            lines.extend(" ".join(row) for row in clues)
            lines.append("Givens:")
            lines.extend(f"{rectangles.cell_name(markers[i])} {colours[i]}" for i in sorted(given))
            return "\n".join(lines) + "\n"

        all_markers = set(range(len(pieces)))
        if not is_unique(build(all_markers, all_markers)):
            continue
        floor = max(1, min(len(pieces) - 1, round((1 - open_share) * len(pieces))))
        given = thin(all_markers, partial(build, all_markers), rng, keep_at_least=floor)
        numbered = thin(all_markers, partial(build, given=given), rng, keep_at_least=floor)
        if given != all_markers and numbered != all_markers:
            return build(numbered, given)
    return None


def _square_tiling(size: int, rng: random.Random, share: float) -> list[Rect] | None:
    """Tile the board with random squares so that no four share a corner, or None."""
    owner = [[-1] * size for _ in range(size)]
    squares: list[Rect] = []
    budget = [4000]

    def clash(top: int, left: int, side: int) -> bool:
        for r in range(max(0, top - 1), min(size - 1, top + side)):
            for c in range(max(0, left - 1), min(size - 1, left + side)):
                ids = {owner[r][c], owner[r][c + 1], owner[r + 1][c], owner[r + 1][c + 1]}
                if -1 not in ids and len(ids) == 4:
                    return True
        return False

    def grow(index: int) -> bool:
        budget[0] -= 1
        if budget[0] < 0:
            return False
        while index < size * size and owner[index // size][index % size] >= 0:
            index += 1
        if index == size * size:
            return True
        top, left = divmod(index, size)
        sides = [1]
        while (
            top + sides[-1] < size
            and left + sides[-1] < size
            and sides[-1] < size - 1
            and all(owner[top + i][left + sides[-1]] < 0 for i in range(sides[-1] + 1))
            and all(owner[top + sides[-1]][left + i] < 0 for i in range(sides[-1] + 1))
        ):
            sides.append(sides[-1] + 1)
        # Bigger squares are tried first with probability `share`, so it sets the grain.
        sides.sort(key=lambda side: rng.random() * (side if rng.random() < share else 1 / side))
        sides.reverse()
        for side in sides:
            squares.append((top, left, top + side - 1, left + side - 1))
            for r in range(top, top + side):
                for c in range(left, left + side):
                    owner[r][c] = len(squares) - 1
            if not clash(top, left, side) and grow(index + 1):
                return True
            for r in range(top, top + side):
                for c in range(left, left + side):
                    owner[r][c] = -1
            squares.pop()
        return False

    return squares if grow(0) else None


def _colour_squares(squares: list[Rect], rng: random.Random) -> dict[int, str] | None:
    return _colour_pieces((rectangles.cells_of(square) for square in squares), rng)


def _colour_pieces(pieces: Iterable[Iterable[Cell]], rng: random.Random) -> dict[int, str] | None:
    """Four-colour a tiling so that no two pieces sharing a side match, or None."""
    owner = {cell: i for i, piece in enumerate(pieces) for cell in piece}
    neighbours: dict[int, set[int]] = {i: set() for i in sorted(set(owner.values()))}
    for (r, c), i in owner.items():
        for other in ((r, c + 1), (r + 1, c)):
            j = owner.get(other)
            if j is not None and j != i:
                neighbours[i].add(j)
                neighbours[j].add(i)
    colouring: dict[int, str] = {}

    def colour(order: list[int]) -> bool:
        if not order:
            return True
        square, rest = order[0], order[1:]
        for choice in rng.sample(mapcolour.COLOURS, len(mapcolour.COLOURS)):
            if all(colouring.get(other) != choice for other in neighbours[square]):
                colouring[square] = choice
                if colour(rest):
                    return True
                del colouring[square]
        return False

    return colouring if colour(sorted(neighbours, key=lambda i: -len(neighbours[i]))) else None


def _tetromino_tiling(size: int, rng: random.Random) -> list[unique_marker.Piece] | None:
    cells = _cells(size)
    options: dict[Cell, list[unique_marker.Piece]] = {cell: [] for cell in cells}
    for piece in unique_marker.placements(size, size):
        for cell in piece:
            options[cell].append(piece)
    for choices in options.values():
        rng.shuffle(choices)
    covered: set[Cell] = set()
    pieces: list[unique_marker.Piece] = []
    budget = 4000

    def tile() -> bool:
        nonlocal budget
        budget -= 1
        if budget < 0:
            return False
        cell = next((cell for cell in cells if cell not in covered), None)
        if cell is None:
            return True
        for piece in options[cell]:
            if not piece.isdisjoint(covered):
                continue
            covered.update(piece)
            pieces.append(piece)
            if tile():
                return True
            pieces.pop()
            covered.difference_update(piece)
        return False

    return pieces if tile() else None


def _marker_clues(
    size: int,
    pieces: list[unique_marker.Piece],
    colours: dict[int, str],
    rng: random.Random,
    open_share: float,
    comment: str,
) -> str | None:
    markers: dict[grid_position.Position, str] = {}
    owner = {cell: index for index, piece in enumerate(pieces) for cell in piece}
    for index, piece in enumerate(pieces):
        cells = sorted(piece)
        edges = [(a, b) for a in cells for b in grid_position.neighbours(a) if a < b and b in piece]
        position = rng.choice(edges) if rng.random() < 0.5 else (rng.choice(cells),)
        markers[position] = colours[index]
    borders = sorted(
        (a, b)
        for a in owner
        for b in grid_position.neighbours(a)
        if a < b and b in owner and owner[a] != owner[b]
    )
    labels = dict(zip(mapcolour.COLOURS, rng.sample(string.ascii_uppercase, 4), strict=True))
    decoys = {
        pos: rng.choice(list(labels.values()))
        for pos in rng.sample(borders, max(1, round(len(pieces) * open_share)))
    }

    def build(fixed: set[grid_position.Position], named: set[grid_position.Position]) -> str:
        lines = _header(
            comment, f"Family: {unique_marker.FAMILY}", f"Size: {size}x{size}", "Markers:"
        )
        for pos in sorted(markers.keys() | decoys.keys()):
            clue = (
                decoys[pos]
                if pos in decoys
                else markers[pos]
                if pos in fixed
                else labels[markers[pos]]
                if pos in named
                else "?"
            )
            lines.append(f"{grid_position.name(pos)} {clue}")
        return "\n".join(lines) + "\n"

    if not is_unique(build(set(markers), set(markers))):
        return None
    fixed = thin(
        markers,
        lambda kept: build(kept, set(markers)),
        rng,
        keep_at_least=max(1, round(len(markers) * (1 - open_share))),
    )
    named = thin(set(markers) - fixed, lambda kept: build(fixed, kept), rng)
    return build(fixed, named)


def fresh_unique_marker(
    size: int, rng: random.Random, open_share: float, comment: str
) -> str | None:
    if not 4 <= size <= 16 or size % 2:
        raise ValueError("Unique Marker needs an even side from 4 to 16")
    for _ in range(24):
        pieces = _tetromino_tiling(size, rng)
        if (
            pieces is not None
            and (colours := _colour_pieces(pieces, rng)) is not None
            and (text := _marker_clues(size, pieces, colours, rng, open_share, comment)) is not None
        ):
            return text
    return None


def _square_jam_clues(
    size: int, colours: dict[Cell, str], rng: random.Random, open_share: float, comment: str
) -> str:
    """Thin colour givens, then letters, from a full colouring; `open_share` sets how far."""
    names = dict(zip(mapcolour.COLOURS, rng.sample(string.ascii_uppercase, 4), strict=True))

    def build(kept: set[tuple[str, Cell]]) -> str:
        grid = [["."] * size for _ in range(size)]
        for kind, (r, c) in kept:
            if kind == "letter":
                grid[r][c] = names[colours[r, c]]
        lines = _header(comment, f"Family: {square_jam.FAMILY}", "Grid:")
        lines.extend(" ".join(row) for row in grid)
        lines.append("Givens:")
        lines.extend(
            f"{rectangles.cell_name(cell)} {colours[cell]}"
            for kind, cell in sorted(kept)
            if kind == "given"
        )
        return "\n".join(lines) + "\n"

    # A full colouring is unique: same-coloured squares never share a side.
    # Thin colours first, so the board leans on letters as the genre does.
    letters = {("letter", cell) for cell in colours}
    given = thin(
        {("given", cell) for cell in colours}, lambda g: build(g | letters), rng, keep_at_least=1
    )
    floor = round((1 - open_share) * len(colours))
    kept = thin(letters, lambda some: build(given | some), rng, keep_at_least=floor)
    return build(given | kept)


def fresh_square_jam(
    size: int, rng: random.Random, open_share: float, comment: str = ""
) -> str | None:
    """Tile with squares, colour them, then thin a full colour-and-letter clue set.

    `open_share` is the share of letter clues the thinning may drop: 1.0 leaves a
    minimal (hard) board, lower values keep more letters and make it easier.
    """
    if size not in range(4, 11):
        raise ValueError("fresh Square Jam boards are 4 to 10 wide")
    for _ in range(60):
        squares = _square_tiling(size, rng, open_share)
        if not squares or len(squares) < size or len(squares) > size * size * 0.6:
            continue
        colouring = _colour_squares(squares, rng)
        if colouring is None:
            continue
        colours = {
            cell: colouring[i]
            for i, square in enumerate(squares)
            for cell in rectangles.cells_of(square)
        }
        return _square_jam_clues(size, colours, rng, open_share, comment)
    return None


def _thermometer_paths(size: int, rng: random.Random) -> list[list[Cell]] | None:
    """Cover a `size` x `size` board with random thermometer paths of 2 to 6 cells, or None."""
    owner: dict[Cell, int] = {}
    paths: list[list[Cell]] = []
    for start in _cells(size):
        if start in owner:
            continue
        path = [start]
        owner[start] = len(paths)
        target = rng.randint(2, 6)
        while len(path) < target:
            r, c = path[-1]
            options = [
                (r + dr, c + dc)
                for dr, dc in STEPS
                if 0 <= r + dr < size and 0 <= c + dc < size and (r + dr, c + dc) not in owner
            ]
            if not options:
                break
            nxt = rng.choice(options)
            owner[nxt] = len(paths)
            path.append(nxt)
        if len(path) < 2:
            return None
        paths.append(path)
    return paths


def _kakuro_runs(white: set[Cell], strict: bool = True) -> list[list[Cell]] | None:
    """Every run of 2 to 4 white cells, across then down, or None if any white cell is
    alone in a direction or any run is longer than four cells."""
    runs: list[list[Cell]] = []
    for step in ((0, 1), (1, 0)):
        for start in sorted(white):
            if (start[0] - step[0], start[1] - step[1]) in white:
                continue
            run = [start]
            while (run[-1][0] + step[0], run[-1][1] + step[1]) in white:
                run.append((run[-1][0] + step[0], run[-1][1] + step[1]))
            if strict and not 2 <= len(run) <= 4:
                return None
            runs.append(run)
    return runs


def _kakuro_layout(size: int, rng: random.Random) -> set[Cell]:
    """White cells of a valid Kakuro layout: blacken random cells of the full interior while
    that does not leave more runs outside 2 to 4 cells."""

    def bad(white: set[Cell]) -> int:
        runs = _kakuro_runs(white, strict=False) or []
        return sum(not 2 <= len(run) <= 4 for run in runs)

    white = {(r, c) for r in range(1, size) for c in range(1, size)}
    for _ in range(80):
        if not bad(white):
            break
        cell = rng.choice(sorted(white))
        if bad(white - {cell}) <= bad(white):
            white = white - {cell}
    return white


def _kakuro_text(size: int, white: set[Cell], digit: dict[Cell, int], comment: str) -> str | None:
    """The Kakuro file for `white` cells holding `digit`, or None if the runs are not valid."""
    runs = _kakuro_runs(white)
    if runs is None:
        return None
    down: dict[Cell, int] = {}
    across: dict[Cell, int] = {}
    for run in runs:
        total = sum(digit[cell] for cell in run)
        if run[1][0] == run[0][0]:
            across[run[0][0], run[0][1] - 1] = total
        else:
            down[run[0][0] - 1, run[0][1]] = total
    rows = []
    for r in range(size):
        tokens = []
        for c in range(size):
            if (r, c) in white:
                tokens.append(".")
            elif (r, c) in down or (r, c) in across:
                tokens.append(f"{down.get((r, c), '')}\\{across.get((r, c), '')}")
            else:
                tokens.append("X")
        rows.append(" ".join(tokens))
    return "\n".join(_header(comment, "Family: kakuro", "Grid:", *rows)) + "\n"


def _distinct_digits(
    cells: list[Cell], runs: list[list[Cell]], rng: random.Random
) -> dict[Cell, int] | None:
    """Digits 1-9 for `cells`, distinct within every run, by randomised backtracking."""
    digit: dict[Cell, int] = {}

    def fill(index: int) -> bool:
        if index == len(cells):
            return True
        cell = cells[index]
        options = list(range(1, 10))
        rng.shuffle(options)
        for d in options:
            if all(d not in {digit.get(c) for c in run} for run in runs if cell in run):
                digit[cell] = d
                if fill(index + 1):
                    return True
                del digit[cell]
        return False

    return digit if fill(0) else None


def fresh_kakuro(size: int, rng: random.Random, comment: str = "") -> str | None:
    """A new Kakuro: a random layout of runs of 2 to 4 cells, random distinct digits in each.

    Sums are read off the digits, so they are always consistent. While the board has a second
    answer, a cell where the two answers differ is turned black (when the runs stay valid);
    the digits of the remaining cells still solve it, and so the search converges.
    """
    if size not in range(4, kakuro.BIGGEST + 1):
        raise ValueError(f"fresh Kakuro boards are 4 to {kakuro.BIGGEST} wide")
    for _ in range(200):
        white = _kakuro_layout(size, rng)
        runs = _kakuro_runs(white)
        if runs is None:
            continue
        digit = _distinct_digits(sorted(white), runs, rng)
        if digit is None:
            continue
        for _ in range(30):
            text = _kakuro_text(size, white, digit, comment)
            if text is None:
                break
            answers = bruteforce.solutions(text, "kakuro", limit=2)
            if len(answers) == 1:
                return text
            differing = [
                cell for cell in sorted(white) if answers[0][_name(cell)] != answers[1][_name(cell)]
            ]
            rng.shuffle(differing)
            for cell in differing:
                if _kakuro_runs(white - {cell}) is not None:
                    white = white - {cell}
                    break
            else:
                break
    return None


def _hamiltonian_path(
    cells: set[Cell], diagonal: bool, rng: random.Random, budget: int = 20000
) -> list[Cell] | None:
    """A random path through every cell of `cells`, each step to a touching cell, or None.

    Backtracking that tries the neighbour with the fewest onward moves first (Warnsdorff's
    rule, ties broken at random), within a step budget.
    """
    reach = [
        (dr, dc)
        for dr in (-1, 0, 1)
        for dc in (-1, 0, 1)
        if (dr or dc) and (diagonal or not (dr and dc))
    ]
    steps = 0

    def onward(cell: Cell, used: set[Cell]) -> list[Cell]:
        return [
            (cell[0] + dr, cell[1] + dc)
            for dr, dc in reach
            if (cell[0] + dr, cell[1] + dc) in cells and (cell[0] + dr, cell[1] + dc) not in used
        ]

    def extend(path: list[Cell], used: set[Cell]) -> bool:
        nonlocal steps
        if len(path) == len(cells):
            return True
        steps += 1
        if steps > budget:
            return False
        options = onward(path[-1], used)
        rng.shuffle(options)
        options.sort(key=lambda nxt: len(onward(nxt, used | {nxt})))
        for nxt in options:
            path.append(nxt)
            used.add(nxt)
            if extend(path, used):
                return True
            path.pop()
            used.discard(nxt)
        return False

    start = rng.choice(sorted(cells))
    path = [start]
    return path if extend(path, {start}) else None


def fresh_hidato(
    family: str, size: int, rng: random.Random, open_share: float, comment: str = ""
) -> str | None:
    """A new Hidato or Numbrix board: a random path through the open cells, thinned givens.

    A few random cells are blocked, a Hamiltonian path numbers the rest, and every number is
    given; givens are dropped at random while the answer stays unique, keeping at least
    `1 - open_share` of them (always 1 and K).
    """
    if size not in range(3, hidato.BIGGEST + 1):
        raise ValueError(f"fresh {family} boards are 3 to {hidato.BIGGEST} wide")
    diagonal = family == "hidato"
    for _ in range(100):
        blocked = {cell for cell in _cells(size) if rng.random() < 0.06}
        cells = set(_cells(size)) - blocked
        path = _hamiltonian_path(cells, diagonal, rng)
        if path is None or len(path) < 6:
            continue
        number = {cell: i + 1 for i, cell in enumerate(path)}

        def build(
            kept: set[int],
            number: dict[Cell, int] = number,
            blocked: set[Cell] = blocked,
        ) -> str:
            rows = [
                " ".join(
                    "X" if (r, c) in blocked else str(number[r, c]) if number[r, c] in kept else "."
                    for c in range(size)
                )
                for r in range(size)
            ]
            return "\n".join(_header(comment, f"Family: {family}", "Grid:", *rows)) + "\n"

        ends = {1, len(path)}
        floor = max(0, round((1 - open_share) * len(path)) - 2)

        def with_ends(kept: set[int], ends: set[int] = ends) -> str:
            return build(kept | ends)

        kept = thin(set(range(1, len(path) + 1)) - ends, with_ends, rng, keep_at_least=floor)
        return build(kept | ends)
    return None


def fresh_thermometers(
    size: int, rng: random.Random, open_share: float, comment: str = ""
) -> str | None:
    """A new Thermometers board: random paths covering the board, random mercury levels.

    Row and column counts are always stated. Random givens are added only if the counts leave
    two answers, then thinned; a larger `open_share` also hides more of the first, so a harder
    board keeps fewer cells known.
    """
    if size not in thermometers.SIZES:
        raise ValueError(
            f"fresh Thermometers boards are {thermometers.SIZES.start} to {thermometers.SIZES[-1]}"
        )
    for _ in range(200):
        paths = _thermometer_paths(size, rng)
        if paths is None:
            continue
        filled: dict[Cell, bool] = {}
        for path in paths:
            level = rng.randint(0, len(path))
            for i, cell in enumerate(path):
                filled[cell] = i < level
        rows = [sum(filled[r, c] for c in range(size)) for r in range(size)]
        columns = [sum(filled[r, c] for r in range(size)) for c in range(size)]

        def build(
            known: set[Cell],
            paths: list[list[Cell]] = paths,
            filled: dict[Cell, bool] = filled,
            rows: list[int] = rows,
            columns: list[int] = columns,
        ) -> str:
            lines = _header(comment, "Family: thermometers", f"Size: {size}", "Thermometers:")
            lines += [" ".join(_name(cell) for cell in path) for path in paths]
            lines += ["Rows:", " ".join(map(str, rows)), "Columns:", " ".join(map(str, columns))]
            if known:
                lines += ["Givens:"]
                lines += [
                    " ".join(
                        str(int(filled[r, c])) if (r, c) in known else "." for c in range(size)
                    )
                    for r in range(size)
                ]
            return "\n".join(lines) + "\n"

        spare = _cells(size)
        rng.shuffle(spare)
        known: set[Cell] = set()
        while not is_unique(build(known)):
            known.add(spare.pop())
        return build(thin(known, build, rng))
    return None


def fresh_magnets(
    size: int, rng: random.Random, open_share: float, comment: str = ""
) -> str | None:
    """A new Magnets board: a random domino tiling, a legal random polarity per domino.

    All eight kinds of line count are stated first; random givens are added only if the counts
    leave two answers, then redundant givens and counts are thinned, down to a floor that a
    larger `open_share` lowers.
    """
    if size not in magnets.SIZES:
        raise ValueError(f"fresh Magnets boards are {', '.join(map(str, magnets.SIZES))} wide")
    for _ in range(100):
        pairs = _random_tiling(size, size, rng)
        pole: dict[Cell, str] = {}
        for first, second in pairs:
            options = [("+", "-"), ("-", "+"), ("0", "0")]
            rng.shuffle(options)
            # About one domino in four is tried as neutral first; otherwise real magnets lead.
            neutral_first = rng.random() < 0.25
            options.sort(key=lambda option: (option == ("0", "0")) != neutral_first)
            for one, two in options:
                if all(
                    pole.get((r + dr, c + dc)) != mine or mine == "0"
                    for (r, c), mine in ((first, one), (second, two))
                    for dr, dc in STEPS
                    if (r + dr, c + dc) not in (first, second)
                ):
                    pole[first], pole[second] = one, two
                    break
            else:
                break
        if len(pole) < size * size:
            continue
        # Two-letter ids, so the collection audit can compare layouts up to renaming.
        names = {
            cell: f"{chr(97 + i // 26)}{chr(97 + i % 26)}"
            for i, pair in enumerate(pairs)
            for cell in pair
        }
        counts = {
            "PlusTop": [sum(pole[r, c] == "+" for r in range(size)) for c in range(size)],
            "MinusBottom": [sum(pole[r, c] == "-" for r in range(size)) for c in range(size)],
            "PlusLeft": [sum(pole[r, c] == "+" for c in range(size)) for r in range(size)],
            "MinusRight": [sum(pole[r, c] == "-" for c in range(size)) for r in range(size)],
        }
        every = {(clue, i) for clue in counts for i in range(size)}

        def build(
            clues: set[tuple[str, int]],
            givens: set[Cell],
            pole: dict[Cell, str] = pole,
            names: dict[Cell, str] = names,
            counts: dict[str, list[int]] = counts,
        ) -> str:
            lines = _header(comment, "Family: magnets", f"Size: {size}", "Dominoes:")
            lines += [" ".join(names[r, c] for c in range(size)) for r in range(size)]
            for clue, values in counts.items():
                shown = (str(v) if (clue, i) in clues else "." for i, v in enumerate(values))
                lines += [f"{clue}:", " ".join(shown)]
            if givens:
                lines += ["Givens:"]
                lines += [
                    " ".join(pole[r, c] if (r, c) in givens else "." for c in range(size))
                    for r in range(size)
                ]
            return "\n".join(lines) + "\n"

        spare = _cells(size)
        rng.shuffle(spare)
        givens: set[Cell] = set()
        while not is_unique(build(every, givens)):
            givens.add(spare.pop())
        givens = thin(givens, partial(build, every), rng)
        floor = _clue_floor(size, open_share)
        kept = thin(every, partial(build, givens=givens), rng, keep_at_least=floor)
        return build(kept, givens)
    return None


def fresh_undead(size: int, rng: random.Random, open_share: float, comment: str = "") -> str | None:
    """A new Undead board: random mirrors and monsters, every sight count, then counts thinned.

    A fifth to a third of the cells are mirrors. The monster totals are always stated; a larger
    `open_share` lowers the floor of border clues kept, for a harder puzzle.
    """
    if size not in range(3, undead.BIGGEST + 1):
        raise ValueError(f"fresh Undead boards are 3 to {undead.BIGGEST} wide")
    for _ in range(200):
        grid = [
            [rng.choice("/\\") if rng.random() < 0.25 else "." for _ in range(size)]
            for _ in range(size)
        ]
        empty = [(r, c) for r in range(size) for c in range(size) if grid[r][c] == "."]
        if len(empty) < size * 2:
            continue
        monsters = {cell: rng.choice(undead.MONSTERS) for cell in empty}
        totals = {m: sum(v == m for v in monsters.values()) for m in undead.MONSTERS}
        shape = undead.Puzzle(grid, totals, {side: [-1] * size for side in undead.SIDES})
        counts = {
            (side, i): sum(undead.seen(monsters[cell], bent) for cell, bent in shape.trace(side, i))
            for side in undead.SIDES
            for i in range(size)
        }
        every = set(counts)

        def build(
            clues: set[tuple[str, int]],
            grid: list[list[str]] = grid,
            totals: dict[str, int] = totals,
            counts: dict[tuple[str, int], int] = counts,
        ) -> str:
            lines = _header(comment, "Family: undead", "Grid:", *(" ".join(row) for row in grid))
            lines += ["Counts:", " ".join(str(totals[m]) for m in undead.MONSTERS)]
            for side in undead.SIDES:
                shown = (str(counts[side, i]) if (side, i) in clues else "." for i in range(size))
                lines += [f"{side}:", " ".join(shown)]
            return "\n".join(lines) + "\n"

        if not is_unique(build(every)):
            continue
        floor = _clue_floor(size, open_share)
        return build(thin(every, build, rng, keep_at_least=floor))
    return None


def fresh_pattern(
    size: int, rng: random.Random, open_share: float, comment: str = ""
) -> str | None:
    """A new Pattern (nonogram): a random picture and its run clues, kept if the answer is unique.

    Each cell is filled with probability `1 - open_share`, so a higher `open_share` makes a
    sparser picture; ambiguous pictures are redrawn, a few hundred times.
    """
    if size not in range(3, pattern.LONGEST + 1):
        raise ValueError(f"fresh Pattern boards are 3 to {pattern.LONGEST} wide")
    for _ in range(400):
        cells = [[rng.random() >= open_share for _ in range(size)] for _ in range(size)]
        rows = [pattern.runs(row) for row in cells]
        columns = [pattern.runs([cells[r][c] for r in range(size)]) for c in range(size)]
        lines = _header(comment, "Family: pattern", "Rows:")
        lines += [" ".join(map(str, clue)) if clue else "0" for clue in rows]
        lines += ["Columns:"]
        lines += [" ".join(map(str, clue)) if clue else "0" for clue in columns]
        text = "\n".join(lines) + "\n"
        if is_unique(text):
            return text
    return None


def fresh_map(size: int, rng: random.Random, open_share: float, comment: str = "") -> str | None:
    """A new four-colour Map: random connected regions on a `size` x `size` board, thinned givens.

    The regions are carved like Star Battle's. A random proper four-colouring supplies the
    givens, which are removed one at a time while the answer stays unique; `open_share` is
    the share of regions to leave uncoloured, at most.
    """
    if size not in range(4, mapcolour.BIGGEST + 1):
        raise ValueError(f"fresh Map boards are 4 to {mapcolour.BIGGEST} wide")
    for _ in range(200):
        owner = _carve(size, rng, largest=max(4, size))
        ids = [f"{chr(97 + i % 26)}{i // 26 or ''}" for i in range(max(owner.values()) + 1)]
        grid = [[ids[owner[r, c]] for c in range(size)] for r in range(size)]
        shape = mapcolour.Puzzle(grid, {})
        touching: dict[str, set[str]] = {region: set() for region in shape.regions}
        for a, b in shape.borders:
            touching[a].add(b)
            touching[b].add(a)
        colouring: dict[str, str] = {}
        for region in rng.sample(shape.regions, len(shape.regions)):
            free = [
                c for c in mapcolour.COLOURS if all(colouring.get(n) != c for n in touching[region])
            ]
            if not free:
                break
            colouring[region] = rng.choice(free)
        else:

            def build(
                kept: set[str], grid: list[list[str]] = grid, colouring: dict[str, str] = colouring
            ) -> str:
                lines = _header(comment, "Family: map", "Regions:")
                lines += [" ".join(row) for row in grid]
                lines += ["Givens:", *(f"{region} {colouring[region]}" for region in sorted(kept))]
                return "\n".join(lines) + "\n"

            everything = set(colouring)
            if not is_unique(build(everything)):
                continue
            floor = max(3, round((1 - open_share) * len(everything)))
            kept = thin(everything, build, rng, keep_at_least=floor)
            return build(kept)
    return None


def _random_tiling(rows: int, cols: int, rng: random.Random) -> list[Pair]:
    """A random domino tiling of a `rows` x `cols` board, by randomised backtracking."""
    taken: set[Cell] = set()
    pairs: list[Pair] = []

    def fill(index: int) -> bool:
        while index < rows * cols and divmod(index, cols) in taken:
            index += 1
        if index == rows * cols:
            return True
        r, c = divmod(index, cols)
        options = [((r, c), (r, c + 1)), ((r, c), (r + 1, c))]
        rng.shuffle(options)
        for first, second in options:
            if second[0] < rows and second[1] < cols and second not in taken:
                taken.update((first, second))
                pairs.append((first, second))
                if fill(index + 1):
                    return True
                pairs.pop()
                taken.difference_update((first, second))
        return False

    fill(0)
    return pairs


def _clue_floor(size: int, open_share: float) -> int:
    """Border clues to keep: at least `1 - open_share` of the 4 * size slots (more open: harder)."""
    return max(2, round((1 - open_share) * 4 * size))


def fresh(
    family: str,
    size: int,
    rng: random.Random,
    open_share: float = 0.5,
    comment: str = "",
    tier: str = "easy",
    *,
    stars: int | None = None,
) -> str | None:
    """A new puzzle of `family`; `stars` selects the Star Battle count."""
    if stars is not None and family not in {"queens", "starbattle"}:
        raise ValueError("--stars only applies to Queens and Star Battle")
    if family in {"binairo", "tango"}:
        return fresh_binairo(size, rng, open_share, family, comment=comment)
    if family == "minesweeper":
        return fresh_minesweeper(size, rng, open_share, comment)
    if family == "akari":
        return fresh_akari(size, rng, tier, comment)
    if family == "suguru":
        return fresh_suguru(size, rng, comment=comment)
    if family == "sudoku":
        return fresh_sudoku(size, rng, open_share, comment)
    if family == "futoshiki":
        return fresh_futoshiki(size, rng, open_share, comment=comment)
    if family == "calcudoku":
        return fresh_calcudoku(size, rng, comment=comment)
    if family in {"queens", "starbattle"}:
        if family == "queens" and stars not in (None, 1):
            raise ValueError("Queens is Star Battle with Stars: 1")
        count = 1 if family == "queens" else stars if stars is not None else (2 if size >= 8 else 1)
        if count < 1 or count > size:
            raise ValueError(f"stars must be between 1 and {size}")
        return fresh_starbattle(size, rng, count, open_share or 1.0, comment=comment, tier=tier)
    if family == "tents":
        return fresh_tents(size, rng, comment=comment)
    if family == "battleships":
        return fresh_battleships(size, rng, comment=comment)
    if family == "towers":
        return fresh_towers(size, rng, open_share, comment)
    if family == "mosaic":
        return fresh_mosaic(size, rng, open_share, comment)
    if family == "dominosa":
        return fresh_dominosa(size, rng, comment)
    if family == "rectangles":
        return fresh_rectangles(size, rng, open_share, comment, tier)
    if family == "coloured-shikaku":
        return fresh_coloured_shikaku(size, rng, open_share, comment)
    if family == "square-jam":
        return fresh_square_jam(size, rng, open_share, comment)
    if family == "unique-marker":
        return fresh_unique_marker(size, rng, open_share, comment)
    if family == "magnets":
        return fresh_magnets(size, rng, open_share, comment)
    if family == "undead":
        return fresh_undead(size, rng, open_share, comment)
    if family == "pattern":
        return fresh_pattern(size, rng, open_share, comment)
    if family == "map":
        return fresh_map(size, rng, open_share, comment)
    if family == "thermometers":
        return fresh_thermometers(size, rng, open_share, comment)
    if family in {"hidato", "numbrix"}:
        return fresh_hidato(family, size, rng, open_share, comment)
    if family == "kakuro":
        return fresh_kakuro(size, rng, comment)
    if family == "kakurasu":
        return fresh_kakurasu(size, rng, comment=comment)
    if family == "rooms":
        return fresh_rooms(size, rng, tier, comment)
    if family == "bridges":
        return fresh_bridges(size, rng, open_share, comment)
    if family == "hitori":
        return fresh_hitori(size, rng, open_share, comment)
    if family == "slitherlink":
        return fresh_slitherlink(size, rng, open_share, comment)
    if family in SUDOKU_VARIANTS:
        return fresh_sudoku_variant(family, size, rng, open_share, comment)
    raise ValueError(f"no fresh builder for {family}; choose from {', '.join(FAMILIES)}")


def fresh_slitherlink(
    size: int, rng: random.Random, open_share: float = 0.5, comment: str = ""
) -> str | None:
    """A new Slitherlink: grow a hole-free polyomino, use its boundary as the loop.

    The boundary of a connected, hole-free set of cells is one closed curve whose
    lattice points all have degree two, so every edge of it is a legal loop. Each
    cell's clue counts its sides on that boundary; clues are then thinned while
    the answer stays unique. `open_share` asks for fewer clues.
    """
    if size not in slitherlink.SIZES:
        raise ValueError(
            f"fresh Slitherlink boards are {slitherlink.SIZES.start} to "
            f"{slitherlink.SIZES[-1]} square"
        )
    for _ in range(200):
        inside = _slitherlink_region(size, rng)
        if inside is None:
            continue
        loop = _slitherlink_boundary(size, inside)
        if loop is None:
            continue
        counts = {
            (row, col): sum(edge in loop for edge in _slitherlink_cell_edges(row, col))
            for row in range(size)
            for col in range(size)
        }
        cells = _cells(size)
        keep = round((1 - open_share) * size * size)
        build = partial(_slitherlink_text, size, counts, comment)
        if not is_unique(build(set(cells))):
            continue
        return build(thin(cells, build, rng, keep_at_least=keep))
    return None


def _slitherlink_region(size: int, rng: random.Random) -> set[Cell] | None:
    """A connected set of cells without holes, grown from a random seed."""
    inside = {(rng.randrange(size), rng.randrange(size))}
    wanted = rng.randint(max(4, size * size // 4), max(6, size * size * 2 // 3))
    while len(inside) < wanted:
        options = [
            (row + dr, col + dc)
            for row, col in inside
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
            if 0 <= row + dr < size and 0 <= col + dc < size and (row + dr, col + dc) not in inside
        ]
        if not options:
            break
        inside.add(rng.choice(options))
    outside = {(row, col) for row in range(size) for col in range(size) if (row, col) not in inside}
    reachable = {cell for cell in outside if cell[0] in (0, size - 1) or cell[1] in (0, size - 1)}
    queue = list(reachable)
    while queue:
        row, col = queue.pop()
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            near = (row + dr, col + dc)
            if near in outside and near not in reachable:
                reachable.add(near)
                queue.append(near)
    return inside if reachable == outside else None


def _slitherlink_cell_edges(row: int, col: int) -> tuple[str, str, str, str]:
    return (
        slitherlink.edge_name(True, row, col),
        slitherlink.edge_name(True, row + 1, col),
        slitherlink.edge_name(False, row, col),
        slitherlink.edge_name(False, row, col + 1),
    )


def _slitherlink_boundary(size: int, inside: set[Cell]) -> set[str] | None:
    """The region's boundary edges, if every lattice point meets it zero or two times."""
    loop: set[str] = set()
    for row, col in inside:
        for dr, dc, edge in (
            (-1, 0, slitherlink.edge_name(True, row, col)),
            (1, 0, slitherlink.edge_name(True, row + 1, col)),
            (0, -1, slitherlink.edge_name(False, row, col)),
            (0, 1, slitherlink.edge_name(False, row, col + 1)),
        ):
            if (row + dr, col + dc) not in inside:
                loop.add(edge)
    puzzle = slitherlink.Puzzle(tuple(tuple(None for _ in range(size)) for _ in range(size)))
    for point in puzzle.points():
        if sum(edge in loop for edge in puzzle.point_edges(point)) not in (0, 2):
            return None
    return loop or None


def _slitherlink_text(
    size: int,
    counts: dict[Cell, int],
    comment: str,
    clues: set[Cell],
) -> str:
    rows = [
        " ".join(str(counts[(row, col)]) if (row, col) in clues else "." for col in range(size))
        for row in range(size)
    ]
    return (
        "\n".join(_header(comment, "Family: slitherlink", f"Size: {size}", "Grid:", *rows)) + "\n"
    )


def fresh_hitori(
    size: int, rng: random.Random, open_share: float = 0.5, comment: str = ""
) -> str | None:
    """A new Hitori: a valid shading, a Latin grid, then shaded cells echoing a neighbour.

    The shading is an independent set whose open cells stay connected, so it is a
    legal answer by construction. A random cyclic Latin square gives every line
    distinct numbers; each shaded cell then copies an orthogonal neighbour's
    number, which is the duplicate the player has to resolve. Boards with a second
    answer are redrawn. `open_share` lowers the share of shaded cells, so a larger
    value asks for a board with fewer forced shadings.
    """
    if size not in hitori.SIZES:
        raise ValueError(
            f"fresh Hitori boards are {hitori.SIZES.start} to {hitori.SIZES[-1]} square"
        )
    share = 0.45 - 0.25 * open_share
    wanted = round(size * size * share)
    for _ in range(300):
        shading = _hitori_shading(size, rng, wanted)
        if shading is None:
            continue
        numbers = _hitori_numbers(size, shading, rng)
        text = _hitori_text(numbers, size, comment)
        if is_unique(text):
            return text
    return None


def _hitori_shading(size: int, rng: random.Random, wanted: int) -> set[Cell] | None:
    """An independent set of cells whose complement stays orthogonally connected."""
    shaded: set[Cell] = set()

    def open_cells() -> set[Cell]:
        return set(_cells(size)) - shaded

    def connected(cells: set[Cell]) -> bool:
        if not cells:
            return True
        seen = {next(iter(cells))}
        queue = list(seen)
        while queue:
            row, col = queue.pop()
            for near in ((row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)):
                if near in cells and near not in seen:
                    seen.add(near)
                    queue.append(near)
        return seen == cells

    order = _cells(size)
    rng.shuffle(order)
    for cell in order:
        if len(shaded) >= wanted:
            break
        row, col = cell
        if any((row + dr, col + dc) in shaded for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))):
            continue
        shaded.add(cell)
        if not connected(open_cells()):
            shaded.discard(cell)
    return shaded if connected(open_cells()) else None


def _hitori_numbers(size: int, shaded: set[Cell], rng: random.Random) -> list[list[int]]:
    """A Latin square, then each shaded cell copies an orthogonal neighbour's number."""
    step = next(a for a in rng.sample(range(1, size), size - 1) if _coprime(a, size))
    symbols = list(range(1, size + 1))
    rng.shuffle(symbols)
    rows = list(range(size))
    cols = list(range(size))
    rng.shuffle(rows)
    rng.shuffle(cols)
    numbers = [[symbols[(row * step + col) % size] for col in cols] for row in rows]
    for cell in sorted(shaded):
        row, col = cell
        near = [
            (row + dr, col + dc)
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
            if 0 <= row + dr < size and 0 <= col + dc < size
        ]
        source = rng.choice(near)
        numbers[row][col] = numbers[source[0]][source[1]]
    return numbers


def _coprime(first: int, second: int) -> bool:
    return math.gcd(first, second) == 1


def _hitori_text(numbers: list[list[int]], size: int, comment: str) -> str:
    rows = [" ".join(str(value) for value in row) for row in numbers]
    return "\n".join(_header(comment, "Family: hitori", f"Size: {size}", "Grid:", *rows)) + "\n"


def fresh_bridges(
    size: int, rng: random.Random, open_share: float = 0.5, comment: str = ""
) -> str | None:
    """Grow a non-crossing spanning tree of islands and derive its island numbers.

    A tree is a legal answer, but the rules also allow loops, so the board is kept
    only when the independent search finds no second connected network.
    `open_share` lowers the island density, so a larger value asks for a sparser
    board.
    """
    if not 5 <= size <= 25:
        raise ValueError("fresh Bridges boards are 5 to 25 cells wide")
    sites = [(row, col) for row in range(0, size, 2) for col in range(0, size, 2)]
    density = min(0.9, max(0.4, 0.5 + 0.4 * (1 - open_share)))
    islands = {cell: 0 for cell in sites if rng.random() < density}
    if len(islands) < 6:
        return None
    pairs = list(bridges.neighbours(islands))
    rng.shuffle(pairs)
    roots = {cell: cell for cell in islands}

    def root(cell: Cell) -> Cell:
        while roots[cell] != cell:
            cell = roots[cell]
        return cell

    network: dict[Pair, int] = {}
    for a, b in pairs:
        if root(a) == root(b) or any(bridges.crosses((a, b), pair) for pair in network):
            continue
        roots[root(a)] = root(b)
        network[(a, b)] = rng.choice((1, 2, 2))
    if len({root(cell) for cell in islands}) != 1:
        return None
    for (a, b), count in network.items():
        islands[a] += count
        islands[b] += count
    lines = _header(comment, "Family: bridges", f"Size: {size}", "Islands:")
    lines += [
        " ".join(str(islands[(row, col)]) if (row, col) in islands else "." for col in range(size))
        for row in range(size)
    ]
    text = "\n".join(lines) + "\n"
    return text if is_unique(text) else None


ROOM_LABELS = (
    "living room",
    "kitchen",
    "hall",
    "bedroom",
    "study",
    "attic",
    "cellar",
    "porch",
    "garden",
    "shed",
)
ROOM_PROPERTIES = ("window", "fireplace", "mirror", "clock", "plant", "radio")
ROOM_COLOURS = (
    "#D9EAD3",
    "#FADFB5",
    "#F4CBC3",
    "#C4DCF2",
    "#E8D5F2",
    "#FBE7C6",
    "#CFE8F0",
    "#E1D5E7",
    "#FFE6CC",
    "#D5E8D4",
)
ROOM_PEOPLE = ("Ada", "Ben", "Cleo", "Dirk", "Eva", "Finn", "Gus", "Hana", "Iris", "Jonas")


def _room_regions(size: int, rng: random.Random, wanted: int) -> tuple[list[set[Cell]], int, int]:
    """Carve a random plan of `wanted` connected rooms on a three-row grid."""
    cols = max(3, -(-wanted // 3))
    while cols * 3 < wanted + 2:  # leave plan cells for people to share a room
        cols += 1
    regions: list[set[Cell]] = [{(row, col)} for row in range(3) for col in range(cols)]

    def neighbours(index: int) -> list[int]:
        touching = set()
        for row, col in regions[index]:
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for other, cells in enumerate(regions):
                    if other != index and (row + dr, col + dc) in cells:
                        touching.add(other)
        return sorted(touching)

    while len(regions) > wanted:
        index = rng.randrange(len(regions))
        options = [
            other
            for other in neighbours(index)
            if len(regions[index]) + len(regions[other]) <= min(4, size)
        ]
        if not options:
            continue
        other = rng.choice(options)
        merged = regions[index] | regions[other]
        regions[min(index, other)] = merged
        del regions[max(index, other)]
    return regions, 3, cols


def fresh_rooms(
    size: int, rng: random.Random, tier: str = "medium", comment: str = ""
) -> str | None:
    """A new rooms puzzle: a random plan, a random placement, and the clues true of it.

    Clues are offered strongest first for an easy puzzle and weakest first for a
    hard one, and every clue uniqueness does not need is dropped again. Each seed
    carves its own plan, so two puzzles never share a board.
    """
    if not 3 <= size <= len(ROOM_PEOPLE):
        raise ValueError(f"fresh rooms puzzles hold 3 to {len(ROOM_PEOPLE)} people")
    people = ROOM_PEOPLE[:size]
    regions, rows, cols = _room_regions(size, rng, size + 2)
    keys = [chr(ord("a") + index) for index in range(len(regions))]
    labels = list(ROOM_LABELS)
    colours = list(ROOM_COLOURS)
    rng.shuffle(regions)
    rng.shuffle(labels)
    rng.shuffle(colours)
    room_cells = {key: sorted(cells) for key, cells in zip(keys, regions, strict=True)}
    capacities = {key: min(len(cells), size) for key, cells in room_cells.items()}
    plan = [
        [
            next(key for key, cells in room_cells.items() if (row, col) in cells)
            for col in range(cols)
        ]
        for row in range(rows)
    ]

    free = dict(capacities)
    where: dict[str, str] = {}
    for person in rng.sample(people, len(people)):
        room = rng.choice([key for key in keys if free[key]])
        where[person] = room
        free[room] -= 1

    tags: dict[str, tuple[str, ...]] = {}
    for name in rng.sample(ROOM_PROPERTIES, 2):
        members = tuple(sorted(rng.sample(keys, rng.randint(1, min(3, len(keys) - 1)))))
        if members not in tags.values():
            tags[name] = members

    puzzle = rooms.Puzzle(
        tuple(
            rooms.Room(key, labels[index], capacities[key], colours[index], tuple(room_cells[key]))
            for index, key in enumerate(keys)
        ),
        tuple(tuple(row) for row in plan),
        tags,
        people,
        (),
        {},
        {},
        "en",
    )

    def rooms_in(area: str) -> tuple[str, ...]:
        return tags.get(area, (area,))

    candidates = rooms.candidate_clues(puzzle, where)
    if tier == "easy":
        candidates.sort(key=lambda item: item[0])
    elif tier == "hard":
        candidates.sort(key=lambda item: -item[0])
    else:
        rng.shuffle(candidates)
    order = list(dict.fromkeys(line for _, line in candidates))

    def build(kept: set[str]) -> str:
        lines = _header(comment, "Family: rooms", "Language: en", "Plan:")
        lines += [" ".join(row) for row in plan]
        lines += ["Rooms:"]
        lines += [
            f"{key}: {capacities[key]} {colours[index]} {labels[index]}"
            for index, key in enumerate(keys)
        ]
        if tags:
            lines += ["Tags:", *(f"{name}: {' '.join(members)}" for name, members in tags.items())]
        lines += ["People:", *people, "Clues:", *sorted(kept, key=order.index)]
        return "\n".join(lines) + "\n"

    kept: set[str] = set()
    for line in order:
        kept.add(line)
        if is_unique(build(kept)):
            break
    else:
        return None
    return build(thin(kept, build, rng))
