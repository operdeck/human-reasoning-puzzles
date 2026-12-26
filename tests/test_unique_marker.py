import pytest

from csp import bruteforce, grid_position, unique_marker
from csp.core import Contradiction, Solver
from csp.mapcolour import COLOURS
from csp.puzzlefile import detect
from tests.examples import played_examples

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


def _connected(piece: unique_marker.Piece) -> bool:
    start = next(iter(piece))
    seen = {start}
    stack = [start]
    while stack:
        cell = stack.pop()
        for neighbour in grid_position.neighbours(cell):
            if neighbour in piece and neighbour not in seen:
                seen.add(neighbour)
                stack.append(neighbour)
    return seen == piece


def test_published_examples_are_valid_and_demonstrate_the_letter_rule():
    """Check every example by the printed rules, not only by the solver's model."""
    paths = [path for path in played_examples() if detect(path.read_text()) == "unique-marker"]
    assert len(paths) >= 8
    active_groups = 0
    border_letters: list[tuple[object, grid_position.Position, str]] = []
    for path in paths:
        text = path.read_text()
        puzzle = unique_marker.parse(text)
        (answer,) = bruteforce.solutions(text)
        pieces = []
        colours = {}
        for value in answer.values():
            if value == unique_marker.INACTIVE:
                continue
            piece, colour = unique_marker.unpack(value)
            pieces.append(piece)
            colours[piece] = colour
        cells = [cell for piece in pieces for cell in piece]
        assert len(cells) == puzzle.rows * puzzle.cols, path
        assert len(set(cells)) == len(cells), path
        assert all(len(piece) == 4 and _connected(piece) for piece in pieces), path
        for piece in pieces:
            active = [position for position in puzzle.markers if piece.issuperset(position)]
            assert len(active) == 1, (path, piece, active)
        letters: dict[str, list[tuple[grid_position.Position, str]]] = {}
        for position, clue in puzzle.markers.items():
            piece = next((item for item in pieces if item.issuperset(position)), None)
            if piece is None:
                if len(position) == 2 and len(clue) == 1 and clue != "?":
                    border_letters.append((path, position, clue))
                continue
            if clue in COLOURS:
                assert colours[piece] == clue, (path, position, clue, colours[piece])
            elif len(clue) == 1 and clue != "?":
                letters.setdefault(clue, []).append((position, colours[piece]))
        for letter, entries in letters.items():
            assert len({colour for _, colour in entries}) == 1, (path, letter, entries)
            if len(entries) < 2:
                continue
            active_groups += 1
            for position, _ in entries:
                changed = text.replace(
                    f"{grid_position.name(position)} {letter}",
                    f"{grid_position.name(position)} ?",
                )
                assert changed != text
                assert len(bruteforce.solutions(changed, limit=2)) == 2, (
                    path,
                    letter,
                    position,
                )
        for index, first in enumerate(pieces):
            for second in pieces[index + 1 :]:
                if any(
                    neighbour in second
                    for cell in first
                    for neighbour in grid_position.neighbours(cell)
                ):
                    assert colours[first] != colours[second], (path, first, second)
    assert active_groups >= 4
    assert border_letters
