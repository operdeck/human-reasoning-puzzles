"""The Kerstherberg series: three Christmas cases and their shared rules."""

import re

import pytest

from csp import audit, bruteforce, clue_search, story
from csp.core import DEFAULT_RULES
from csp.murdoku import Square
from csp.murdoku_lang import upper_first
from csp.puzzlefile import load_board_layout
from tests.examples import example

pytestmark = pytest.mark.solutions

FILES = tuple(f"kerstherberg-murdoku-{number}.txt" for number in (1, 2, 3))
SIZES = dict(zip(FILES, (6, 7, 8), strict=True))
ANSWERS = dict(zip(FILES, ("Vixen", "Fien", "Scrooge"), strict=True))
# The object only the Kerstman's companion stands on.
TRACES = dict(zip(FILES, ("rendierpoep", "laken", "plas"), strict=True))
GRADES = dict.fromkeys(FILES, "subsumption")
TIMEOUT = 15


def _text(name: str) -> str:
    return example(name).read_text()


def _section(text: str, name: str) -> list[str]:
    lines, inside = [], False
    for line in text.splitlines():
        if re.fullmatch(r"[A-Za-z]+:\s*", line.strip()):
            inside = line.strip() == name
            continue
        if inside and line.strip():
            lines.append(line.strip())
    return lines


def _solution(name: str) -> dict:
    (found,) = bruteforce.solutions(_text(name), "murdoku", 2)
    return found


def _area_name(board, square: Square) -> str:
    return board.region_names[board.region_of(square)]


@pytest.mark.parametrize("name", FILES)
def test_board_size_matches_people(name):
    text = _text(name)
    assert re.search(rf"(?m)^Size: {SIZES[name]}$", text), name
    assert len(_section(text, "People:")) == SIZES[name], name


@pytest.mark.parametrize("name", FILES)
def test_puzzle_is_unique_and_deductive(name):
    result = clue_search.outcome(_text(name), TIMEOUT)
    assert result.good, (name, result)
    assert result.grade == GRADES[name], (name, result.grade)


@pytest.mark.parametrize("name", FILES)
def test_kerstman_is_last(name):
    result = clue_search.outcome(_text(name), TIMEOUT, late_person="Kerstman")
    assert result.good and result.late_last, (name, result)


@pytest.mark.parametrize("name", FILES)
def test_kerstman_appears_in_no_clue(name):
    clues = "\n".join(clue_search.clue_lines(_text(name)))
    assert re.search(r"(?<![A-Za-z_])Kerstman(?![A-Za-z_])", clues) is None, name


@pytest.mark.parametrize("name", FILES)
def test_every_person_except_kerstman_has_a_clue(name):
    clues = "\n".join(clue_search.clue_lines(_text(name)))
    for person in _section(_text(name), "People:"):
        if person == "Kerstman":
            continue
        assert re.search(rf"(?<![A-Za-z_]){re.escape(person)}(?![A-Za-z_])", clues), (
            name,
            person,
        )


def test_series_grades_do_not_decrease():
    order = [rule.name for rule in DEFAULT_RULES]
    grades = [clue_search.outcome(_text(name), TIMEOUT).grade for name in FILES]
    assert grades == sorted(grades, key=order.index), grades


def test_layouts_differ():
    layouts = [audit.layout_key(_text(name), "murdoku") for name in FILES]
    assert len(set(layouts)) == len(FILES)


@pytest.mark.parametrize("name", FILES)
def test_kerstman_shares_his_area_with_the_companion(name):
    text = _text(name)
    solution = _solution(name)
    board = load_board_layout(text)
    santa = _area_name(board, solution["Kerstman"])
    answer = ANSWERS[name]
    assert _area_name(board, solution[answer]) == santa
    occupants = [person for person in board.people if _area_name(board, solution[person]) == santa]
    assert sorted(occupants) == sorted(["Kerstman", answer])


@pytest.mark.parametrize("name", FILES)
def test_sinterklaas_and_mevrouw_stay_out_of_the_kerstman_room(name):
    text = _text(name)
    solution = _solution(name)
    board = load_board_layout(text)
    santa = _area_name(board, solution["Kerstman"])
    assert _area_name(board, solution["Sinterklaas"]) != santa
    assert _area_name(board, solution["Mevrouw_Kerstman"]) != santa


@pytest.mark.parametrize("name", FILES)
def test_reindeer_are_never_alone(name):
    text = _text(name)
    solution = _solution(name)
    board = load_board_layout(text)
    for reindeer in board.attributes["rendier"]:
        area = _area_name(board, solution[reindeer])
        assert sum(_area_name(board, solution[person]) == area for person in board.people) >= 2


@pytest.mark.parametrize("name", FILES)
def test_only_the_companion_stands_on_the_trace(name):
    text = _text(name)
    solution = _solution(name)
    traces = {
        Square(int(row) - 1, int(col) - 1)
        for line in _section(text, "Objects:")
        if line.startswith(f"{TRACES[name]}:")
        for row, col in re.findall(r"r(\d+)c(\d+)", line)
    }
    people = _section(text, "People:")
    assert len(traces) == 3
    assert [person for person in people if solution[person] in traces] == [ANSWERS[name]]


@pytest.mark.parametrize("name", FILES)
def test_clues_do_not_hand_out_regions_or_lines(name):
    for clue in clue_search.clue_lines(_text(name)):
        expression = clue.partition("|")[0].strip()
        assert not re.match(r"\w+ in (area|rows|columns):", expression), (name, clue)
        assert not re.search(r"dir:[\w+]+ \S+ (=|<=|>=) [1-9]", expression), (name, clue)


def test_every_drunk_leans_on_something():
    text = _text(FILES[0])
    solution = _solution(FILES[0])
    board = load_board_layout(text)
    blocking = {
        Square(int(row) - 1, int(col) - 1)
        for line in _section(text, "Objects:")
        if ": blocking " in line
        for row, col in re.findall(r"r(\d+)c(\d+)", line)
    }
    assert board.attributes["dronken"] == {"Sinterklaas", "Comet", "Vixen"}
    for person in board.attributes["dronken"]:
        square = solution[person]
        assert any(
            abs(square.row - other.row) + abs(square.col - other.col) == 1
            and board.region_of(square) == board.region_of(other)
            for other in blocking
        ), person


@pytest.mark.parametrize("name", FILES)
def test_explain_uses_the_display_name(name):
    worked = story.explain(_text(name))
    assert "De Kerstvrouw" in worked
    assert "Mevrouw_Kerstman" not in worked


@pytest.mark.parametrize("name", FILES)
def test_the_reveal_and_question_name_the_case(name):
    text = _text(name)
    reveal = " ".join(_section(text, "Reveal:"))
    question = " ".join(_section(text, "Question:"))
    assert ANSWERS[name] in reveal
    assert TRACES[name] in reveal.lower()
    assert TRACES[name] in question.lower()


def test_the_dutch_ij_is_capitalised_as_one_letter():
    assert upper_first("ijsmeer") == "IJsmeer"
    assert upper_first("ice lake") == "Ice lake"
    assert upper_first("") == ""
