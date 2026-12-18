import pytest

from csp import bruteforce, unique_marker
from csp.core import Solver

BOARD = "Family: unique-marker\nSize: 2x2\nMarkers:\n"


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
