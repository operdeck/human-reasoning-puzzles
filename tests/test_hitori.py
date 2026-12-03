"""The Hitori family: the three rules, connectivity, the examples and the pictures."""

import random

import pytest

from csp import cli, fresh, hitori, picture
from csp.bruteforce import hitori as brute
from csp.core import Solver
from tests.examples import played_examples

pytestmark = pytest.mark.solutions

BASE = """Family: hitori
Size: 4
Grid:
2 1 1 3
4 2 2 1
3 2 2 4
3 4 3 2
"""
HITORI_EXAMPLES = [
    path.name for path in played_examples() if cli.detect(path.read_text()) == "hitori"
]


def _shading(text: str) -> dict[str, bool]:
    (solution,) = brute.solutions(text, limit=1)
    return solution


def _connected(cells: set[tuple[int, int]], puzzle: hitori.Puzzle) -> bool:
    if not cells:
        return True
    seen = {next(iter(cells))}
    queue = list(seen)
    while queue:
        for near in puzzle.neighbours(queue.pop()):
            if near in cells and near not in seen:
                seen.add(near)
                queue.append(near)
    return seen == cells


def test_the_grid_people_and_neighbours_are_read():
    puzzle = hitori.parse(BASE)
    assert puzzle.size == 4
    assert puzzle.numbers[0] == (2, 1, 1, 3)
    assert len(puzzle.neighbours((0, 0))) == 2
    assert len(puzzle.neighbours((0, 1))) == 3
    assert len(puzzle.neighbours((1, 1))) == 4
    assert len(puzzle.adjacent_pairs()) == 24
    assert ("row 1", 1, ((0, 1), (0, 2))) in tuple(puzzle.repeats())


def test_the_answer_obeys_all_three_rules():
    """Check the rules on the placement itself, independently of the engine."""
    puzzle = hitori.parse(BASE)
    shaded = {cell for cell in puzzle.cells if _shading(BASE)[hitori.cell_name(cell)]}
    open_cells = set(puzzle.cells) - shaded
    for _where, line in puzzle.lines():
        values = [puzzle.value(cell) for cell in line if cell in open_cells]
        assert len(values) == len(set(values)), line
    assert all(not ({near} & shaded) for cell in shaded for near in puzzle.neighbours(cell))
    assert _connected(open_cells, puzzle)


def test_the_engine_and_the_brute_force_agree():
    model, _puzzle = hitori.compile_puzzle(BASE)
    result = Solver(model).solve()
    assert result.solved
    assert result.assignment == _shading(BASE)
    assert result.assignment["r1c3"] and result.assignment["r1c2"] is False


def test_the_model_defines_every_cell_and_states_each_rule():
    model, puzzle = hitori.compile_puzzle(BASE)
    families = [item.family for item in model.constraints]
    assert families.count("each cell is shaded or unshaded") == puzzle.size**2
    assert families.count("no number repeats in an unshaded line") == len(tuple(puzzle.repeats()))
    assert families.count("shaded cells never touch") == len(puzzle.adjacent_pairs())
    assert [graph.family for graph in model.graphs] == ["the unshaded cells are connected"]


def test_a_line_that_cannot_be_resolved_has_no_answer():
    """Four equal numbers in a line need three shadings, but two would touch."""
    text = BASE.replace("2 1 1 3", "1 1 1 1")
    assert brute.solutions(text, limit=2) == []


def test_the_engine_and_the_brute_force_agree_on_a_fresh_board():
    for seed in range(20):
        text = fresh.fresh("hitori", 5, random.Random(seed), 0.5)
        assert text is not None
        model, _puzzle = hitori.compile_puzzle(text)
        result = Solver(model).solve()
        if result.solved:
            break
    else:
        pytest.fail("no engine-solved fresh Hitori in 20 seeds")
    assert len(brute.solutions(text, limit=2)) == 1
    assert result.assignment == _shading(text)


@pytest.mark.parametrize("name", HITORI_EXAMPLES)
def test_every_hitori_example_is_unique_and_solved(name):
    text = next(path for path in played_examples() if path.name == name).read_text()
    assert len(brute.solutions(text, limit=2)) == 1
    model, _puzzle = hitori.compile_puzzle(text)
    result = Solver(model).solve()
    assert result.solved
    assert result.assignment == _shading(text)


def test_the_picture_shades_the_answer_and_keeps_every_number():
    puzzle = hitori.parse(BASE)
    solution = _shading(BASE)
    solved = picture.hitori_picture(puzzle, solution, cell=60).to_svg()
    assert solved.count('fill="#262a38"') == sum(solution.values())
    assert solved.count('<use href="#g') >= puzzle.size**2
    unsolved = picture.hitori_picture(puzzle, cell=60).to_svg()
    assert 'fill="#262a38"' not in unsolved
    interactive = picture.hitori_picture(puzzle, cell=60, interactive=True).to_svg()
    assert interactive.count('id="r') == puzzle.size**2


@pytest.mark.parametrize(
    "old, new",
    [
        ("Family: hitori", "Family: mosaic"),
        ("Size: 4", "Size: 3"),
        ("2 1 1 3", "2 x 1 3"),
        ("2 1 1 3", "2 1 1 100"),
        ("Family: hitori\nSize: 4\n", ""),
    ],
)
def test_malformed_files_are_rejected_with_a_clear_error(old, new):
    with pytest.raises(ValueError):
        hitori.parse(BASE.replace(old, new))
