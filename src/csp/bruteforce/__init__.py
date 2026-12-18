"""Brute-force solving: plain search, kept apart from the deduction engine.

Used to check that a puzzle has exactly one solution, and as an independent
answer to test the engine against. Each module reads the puzzle with the
same file reader and tests the same rule definitions as the engine does
(Calcudoku cage arithmetic, Murdoku clue conditions), but searches on its
own: nothing here imports from `csp.core`, so no literal, constraint or
deduction rule is involved.

Every `solutions` function returns up to `limit` solutions as dictionaries.
For Sudoku, Calcudoku, and Futoshiki they match the engine's
`Result.assignment`. Murdoku results also include each role membership as a
Boolean key such as `"Ada has role bandit"`; the engine keeps hidden role
states separate from its visible person-placement assignment.
"""

from collections.abc import Callable
from typing import Any

from ..puzzlefile import detect
from . import (
    akari,
    battleships,
    binairo,
    bridges,
    calcudoku,
    coloured_shikaku,
    dominosa,
    futoshiki,
    hidato,
    hitori,
    kakurasu,
    kakuro,
    magnets,
    mapcolour,
    minesweeper,
    mosaic,
    murdoku,
    pattern,
    rectangles,
    rooms,
    slitherlink,
    square_jam,
    starbattle,
    sudoku,
    suguru,
    tents,
    thermometers,
    towers,
    undead,
    unique_marker,
)

SOLVERS: dict[str, Callable[[str, int], list[dict[str, Any]]]] = {
    "sudoku": sudoku.solutions,
    "murdoku": murdoku.solutions,
    "queens": starbattle.solutions,
    "suguru": suguru.solutions,
    "starbattle": starbattle.solutions,
    "binairo": binairo.solutions,
    "tents": tents.solutions,
    "minesweeper": minesweeper.solutions,
    "akari": akari.solutions,
    "kakurasu": kakurasu.solutions,
    "battleships": battleships.solutions,
    "towers": towers.solutions,
    "mosaic": mosaic.solutions,
    "dominosa": dominosa.solutions,
    "rectangles": rectangles.solutions,
    "coloured-shikaku": coloured_shikaku.solutions,
    "square-jam": square_jam.solutions,
    "unique-marker": unique_marker.solutions,
    "rooms": rooms.solutions,
    "magnets": magnets.solutions,
    "undead": undead.solutions,
    "pattern": pattern.solutions,
    "map": mapcolour.solutions,
    "kakuro": kakuro.solutions,
    "hidato": hidato.solutions,
    "hitori": hitori.solutions,
    "slitherlink": slitherlink.solutions,
    "thermometers": thermometers.solutions,
    "bridges": bridges.solutions,
    "calcudoku": calcudoku.solutions,
    "futoshiki": futoshiki.solutions,
}


def solutions(text: str, kind: str | None = None, limit: int = 2) -> list[dict[str, Any]]:
    """Up to `limit` solutions; the default of 2 is enough to test uniqueness."""
    return SOLVERS[kind or detect(text)](text, limit)
