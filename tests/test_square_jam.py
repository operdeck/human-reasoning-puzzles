import pytest

from csp import bruteforce, square_jam
from csp.cli import load
from csp.core import Solver

PUZZLE = """Family: square-jam
Grid:
O . . .
. . O .
. . . .
O . . .
Givens:
r1c2 yellow
r2c1 blue
r3c3 green
"""


def solve(text):
    return Solver(load(text, "square-jam").model).solve()


def test_engine_finds_the_only_square_cover():
    (answer,) = bruteforce.solutions(PUZZLE)
    assert solve(PUZZLE).assignment == answer
    colours = square_jam.cell_assignment(answer)
    assert len(colours) == 16
    assert colours["r1c1"] == colours["r2c3"] == colours["r4c1"]


def test_letters_carry_the_colour_between_squares():
    unlettered = PUZZLE.replace("O . . .\n. . O .", ". . . .\n. . . .", 1)
    assert len(bruteforce.solutions(unlettered)) == 2


def test_four_squares_may_not_share_a_corner():
    text = """Family: square-jam
Grid:
. . . .
. . . .
. . . .
. . . .
Givens:
r2c2 red
r2c3 blue
r3c2 green
r3c3 yellow
"""
    assert bruteforce.solutions(text) == []
    with pytest.raises(ValueError, match="four squares must meet at the corner of r2c2"):
        solve(text)


def test_same_coloured_squares_may_not_share_a_side():
    # r1c1 and r1c2 are red, so one square covers both, but it would hold blue r2c2.
    text = PUZZLE.replace("r1c2 yellow", "r1c1 red\nr1c2 red").replace("r2c1 blue", "r2c2 blue")
    assert bruteforce.solutions(text) == []
    assert not solve(text).solved


@pytest.mark.parametrize(
    "old,new,error",
    [
        ("O . . .\n. .", "o . . .\n. .", "bad cell"),
        ("r1c2 yellow", "r5c2 yellow", "bad given"),
        ("r1c2 yellow", "r1c2 cyan", "bad given"),
        ("r1c2 yellow", "r1c2 yellow\nr1c2 red", "given twice"),
        ("O . . .\n. .", "O . .\n. .", "row 2 must have 3 cells"),
    ],
)
def test_rejects_bad_cells_and_colour_givens(old, new, error):
    with pytest.raises(ValueError, match=error):
        square_jam.parse(PUZZLE.replace(old, new, 1))
