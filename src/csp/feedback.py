"""Auto-mark and Warnings metadata for the browser player.

The player never learns a puzzle family. Every rule here is a family-agnostic
primitive over cell ids, palette items and targets, and the shared TypeScript
evaluates it against what the player has entered:

* `count`      how many of some items sit in a set of cells, against a target,
* `sum`        a weighted sum or product over cells, against a target,
* `visibility` how many pieces are visible along a line, against a clue,
* `runs`       the run lengths of the filled cells of a line, against a clue,
* `sight`      how many pieces are seen along a path, against a border clue,
* `parity`     one cell's parity, against a clue,
* `arrow`      a bulb cell equal to the sum of its tail,
* `link`       two cells being consecutive or one double the other,
* `order`      pieces filling a path from its start, in order,
* `sequence`   consecutive numbers touching each other,
* `repeat`     the same number twice in a line,
* `adjacent`   equal pieces side by side,
* `pairs`      each domino pair used once,
* `lines`      two lines being identical once complete,
* `once`       one piece per row or column,
* `distinct`   neighbouring regions holding different colours,
* `area`       the cells of one rectangle, and its shape,
* `total`      how many of each item the whole board holds.

Nothing in this module reads the solution, runs the solver or searches for a
completion: a rule only ever compares what is on the board now with a clue the
player can see. Rules may carry `meter` (show the current total while Auto-mark
is on) and `warn` (state a specific reason while Warnings is on); a scope whose
cells are not all filled is never reported as wrong unless the rule is a
monotone count that has already passed its target.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from .puzzlefile import language_of

type Cell = tuple[int, int]

WORDS = {
    "en": {
        "row": "Row",
        "column": "Column",
        "region": "Region",
        "wall": "Wall",
        "total": "Total",
        "thermometer": "Thermometer",
        "sight": "Sight",
        "line": "Line",
        "even": "even",
        "odd": "odd",
        "arrow": "Arrow",
        "cage": "Cage",
        "sandwich": "Sandwich",
        "skyscrapers": "Skyscrapers",
        "consecutive": "Consecutive",
        "ratio": "Double",
        "equal": "Equal",
        "different": "Different",
    },
    "nl": {
        "row": "Rij",
        "column": "Kolom",
        "region": "Regio",
        "wall": "Muur",
        "total": "Totaal",
        "thermometer": "Thermometer",
        "sight": "Zicht",
        "line": "Lijn",
        "even": "even",
        "odd": "oneven",
        "arrow": "Pijl",
        "cage": "Kooi",
        "sandwich": "Sandwich",
        "skyscrapers": "Wolkenkrabbers",
        "consecutive": "Opeenvolgend",
        "ratio": "Dubbel",
        "equal": "Gelijk",
        "different": "Verschillend",
    },
}


@dataclass(frozen=True)
class Feedback:
    """The feedback block of one bundle: what Auto-mark shows and Warnings says."""

    rules: tuple[dict[str, Any], ...] = ()
    strikes: tuple[dict[str, Any], ...] = ()
    palette_omit_used: bool = False

    def to_json(self) -> dict[str, Any]:
        out: dict[str, Any] = {"rules": list(self.rules)}
        if self.strikes:
            out["strikes"] = list(self.strikes)
        if self.palette_omit_used:
            out["paletteOmitUsed"] = True
        return out


def name(cell: Cell) -> str:
    return f"r{cell[0] + 1}c{cell[1] + 1}"


def names(cells: Iterable[Cell]) -> list[str]:
    return [name(cell) for cell in cells]


def words(text: str) -> dict[str, str]:
    return WORDS[language_of(text)]


def row_cells(size: int, row: int) -> list[Cell]:
    return [(row, col) for col in range(size)]


def column_cells(size: int, column: int) -> list[Cell]:
    return [(row, column) for row in range(size)]


def line_label(say: dict[str, str], side: str, index: int) -> str:
    """`Row 3` or `Column 3` for a line clue; `side` is a family's own word."""
    word = say[side] if side in say else side.capitalize()
    return f"{word} {index + 1}"


def count(
    label: str,
    cells: Iterable[Cell | str],
    allowed: Sequence[int],
    *,
    target: int | None = None,
    items: Sequence[str] | None = None,
    meter: bool = False,
    warn: bool = True,
    at: Cell | str | None = None,
    mark: bool = False,
    over_only: bool = False,
) -> dict[str, Any]:
    """A count of `items` in `cells` whose total must be one of `allowed`."""
    rule: dict[str, Any] = {
        "kind": "count",
        "cells": [cell if isinstance(cell, str) else name(cell) for cell in cells],
        "allowed": list(allowed),
        "label": label,
    }
    if items:
        rule["items"] = list(items)
    if meter:
        rule["meter"] = True
        rule["target"] = max(allowed) if target is None else target
    if not warn:
        rule["warn"] = False
    if at is not None:
        rule["at"] = at if isinstance(at, str) else name(at)
    if mark:
        rule["mark"] = True
    if over_only:
        rule["overOnly"] = True
    return rule


def total(
    label: str,
    cells: Iterable[Cell | str],
    target: int,
    *,
    weights: Sequence[float] | None = None,
    op: str = "sum",
    meter: bool = True,
    warn: bool = True,
    at: Cell | str | None = None,
    unique: bool = False,
    bulb: bool = False,
) -> dict[str, Any]:
    """A sum or product over `cells` that must equal `target`."""
    rule: dict[str, Any] = {
        "kind": "sum",
        "cells": [cell if isinstance(cell, str) else name(cell) for cell in cells],
        "target": target,
        "op": op,
        "label": label,
    }
    if weights is not None:
        rule["weights"] = list(weights)
    if meter:
        rule["meter"] = True
    if not warn:
        rule["warn"] = False
    if at is not None:
        rule["at"] = at if isinstance(at, str) else name(at)
    if unique:
        rule["unique"] = True
    if bulb:
        rule["bulb"] = True
    return rule


def plain(kind: str, label: str, **fields: Any) -> dict[str, Any]:
    """Any other rule: the shared player knows every kind in this module."""
    return {"kind": kind, "label": label, **fields}


def _akari(text: str) -> list[dict[str, Any]]:
    from . import akari

    puzzle = akari.parse(text)
    say = words(text)
    rules = []
    for row in range(puzzle.size):
        for col in range(puzzle.size):
            value = puzzle.board[row][col]
            if not value.isdigit():
                continue
            around = [
                (row + dr, col + dc)
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1))
                if 0 <= row + dr < puzzle.size
                and 0 <= col + dc < puzzle.size
                and puzzle.board[row + dr][col + dc] == "."
            ]
            rules.append(
                count(
                    f"{say['wall']} {name((row, col))}",
                    around,
                    [int(value)],
                    items=["bulb"],
                    meter=True,
                    at=(row, col),
                )
            )
    return rules


def _battleships(text: str) -> list[dict[str, Any]]:
    from . import battleships

    puzzle = battleships.parse(text)
    rules = []
    for row, target in enumerate(puzzle.row_counts):
        rules.append(
            count(
                line_label(words(text), "row", row),
                row_cells(puzzle.size, row),
                [target],
                items=["ship"],
                meter=True,
                at=(row, puzzle.size - 1),
            )
        )
    for column, target in enumerate(puzzle.column_counts):
        rules.append(
            count(
                line_label(words(text), "column", column),
                column_cells(puzzle.size, column),
                [target],
                items=["ship"],
                meter=True,
                at=(puzzle.size - 1, column),
            )
        )
    return rules


def _lines(size: int) -> list[tuple[str, list[Cell]]]:
    """Every row and column of a square board with its kind and index."""
    return [("row", row_cells(size, index)) for index in range(size)] + [
        ("column", column_cells(size, index)) for index in range(size)
    ]


def _binairo(text: str) -> list[dict[str, Any]]:
    from . import binairo

    puzzle = binairo.parse(text)
    say = words(text)
    half = puzzle.size // 2
    rules: list[dict[str, Any]] = []
    for kind, cells in _lines(puzzle.size):
        index = cells[0][1] if kind == "row" else cells[0][0]
        label = line_label(say, kind, index)
        # The line holds as many of each symbol; unfinished lines are progress only.
        rules.append(count(label, cells, [half], items=["1"], meter=True))
        for start in range(len(cells) - 2):
            rules.append(count(label, cells[start : start + 3], [1, 2], items=["1"]))
    # Two finished lines may never read the same. Rows and columns are compared
    # within their own kind: a row never has to differ from a column.
    for kind in ("row", "column"):
        rules.append(
            plain(
                "lines",
                say["line"],
                lines=[
                    {"label": line_label(say, line_kind, index), "cells": names(cells)}
                    for line_kind, cells in _lines(puzzle.size)
                    for index in [cells[0][1] if line_kind == "row" else cells[0][0]]
                    if line_kind == kind
                ],
            )
        )
    for sign in puzzle.signs:
        rules.append(
            plain(
                "inequality",
                say[sign.kind],
                pairs=[{"first": name(sign.first), "second": name(sign.second), "kind": sign.kind}],
            )
        )
    return rules


def _calcudoku(text: str) -> list[dict[str, Any]]:
    from . import calcudoku

    puzzle = calcudoku.parse(text)
    say = words(text)
    rules = []
    for cage in puzzle.cages:
        label = f"{say['cage']} {cage.label}"
        first = cage.cells[0]
        if cage.operator == "+":
            rules.append(total(label, cage.cells, cage.target, op="sum", at=first))
        elif cage.operator == "x":
            rules.append(total(label, cage.cells, cage.target, op="product", at=first))
        else:
            # Subtraction and division are not monotone: report only a finished cage.
            rules.append(
                plain(
                    "cage",
                    label,
                    cells=names(cage.cells),
                    target=cage.target,
                    op=cage.operator or "exact",
                    at=name(first),
                )
            )
    return rules


def _dominosa(text: str) -> list[dict[str, Any]]:
    from . import dominosa

    puzzle = dominosa.parse(text)
    say = words(text)
    groups = []
    for pair in puzzle.edges():
        first, second = pair
        halves = ["left", "right"] if first[0] == second[0] else ["top", "bottom"]
        low, high = puzzle.kind_of(pair)
        groups.append({"cells": names(pair), "halves": halves, "pair": f"{low}-{high}"})
    return [
        plain(
            "pairs",
            say["total"],
            groups=groups,
            total=len({group["pair"] for group in groups}),
            meter=True,
        )
    ]


def _futoshiki(text: str) -> list[dict[str, Any]]:
    from . import futoshiki

    puzzle = futoshiki.parse(text)
    pairs = [
        {"first": name(sign.smaller), "second": name(sign.larger), "kind": "lt"}
        for sign in puzzle.signs
    ]
    if not pairs:
        return []
    return [
        plain("inequality", "Inequality", pairs=pairs),
    ]


def futoshiki_strikes(text: str) -> list[dict[str, Any]]:
    from . import futoshiki

    puzzle = futoshiki.parse(text)
    pairs = [
        {"first": name(sign.smaller), "second": name(sign.larger), "kind": "lt"}
        for sign in puzzle.signs
    ]
    return [{"kind": "inequality", "pairs": pairs}] if pairs else []


def _hidato(text: str) -> list[dict[str, Any]]:
    from . import hidato

    puzzle = hidato.parse(text)
    say = words(text)
    return [
        plain(
            "sequence",
            say["consecutive"],
            adjacency="king" if puzzle.diagonal else "neighbors4",
        )
    ]

    return rules


def _hitori(text: str) -> list[dict[str, Any]]:
    from . import hitori

    puzzle = hitori.parse(text)
    say = words(text)
    size = puzzle.size
    rules: list[dict[str, Any]] = []
    # The same number twice, both showing, breaks the line.
    for row in range(size):
        rules.append(
            plain(
                "repeat",
                line_label(say, "row", row),
                lines=[names([(row, col) for col in range(size)])],
                items=["shaded"],
            )
        )
    for col in range(size):
        rules.append(
            plain(
                "repeat",
                line_label(say, "column", col),
                lines=[names([(row, col) for row in range(size)])],
                items=["shaded"],
            )
        )
    # Two shaded cells may not touch.
    touching = [((row, col), (row, col + 1)) for row in range(size) for col in range(size - 1)] + [
        ((row, col), (row + 1, col)) for row in range(size - 1) for col in range(size)
    ]
    if touching:
        rules.append(
            plain(
                "adjacent",
                say["region"],
                pairs=[[name(first), name(second)] for first, second in touching],
                items=["shaded"],
                mark=True,
            )
        )
    return rules


def hitori_values(text: str) -> dict[str, str]:
    from . import hitori

    puzzle = hitori.parse(text)
    return {
        name((row, col)): str(puzzle.numbers[row][col])
        for row in range(puzzle.size)
        for col in range(puzzle.size)
    }


def _kakurasu(text: str) -> list[dict[str, Any]]:
    from . import kakurasu

    puzzle = kakurasu.parse(text)
    say = words(text)
    rules = []
    for row, target in enumerate(puzzle.row_sums):
        rules.append(
            total(
                line_label(say, "row", row),
                row_cells(puzzle.size, row),
                target,
                weights=list(range(1, puzzle.size + 1)),
                at=(row, puzzle.size - 1),
            )
        )
    for column, target in enumerate(puzzle.column_sums):
        rules.append(
            total(
                line_label(say, "column", column),
                column_cells(puzzle.size, column),
                target,
                weights=list(range(1, puzzle.size + 1)),
                at=(puzzle.size - 1, column),
            )
        )
    return rules


def _kakuro(text: str) -> list[dict[str, Any]]:
    from . import kakuro

    puzzle = kakuro.parse(text)
    rules = []
    for run in puzzle.runs:
        direction = "↓" if run.direction == "down" else "→"
        rules.append(
            total(
                f"{run.total} {direction} {name(run.clue)}",
                run.cells,
                run.total,
                unique=True,
                at=run.clue,
            )
        )
    return rules


def _magnets(text: str) -> list[dict[str, Any]]:
    from . import magnets

    puzzle = magnets.parse(text)
    say = words(text)
    rules = []
    for clue, index, total_count in puzzle.clue_lines:
        kind = "column" if clue in ("PlusTop", "MinusBottom") else "row"
        pole = "+" if magnets.polarity(clue) == "+" else "-"
        rules.append(
            count(
                f"{line_label(say, kind, index)} {pole}",
                puzzle.line_cells(clue, index),
                [total_count],
                items=["plus"] if pole == "+" else ["minus"],
                meter=True,
            )
        )
    touching = puzzle.foreign_neighbours()
    if touching:
        rules.append(
            plain(
                "adjacent",
                say["region"],
                pairs=[[name(first), name(second)] for first, second in touching],
                items=["plus", "minus"],
                mark=True,
            )
        )
    return rules


def _map(text: str) -> list[dict[str, Any]]:
    from . import mapcolour

    puzzle = mapcolour.parse(text)
    pairs = [
        [(row, col), (row2, col2)]
        for row in range(puzzle.rows)
        for col in range(puzzle.cols)
        for row2, col2 in ((row, col + 1), (row + 1, col))
        if row2 < puzzle.rows
        and col2 < puzzle.cols
        and puzzle.grid[row][col] != puzzle.grid[row2][col2]
    ]
    if not pairs:
        return []
    return [
        plain(
            "distinct",
            words(text)["region"],
            pairs=[[name(first), name(second)] for first, second in pairs],
            mark=True,
        )
    ]


def _minesweeper(text: str) -> list[dict[str, Any]]:
    from . import minesweeper

    puzzle = minesweeper.parse(text)
    say = words(text)
    rules = []
    for row in range(puzzle.size):
        for col in range(puzzle.size):
            clue = puzzle.clues[row][col]
            if clue is None:
                continue
            rules.append(
                count(
                    name((row, col)),
                    puzzle.neighbors((row, col)),
                    [clue],
                    items=["mine"],
                    meter=True,
                    at=(row, col),
                )
            )
    if puzzle.total_mines is not None:
        rules.append(
            count(
                say["total"],
                [(row, col) for row in range(puzzle.size) for col in range(puzzle.size)],
                [puzzle.total_mines],
                items=["mine"],
                meter=False,
            )
        )
    return rules


def _mosaic(text: str) -> list[dict[str, Any]]:
    from . import mosaic

    puzzle = mosaic.parse(text)
    rules = []
    for row, col in puzzle.numbered:
        clue = puzzle.clues[row][col]
        if clue is None:
            continue
        rules.append(
            count(
                name((row, col)),
                puzzle.window((row, col)),
                [clue],
                items=["black"],
                meter=True,
                at=(row, col),
            )
        )
    return rules


def _pattern(text: str) -> list[dict[str, Any]]:
    from . import pattern

    puzzle = pattern.parse(text)
    say = words(text)
    rules = []
    for index, runs in enumerate(puzzle.row_clues):
        rules.append(
            plain(
                "runs",
                line_label(say, "row", index),
                cells=names([(index, col) for col in range(puzzle.cols)]),
                runs=list(runs),
                at=name((index, puzzle.cols - 1)),
            )
        )
    for index, runs in enumerate(puzzle.column_clues):
        rules.append(
            plain(
                "runs",
                line_label(say, "column", index),
                cells=names([(row, index) for row in range(puzzle.rows)]),
                runs=list(runs),
                at=name((puzzle.rows - 1, index)),
            )
        )
    return rules


def _rectangles(text: str) -> list[dict[str, Any]]:
    from . import rectangles

    puzzle = rectangles.parse(text)
    every = names([(row, col) for row in range(puzzle.rows) for col in range(puzzle.cols)])
    rules = []
    for cell in puzzle.numbered:
        area = puzzle.clues[cell[0]][cell[1]]
        rules.append(
            plain(
                "area",
                f"{area} {name(cell)}",
                cells=every,
                item=name(cell),
                target=area,
                meter=True,
                at=name(cell),
            )
        )
    return rules


def _slitherlink(text: str) -> list[dict[str, Any]]:
    from . import slitherlink

    puzzle = slitherlink.parse(text)
    rules = []
    for cell, clue in puzzle.numbered():
        rules.append(
            count(
                name(cell),
                puzzle.cell_edges(cell),
                [clue],
                items=["1"],
                meter=True,
                at=name(cell),
            )
        )
    # Every lattice point meets the loop zero or two times; more than two is
    # already a conflict, while a single edge is still a line being drawn.
    for row in range(puzzle.size + 1):
        for col in range(puzzle.size + 1):
            rules.append(
                count(
                    name((row, col)),
                    puzzle.point_edges((row, col)),
                    [0, 2],
                    items=["1"],
                    over_only=True,
                )
            )
    return rules


def _starbattle(text: str) -> list[dict[str, Any]]:
    from . import starbattle

    puzzle = starbattle.parse(text)
    say = words(text)
    rules = []
    for row in range(puzzle.size):
        rules.append(
            count(
                line_label(say, "row", row),
                row_cells(puzzle.size, row),
                [puzzle.stars],
                items=[puzzle.icon],
                meter=True,
                at=(row, puzzle.size - 1),
            )
        )
    for column in range(puzzle.size):
        rules.append(
            count(
                line_label(say, "column", column),
                column_cells(puzzle.size, column),
                [puzzle.stars],
                items=[puzzle.icon],
                meter=True,
                at=(puzzle.size - 1, column),
            )
        )
    for region, cells in sorted(puzzle.areas.cells_by_region.items()):
        rules.append(
            count(
                f"{say['region']} {region}", cells, [puzzle.stars], items=[puzzle.icon], meter=True
            )
        )
    # Pieces may not touch, not even diagonally: a direct conflict in the pieces
    # themselves, distinct from the crosses Auto-mark draws.
    touching = [
        ((row, col), (row2, col2))
        for row in range(puzzle.size)
        for col in range(puzzle.size)
        for row2 in range(max(0, row - 1), min(puzzle.size, row + 2))
        for col2 in range(max(0, col - 1), min(puzzle.size, col + 2))
        if (row2, col2) > (row, col)
    ]
    if touching:
        rules.append(
            plain(
                "adjacent",
                say["region"],
                pairs=[[name(first), name(second)] for first, second in touching],
                items=[puzzle.icon],
            )
        )
    return rules


def _sudoku(text: str) -> list[dict[str, Any]]:
    from . import sudoku

    puzzle = sudoku.parse(text)
    say = words(text)
    rules: list[dict[str, Any]] = []
    for clue in puzzle.rules:
        cells = names(clue.cells)
        at = name(clue.cells[0])
        if clue.kind == "parity":
            rules.append(
                plain(
                    "parity",
                    f"{say['even'] if clue.clue == 0 else say['odd']} {at}",
                    cells=cells,
                    parity="odd" if clue.clue else "even",
                    at=at,
                )
            )
        elif clue.kind == "arrow":
            rules.append(plain("arrow", f"{say['arrow']} {at}", cells=cells, at=at))
        elif clue.kind == "killer":
            rules.append(
                total(
                    f"{say['cage']} {clue.clue}",
                    clue.cells,
                    clue.clue,
                    unique=True,
                    meter=False,
                    at=at,
                )
            )
        elif clue.kind == "sandwich":
            rules.append(
                plain(
                    "sandwich",
                    f"{say['sandwich']} {clue.clue}",
                    cells=cells,
                    target=clue.clue,
                    size=clue.size,
                    at=at,
                )
            )
        else:
            rules.append(
                plain(
                    "visibility",
                    f"{say['skyscrapers']} {clue.clue}",
                    cells=cells,
                    target=clue.clue,
                    at=at,
                )
            )
    pairs = [
        {
            "first": name(link.first),
            "second": name(link.second),
            "kind": {
                "white": "consecutive",
                "consecutive": "consecutive",
                "black": "ratio",
                "less": "lt",
            }[link.kind],
        }
        for link in puzzle.links
    ]
    if pairs:
        rules.append(plain("inequality", say["consecutive"], pairs=pairs))
    return rules


def _tents(text: str) -> list[dict[str, Any]]:
    from . import tents

    puzzle = tents.parse(text)
    say = words(text)
    rules = []
    for row, target in enumerate(puzzle.row_counts):
        rules.append(
            count(
                line_label(say, "row", row),
                row_cells(puzzle.size, row),
                [target],
                items=["tent"],
                meter=True,
                at=(row, puzzle.size - 1),
            )
        )
    for column, target in enumerate(puzzle.column_counts):
        rules.append(
            count(
                line_label(say, "column", column),
                column_cells(puzzle.size, column),
                [target],
                items=["tent"],
                meter=True,
                at=(puzzle.size - 1, column),
            )
        )
    touching = [
        ((row, col), (row2, col2))
        for row in range(puzzle.size)
        for col in range(puzzle.size)
        for row2 in range(max(0, row - 1), min(puzzle.size, row + 2))
        for col2 in range(max(0, col - 1), min(puzzle.size, col + 2))
        if (row2, col2) > (row, col)
    ]
    if touching:
        rules.append(
            plain(
                "adjacent",
                say["region"],
                pairs=[[name(first), name(second)] for first, second in touching],
                items=["tent"],
                mark=True,
            )
        )
    return rules


def _thermometers(text: str) -> list[dict[str, Any]]:
    from . import thermometers

    puzzle = thermometers.parse(text)
    say = words(text)
    return [
        plain(
            "order",
            f"{say['thermometer']} {index + 1}",
            cells=names(path),
            at=name(path[0]),
        )
        for index, path in enumerate(puzzle.paths)
    ]


def _towers(text: str) -> list[dict[str, Any]]:
    from . import towers

    puzzle = towers.parse(text)
    say = words(text)
    return [
        plain(
            "visibility",
            f"{say['skyscrapers']} {clue.side.lower()} {clue.index + 1}",
            cells=names(clue.cells),
            target=clue.count,
            at=name(clue.cells[-1]),
        )
        for clue in puzzle.lines
    ]


UNDEAD_ITEMS = (
    ("G", "ghost", "Ghosts"),
    ("V", "vampire", "Vampires"),
    ("Z", "zombie", "Zombies"),
)


def _undead(text: str) -> list[dict[str, Any]]:
    from . import undead

    puzzle = undead.parse(text)
    say = words(text)
    rules = [
        plain(
            "sight",
            f"{say['sight']} {sight.side.lower()} {sight.index + 1}",
            path=[[name(cell), flipped] for cell, flipped in sight.path],
            target=sight.count,
            seen={
                "always": ["zombie"],
                "direct": ["vampire"],
                "reflected": ["ghost"],
            },
            at=name(sight.path[0][0]) if sight.path else None,
        )
        for sight in puzzle.sights
    ]
    for key, item, label in UNDEAD_ITEMS:
        target = puzzle.totals.get(key)
        if target is not None:
            rules.append(
                plain("total", label, items=[item], target=target, meter=True, whenFull=True)
            )
    return rules


def _bridges(text: str) -> list[dict[str, Any]]:
    from . import bridges

    puzzle = bridges.parse(text)
    rules = []
    for cell, target in puzzle.islands.items():
        edges = [bridges.pair_name(pair) for pair in puzzle.pairs if cell in pair]
        if not edges:
            continue
        rules.append(
            total(
                bridges.cell_name(cell),
                edges,
                target,
                meter=True,
                warn=False,
                at=bridges.cell_name(cell),
            )
        )
    return rules


BUILDERS = {
    "akari": _akari,
    "battleships": _battleships,
    "binairo": _binairo,
    "bridges": _bridges,
    "calcudoku": _calcudoku,
    "dominosa": _dominosa,
    "futoshiki": _futoshiki,
    "hidato": _hidato,
    "hitori": _hitori,
    "kakurasu": _kakurasu,
    "kakuro": _kakuro,
    "magnets": _magnets,
    "map": _map,
    "minesweeper": _minesweeper,
    "mosaic": _mosaic,
    "pattern": _pattern,
    "rectangles": _rectangles,
    "slitherlink": _slitherlink,
    "starbattle": _starbattle,
    "sudoku": _sudoku,
    "tents": _tents,
    "thermometers": _thermometers,
    "towers": _towers,
    "undead": _undead,
}

STRIKES = {
    "futoshiki": futoshiki_strikes,
}

VALUES = {
    "hitori": hitori_values,
}

# A family whose palette holds one of each value hides the values already on the
# board. That is a layout rule of the palette, not feedback: it does not wait for
# Auto-mark to be switched on.
OMIT_USED = frozenset({"hidato"})


def rules(kind: str, text: str) -> list[dict[str, Any]]:
    """Every feedback rule of one puzzle, in the vocabulary above."""
    builder = BUILDERS.get(kind)
    return builder(text) if builder else []


def strikes(kind: str, text: str) -> list[dict[str, Any]]:
    """Candidate strikes: values a placed neighbour already rules out."""
    builder = STRIKES.get(kind)
    return builder(text) if builder else []


def values(kind: str, text: str) -> dict[str, str]:
    """Numbers printed on the board that are not palette items (Hitori's grid)."""
    builder = VALUES.get(kind)
    return builder(text) if builder else {}


def omit_used(kind: str) -> bool:
    return kind in OMIT_USED
