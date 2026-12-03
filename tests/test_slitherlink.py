"""The Slitherlink family: the loop rules, the lattice, the examples and the pictures."""

import json
import random

import pytest

from csp import cli, fresh, picture, slitherlink
from csp.bruteforce import slitherlink as brute
from csp.core import Solver
from tests.examples import played_examples

pytestmark = pytest.mark.solutions

# The boundary of a 3x3 board: corners count two sides, edges one, the centre none.
BORDER = """Family: slitherlink
Size: 3
Grid:
2 1 2
1 0 1
2 1 2
"""
SLITHERLINK_EXAMPLES = [
    path.name for path in played_examples() if cli.detect(path.read_text()) == "slitherlink"
]


def _answer(text: str) -> dict[str, bool]:
    (solution,) = brute.solutions(text, limit=1)
    return solution


def _components(
    used: list[tuple[tuple[int, int], tuple[int, int]]],
) -> set[frozenset[tuple[int, int]]]:
    adjacency: dict[tuple[int, int], set[tuple[int, int]]] = {}
    for first, second in used:
        adjacency.setdefault(first, set()).add(second)
        adjacency.setdefault(second, set()).add(first)
    seen: set[tuple[int, int]] = set()
    components = set()
    for start in adjacency:
        if start in seen:
            continue
        component = {start}
        todo = [start]
        while todo:
            for near in adjacency[todo.pop()]:
                if near not in component:
                    component.add(near)
                    todo.append(near)
        seen |= component
        components.add(frozenset(component))
    return components


def test_the_lattice_and_the_clues_are_read():
    puzzle = slitherlink.parse(BORDER)
    assert puzzle.size == 3
    assert puzzle.clue((0, 0)) == 2
    assert puzzle.clue((1, 1)) == 0
    assert len(list(puzzle.edges())) == 24
    assert len(puzzle.points()) == 16
    assert len(puzzle.cell_edges((1, 1))) == 4
    assert len(puzzle.point_edges((0, 0))) == 2
    assert len(puzzle.point_edges((1, 1))) == 4


def test_the_answer_obeys_all_three_rules():
    """Check the rules on the drawn loop itself, independently of the engine."""
    puzzle = slitherlink.parse(BORDER)
    answer = _answer(BORDER)
    drawn = {name for name, value in answer.items() if value}
    for cell, value in puzzle.numbered():
        assert sum(edge in drawn for edge in puzzle.cell_edges(cell)) == value
    for point in puzzle.points():
        assert sum(edge in drawn for edge in puzzle.point_edges(point)) in (0, 2)
    used = [(first, second) for name, first, second in puzzle.edges() if name in drawn]
    assert len(_components(used)) == 1


def test_the_engine_and_the_brute_force_agree():
    model, _puzzle = slitherlink.compile_puzzle(BORDER)
    result = Solver(model).solve()
    assert result.solved
    assert result.assignment == _answer(BORDER)
    assert sum(result.assignment.values()) == 12


def test_the_model_counts_sides_and_lattice_points_and_defines_one_loop():
    model, puzzle = slitherlink.compile_puzzle(BORDER)
    families = [item.family for item in model.constraints]
    edges = len(list(puzzle.edges()))
    points = len(puzzle.points())
    assert families.count("each grid edge is on the loop or not") == edges
    assert families.count("each number counts the loop sides of its cell") == len(puzzle.numbered())
    assert families.count("every lattice point meets the line zero or two times") == points
    assert families.count("lattice points on the line") == 2 * points
    degrees = [
        item
        for item in model.constraints
        if item.family == "every lattice point meets the line zero or two times"
    ]
    assert all(item.allowed_counts == frozenset({0, 2}) for item in degrees)
    assert [graph.family for graph in model.graphs] == ["the edges form one closed loop"]
    hidden = [var for var in model.all_variables if var not in model.variables]
    assert len(hidden) == points


def test_a_fresh_board_is_unique_and_solved():
    for seed in range(20):
        text = fresh.fresh("slitherlink", 5, random.Random(seed), 0.3)
        assert text is not None
        model, _puzzle = slitherlink.compile_puzzle(text)
        result = Solver(model).solve()
        if result.solved:
            break
    else:
        pytest.fail("no engine-solved fresh Slitherlink in 20 seeds")
    assert len(brute.solutions(text, limit=2)) == 1
    assert result.assignment == _answer(text)


@pytest.mark.parametrize("name", SLITHERLINK_EXAMPLES)
def test_every_slitherlink_example_is_unique_and_solved(name):
    text = next(path for path in played_examples() if path.name == name).read_text()
    assert len(brute.solutions(text, limit=2)) == 1
    model, _puzzle = slitherlink.compile_puzzle(text)
    result = Solver(model).solve()
    assert result.solved
    assert result.assignment == _answer(text)


def test_the_picture_draws_the_clues_and_the_loop():
    puzzle = slitherlink.parse(BORDER)
    answer = _answer(BORDER)
    solved = picture.slitherlink_picture(puzzle, answer, cell=60).to_svg()
    assert solved.count('stroke="#1a1a1a"') >= sum(answer.values())
    interactive = picture.slitherlink_picture(puzzle, cell=60, interactive=True).to_svg()
    assert 'stroke="#1a1a1a"' not in interactive
    assert interactive.count('class="node"') == len(puzzle.points())
    assert interactive.count('class="cell"') == puzzle.size**2


def test_the_web_bundle_plays_one_bit_edges(tmp_path):
    path = tmp_path / "border.txt"
    path.write_text(BORDER)
    assert cli.main([str(path), "--export", str(tmp_path)]) == 0
    bundle = json.loads((tmp_path / "border.json").read_text())
    assert bundle["playable"]
    segments = bundle["links"]["segments"]
    assert len(segments) == 24
    assert all(
        segment["values"] == ["0", "1"] and "1" in segment["drawings"] for segment in segments
    )
    assert len(bundle["links"]["nodes"]) == 16
    assert [item["id"] for item in bundle["palette"]] == ["1"]
    assert set(bundle["solution"].values()) == {"1"}
    assert len(bundle["solution"]) == 12


@pytest.mark.parametrize(
    "old, new",
    [
        ("Family: slitherlink", "Family: bridges"),
        ("Size: 3", "Size: 2"),
        ("2 1 2", "2 1 4"),
        ("2 1 2", "2 x 2"),
        ("Family: slitherlink\nSize: 3\n", ""),
    ],
)
def test_malformed_files_are_rejected_with_a_clear_error(old, new):
    with pytest.raises(ValueError):
        slitherlink.parse(BORDER.replace(old, new))
