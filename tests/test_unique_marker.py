import pytest

from csp import bruteforce, unique_marker
from csp.core import Contradiction, Solver

BOARD = "Family: unique-marker\nSize: 2x2\nMarkers:\n"
BORDER = """Family: unique-marker
Size: 4x4
Markers:
r2c3-r3c3 K
r1c4 blue
r2c2 red
r3c3 red
r3c3-r3c4 K
r4c1 yellow
"""


def test_all_fixed_tetrominoes_are_generated():
    assert len(set(unique_marker.ORIENTATIONS)) == 19
    assert set(map(len, unique_marker.ORIENTATIONS)) == {4}


def test_internal_edge_marker_supplies_the_piece_colour():
    text = BOARD + "r2c2-r1c2 blue\n"
    (answer,) = bruteforce.solutions(text)
    model, _ = unique_marker.compile_puzzle(text)
    assert Solver(model).solve().assignment == answer
    assert set(answer) == {"r1c2-r2c2"}
    assert set(unique_marker.cell_assignment(answer).values()) == {"blue"}


def test_two_active_markers_cannot_share_a_piece():
    text = BOARD + "r1c2-r2c2 blue\nr2c1 A\n"
    assert not bruteforce.solutions(text)
    with pytest.raises(ValueError, match="no tetromino"):
        unique_marker.compile_puzzle(text)


def test_border_markers_are_inactive_in_the_unique_cover():
    (answer,) = bruteforce.solutions(BORDER)
    model, _ = unique_marker.compile_puzzle(BORDER)
    assert Solver(model).solve().assignment == answer
    assert answer["r2c3-r3c3"] == answer["r3c3-r3c4"] == unique_marker.INACTIVE


def test_inactive_first_letter_does_not_exempt_later_active_markers():
    text = BORDER.replace("r2c2 red", "r2c2 K").replace("r3c3 red", "r3c3 K")
    (answer,) = bruteforce.solutions(BORDER)
    alternative = answer["r3c3"].replace("/red", "/green")

    def fix_cover(second_letter):
        model, _ = unique_marker.compile_puzzle(text.replace("r3c3 K", f"r3c3 {second_letter}"))
        for marker, value in (answer | {"r3c3": alternative}).items():
            model.assign(model.literal(marker, value), "test", "fixed cover")
        return Solver(model).solve()

    assert fix_cover("J").solved
    with pytest.raises(Contradiction, match="already ruled out"):
        fix_cover("K")


def test_same_coloured_tetrominoes_cannot_share_a_side():
    text = BOARD.replace("2x2", "2x4") + "r1c1 red\nr2c4 red\n"
    assert not bruteforce.solutions(text)
    model, _ = unique_marker.compile_puzzle(text)
    assert not Solver(model).solve().solved


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (BOARD.replace("2x2", "3x3"), "divisible by 4"),
        (BOARD + "r1c1-r2c2 A\n", "side-adjacent"),
        (BOARD + "r1c3 A\n", "off the board"),
        (BOARD + "r1c1-r1c2 ?\nr1c2-r1c1 A\n", "duplicate marker"),
        (BOARD + "r1c1 purple\n", "invalid marker clue"),
    ],
)
def test_invalid_marker_files(text, message):
    with pytest.raises(ValueError, match=message):
        unique_marker.parse(text)
