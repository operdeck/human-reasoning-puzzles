import pytest

from csp import bruteforce, coloured_shikaku
from csp.cli import load
from csp.core import Solver

PUZZLE = """Family: coloured-shikaku
Clues:
2 . 2
. ? .
Givens:
r1c1 red
r1c3 blue
r2c1 green
"""

LINKED = """Family: coloured-shikaku
Clues:
?:A . 2 .
2 . . ?:A
Givens:
r1c1 red
r1c4 green
r2c2 blue
"""


def test_unknown_area_and_off_marker_colour_given():
    expected = {"r1c1": "r1c1:r1c2/red", "r1c3": "r1c3:r2c3/blue", "r2c2": "r2c1:r2c2/green"}
    (answer,) = bruteforce.solutions(PUZZLE)
    assert answer == expected
    assert Solver(load(PUZZLE, "coloured-shikaku").model).solve().assignment == answer


def test_repeated_letter_equates_separate_non_touching_rectangles():
    (answer,) = bruteforce.solutions(LINKED)
    assert answer["r1c1"] == "r1c1:r1c2/red"
    assert answer["r2c4"] == "r2c3:r2c4/red"
    assert Solver(load(LINKED, "coloured-shikaku").model).solve().assignment == answer
    assert len(bruteforce.solutions(LINKED.replace("?:A\nGivens:", "?\nGivens:"))) == 2


def test_same_colour_is_forbidden_across_a_shared_side():
    text = PUZZLE.replace("r2c1 green", "r2c1 red") + "r1c2 red\n"
    assert bruteforce.solutions(text) == []
    assert not Solver(load(text, "coloured-shikaku").model).solve().solved


@pytest.mark.parametrize(
    "old,new,error",
    [
        ("2 . 2", "0:A . 2", "bad marker"),
        ("2 . 2", "7:A . 2", "exceeds the board"),
        ("r1c1 red", "r3c1 red", "bad given"),
        ("r1c1 red", "r1c1 cyan", "bad given"),
        ("r1c1 red", "r1c1 red\nr1c1 blue", "given twice"),
    ],
)
def test_rejects_bad_markers_and_colour_givens(old, new, error):
    with pytest.raises(ValueError, match=error):
        coloured_shikaku.parse(PUZZLE.replace(old, new, 1))
