"""Tests for the exact-cover engine and both puzzle compilers.

The Murdoku cases check against the published solution and candidate lists that
came from the source documents (no longer on this machine), so a wrong board
transcription fails here rather than quietly solving some other puzzle.
"""

import re
from itertools import product
from pathlib import Path
from typing import Any

import pytest

from csp import bruteforce, calcudoku, cli, futoshiki, murdoku, report, story, sudoku
from csp.core import (
    DEFAULT_RULES,
    Contradiction,
    Kind,
    Model,
    Rule,
    Solver,
    follow_chain,
    rule_chains,
    rule_count,
    rule_cover,
    rule_relations,
    rule_single,
    rule_subsumption,
    rule_what_if,
    rule_wing,
)
from csp.murdoku_expression_file import load_expression_board
from csp.murdoku_lang import Statement, parse_statement
from csp.murdoku_lang import holds as _evaluate_statement
from csp.murdoku_lower import compile_statements
from csp.proof import Move, replay
from csp.puzzlefile import load_board_layout, parse_square
from tests.examples import all_examples, example

pytestmark = pytest.mark.solutions

# --- engine ---------------------------------------------------------------


def test_assign_rules_out_siblings():
    m = Model()
    a, b, c = (m.literal("x", v) for v in (1, 2, 3))
    m.constrain("x picks one", Kind.EXACTLY_ONE, [a, b, c], defines="x")
    m.assign(a, "test", "chosen")
    assert m.is_true(a) and m.is_false(b) and m.is_false(c)
    assert m.chosen("x") == 1


def test_single_fires_on_last_option():
    m = Model()
    a, b = m.literal("x", 1), m.literal("x", 2)
    m.constrain("x picks one", Kind.EXACTLY_ONE, [a, b], defines="x")
    m.eliminate(a, "test", "ruled out")
    assert rule_single(m) is True
    assert m.chosen("x") == 2


def test_at_most_one_does_not_force():
    """The distinction the old engine got wrong: AT_MOST_ONE never forces."""
    m = Model()
    a, b = m.literal("x", 1), m.literal("y", 1)
    m.constrain("square shared", Kind.AT_MOST_ONE, [a, b])
    m.eliminate(a, "test", "ruled out")
    assert rule_single(m) is False
    assert not m.is_true(b)


def test_exhausted_exactly_one_is_a_contradiction():
    m = Model()
    a = m.literal("x", 1)
    m.constrain("x picks one", Kind.EXACTLY_ONE, [a], defines="x")
    m.eliminate(a, "test", "ruled out")
    with pytest.raises(Contradiction):
        m.check()


def test_subsumption_prunes_the_wider_constraint():
    m = Model()
    inner = [m.literal("p", 1), m.literal("p", 2)]
    extra = [m.literal("q", 3), m.literal("q", 4)]
    m.constrain("narrow", Kind.EXACTLY_ONE, inner)
    m.constrain("wide", Kind.EXACTLY_ONE, inner + extra)
    assert rule_subsumption(m) is True
    assert all(m.is_false(lit) for lit in extra)
    assert not any(m.is_false(lit) for lit in inner)


def _variable(m: Model, var: str, values) -> list[int]:
    """Declare `var` with the given domain; return its literals."""
    lits = [m.literal(var, v) for v in values]
    m.constrain(f"{var} picks one", Kind.EXACTLY_ONE, lits, defines=var)
    return lits


def _brute_force_count_solutions(model: Model) -> list[dict[str, Any]]:
    """Enumerate domain assignments and evaluate allowed counts without solver rules."""
    variables = model.variables
    domains = [
        [model.value_of(lit) for lit in model.constraints[model.domain_of(var)].literals]
        for var in variables
    ]
    solutions = []
    for values in product(*domains):
        assignment = dict(zip(variables, values, strict=True))
        if any(
            (model.is_true(lit) and assignment[model.var_of(lit)] != model.value_of(lit))
            or (model.is_false(lit) and assignment[model.var_of(lit)] == model.value_of(lit))
            for lit in range(model.num_literals)
        ):
            continue
        valid = True
        for constraint in model.constraints:
            count = sum(
                assignment[model.var_of(lit)] == model.value_of(lit) for lit in constraint.literals
            )
            allowed = count in constraint.allowed_counts
            if constraint.reified_by is not None:
                output = assignment[model.var_of(constraint.reified_by)] == model.value_of(
                    constraint.reified_by
                )
                if output != allowed:
                    valid = False
                    break
            elif not allowed:
                valid = False
                break
        if valid:
            solutions.append(assignment)
    return solutions


def _murdoku(text: str):
    """Read a native Murdoku fixture as its board, board rules, and clues."""
    return load_expression_board(text)


def _compile_murdoku(
    board: murdoku.Board,
    rules,
    clues,
) -> Model:
    return compile_statements(board, clues, rules=rules)


def _statements(*lines: str) -> tuple[Statement, ...]:
    return tuple(parse_statement(line) for line in lines)


def _evaluate_for_assignment(
    statement: Statement, board: murdoku.Board, assignment: dict, role_values: dict
) -> bool:
    placement = {person: assignment[person] for person in board.people if person in assignment}
    unused = iter(square for square in board.free if square not in placement.values())
    placement.update((person, next(unused)) for person in board.people if person not in placement)
    roles = {
        (person, role.name): assignment.get(
            board.role_variable(person, role.name), role_values.get((person, role.name), False)
        )
        for person in board.people
        for role in board.roles
    }
    return _evaluate_statement(statement, board, placement, roles)


def _statement_holds(statement: Statement, board: murdoku.Board, assignment: dict) -> bool:
    return _evaluate_for_assignment(statement, board, assignment, {})


def holds(statement: Statement, board: murdoku.Board, assignment: dict, roles: dict) -> bool:
    """Evaluate native syntax while allowing focused per-person geometry checks."""
    return _evaluate_for_assignment(statement, board, assignment, roles)


def _assert_logged_steps_preserve_solutions(model: Model, solutions: list[dict[str, Any]]) -> None:
    for step in model.log:
        for solution in solutions:
            if step.var not in solution:
                continue
            if step.asserted:
                assert solution[step.var] == step.value, step
            else:
                assert solution[step.var] != step.value, step


def test_count_constraint_propagates_an_exact_count_boundary():
    m = Model()
    a, b, c = (_variable(m, var, ("yes", "no"))[0] for var in "abc")
    m.constrain("two of three", Kind.COUNT, [a, b, c], allowed_counts={2})

    m.assign(a, "test", "chosen")
    solutions = _brute_force_count_solutions(m)
    assert rule_count(m) is False
    assert not m.is_false(b) and not m.is_false(c)
    m.assign(b, "test", "chosen")
    solutions = _brute_force_count_solutions(m)
    assert m.is_false(c)
    _assert_logged_steps_preserve_solutions(m, solutions)
    m.check()


def test_count_constraint_handles_even_parity():
    m = Model()
    a, b = (_variable(m, var, ("yes", "no"))[0] for var in "ab")
    m.constrain("an even number", Kind.COUNT, [a, b], allowed_counts={0, 2})
    m.assign(a, "test", "chosen")
    solutions = _brute_force_count_solutions(m)

    assert rule_count(m) is True
    assert m.is_true(b)
    _assert_logged_steps_preserve_solutions(m, solutions)
    m.check()


def test_single_propagates_a_count_with_one_live_literal():
    model = Model()
    first_false, first = (model.literal("first", value) for value in (False, True))
    last_false, last = (model.literal("last", value) for value in (False, True))
    model.constrain("exactly one", Kind.COUNT, [first, last], allowed_counts={1})
    model.constrain("first domain", Kind.EXACTLY_ONE, [first_false, first], defines="first")
    model.constrain("last domain", Kind.EXACTLY_ONE, [last_false, last], defines="last")
    model.eliminate(first, "test", "not selected")
    solutions = _brute_force_count_solutions(model)

    assert rule_single(model) is True
    assert model.is_true(last)
    _assert_logged_steps_preserve_solutions(model, solutions)
    model.check()


def test_cover2_uses_count_demand_and_outer_capacity():
    m = Model()
    a, b, c, extra_a, extra_b = (_variable(m, var, (False, True))[1] for var in "abcde")
    inner = m.constrain("two of three", Kind.COUNT, [a, b, c], allowed_counts={2})
    outer_a = m.constrain("first capacity", Kind.AT_MOST_ONE, [a, b, extra_a])
    outer_b = m.constrain("second capacity", Kind.AT_MOST_ONE, [b, c, extra_b])
    solutions = _brute_force_count_solutions(m)

    assert len(solutions) == 1
    changed = False
    while rule_cover(2)(m):
        changed = True
        m.check()
    assert changed
    assert m.is_false(extra_a) and m.is_false(extra_b)
    assert m.constraints[inner].kind is Kind.COUNT
    assert m.constraints[outer_a].kind is m.constraints[outer_b].kind is Kind.AT_MOST_ONE
    _assert_logged_steps_preserve_solutions(m, solutions)
    m.check()


def test_count_sees_whole_variables_inside_its_literals():
    model = Model()
    a1, a2 = _variable(model, "a", (1, 2))
    b1, b2 = _variable(model, "b", (1, 2))
    holds = _variable(model, "holds", (False, True))
    model.eliminate(b2, "test", "b is pinned to its first square")
    model.constrain(
        "a or b first",
        Kind.COUNT,
        [a1, a2, b1],
        allowed_counts={1, 2, 3},
        reified_by=holds[1],
    )
    solutions = _brute_force_count_solutions(model)
    assert solutions

    assert rule_count(model) is True
    assert model.is_true(holds[1])
    _assert_logged_steps_preserve_solutions(model, solutions)
    model.check()


def test_count_does_not_treat_an_at_most_one_domain_as_a_whole_variable():
    """A domain that may leave every option false does not raise a count's floor."""
    model = Model()
    a, b = model.literal("x", 1), model.literal("x", 2)
    model.constrain("x picks at most one", Kind.AT_MOST_ONE, [a, b], defines="x")
    holds = _variable(model, "holds", (False, True))
    model.constrain(
        "x is set", Kind.COUNT, [a, b], allowed_counts={1, 2}, reified_by=holds[1]
    )  # fmt: skip

    # Both completions are valid: x = 1 with holds true, and neither with holds false.
    assert rule_count(model) is False
    assert not model.is_true(holds[1]) and not model.is_false(holds[1])
    model.check()


def test_count_capacity_reserves_room_for_disjoint_scopes():
    model = Model()
    a1, a2, a3 = _variable(model, "a", (1, 2, 3))
    b1, b2, b3 = _variable(model, "b", (1, 2, 3))
    first = _variable(model, "first", (False, True))
    second = _variable(model, "second", (False, True))
    target = _variable(model, "target", (False, True))
    model.constrain(
        "first is nonempty",
        Kind.COUNT,
        [a1, a2],
        allowed_counts={1, 2},
        reified_by=first[1],
    )
    model.constrain(
        "second is nonempty",
        Kind.COUNT,
        [b1, b2],
        allowed_counts={1, 2},
        reified_by=second[1],
    )
    model.constrain(
        "target is nonempty",
        Kind.COUNT,
        [a3, b3],
        allowed_counts={1, 2},
        reified_by=target[1],
    )
    model.assign(first[1], "test", "given")
    model.assign(second[1], "test", "given")
    solutions = _brute_force_count_solutions(model)
    assert solutions

    assert rule_count(model) is True
    assert model.is_false(target[1])
    _assert_logged_steps_preserve_solutions(model, solutions)
    model.check()
    assert all(
        solution["a"] != 3 and solution["b"] != 3 for solution in solutions
    )  # fmt: skip


def test_count_constraints_create_only_supported_chain_links():
    model = Model()
    a, b, candidate = (_variable(model, var, (False, True))[1] for var in "abc")
    model.constrain("one of a or b", Kind.COUNT, [a, b], allowed_counts={1})
    model.constrain("a excludes candidate", Kind.AT_MOST_ONE, [a, candidate])
    model.constrain("b excludes candidate", Kind.AT_MOST_ONE, [b, candidate])
    solutions = _brute_force_count_solutions(model)

    assert rule_chains(model) is True
    assert model.is_false(candidate)
    _assert_logged_steps_preserve_solutions(model, solutions)
    model.check()

    parity = Model()
    a, b, candidate = (_variable(parity, var, (False, True))[1] for var in "abc")
    parity.constrain("an even number of a and b", Kind.COUNT, [a, b], allowed_counts={0, 2})
    parity.constrain("a excludes candidate", Kind.AT_MOST_ONE, [a, candidate])
    parity.constrain("b excludes candidate", Kind.AT_MOST_ONE, [b, candidate])
    parity_solutions = _brute_force_count_solutions(parity)

    assert rule_chains(parity) is False
    assert not parity.is_false(candidate)
    _assert_logged_steps_preserve_solutions(parity, parity_solutions)
    parity.check()


def _xyz_wing(with_wings: bool = True) -> tuple[Model, list[int]]:
    """A three-option pivot, its two helpers, and a shared peer of all three.

    With `with_wings` the peer is linked "not both true" to each helper's z as
    well as the pivot's; without it, only to the pivot's.
    """
    m = Model()
    pivot = _variable(m, "pivot", (1, 2, 3))
    first = _variable(m, "first", (1, 3))
    second = _variable(m, "second", (2, 3))
    target = _variable(m, "target", (3, 4))
    m.constrain("pivot and first share 1", Kind.AT_MOST_ONE, [pivot[0], first[0]])
    m.constrain("pivot and second share 2", Kind.AT_MOST_ONE, [pivot[1], second[0]])
    zs = [pivot[2], first[1], second[1]] if with_wings else [pivot[2]]
    for link in zs:
        m.constrain("target shares 3", Kind.AT_MOST_ONE, [link, target[0]])
    return m, target


def test_wing_eliminates_a_value_a_three_option_pivot_excludes():
    """The pivot is 1, 2 or 3; each choice puts 3 in the pivot or a helper, so
    the peer that sees all three cannot be 3. Chains cannot see this: its
    pivot has three options, not the two an alternating chain needs."""
    m, target = _xyz_wing()
    solutions = _brute_force_count_solutions(m)
    assert len(solutions) > 1 and all(s["target"] != 3 for s in solutions)

    assert rule_chains(m) is False
    assert rule_wing(m) is True
    assert m.is_false(target[0])
    assert m.log[-1].rule == "wing"
    _assert_logged_steps_preserve_solutions(m, solutions)
    m.check()


def test_wing_needs_the_not_both_true_links_to_both_helpers():
    """With the peer linked to the pivot alone, 3 survives in some solution, so
    the rule must stay quiet."""
    m, target = _xyz_wing(with_wings=False)
    solutions = _brute_force_count_solutions(m)
    assert any(s["target"] == 3 for s in solutions)

    assert rule_wing(m) is False
    assert not m.is_false(target[0])
    m.check()


def test_wing_sits_between_chains_and_what_if():
    names = [rule.name for rule in DEFAULT_RULES]
    assert names.index("chains") < names.index("wing") < names.index("what_if")


def test_wing_step_replays_through_its_move():
    """`--explain` on a people-puzzle replays each move; a wing must survive it."""
    m, target = _xyz_wing()
    start = m.clone()
    assert rule_wing(m) is True
    step = next(s for s in m.log if s.rule == "wing")
    move = Move.of(step.rule, [step])
    assert move is not None and move.rule == "wing"
    assert replay(start, [move]).is_false(target[0])


def test_relation_move_replays_duplicate_relation_names():
    model = Model()
    options = _variable(model, "x", (1, 2))
    model.relate("same clue", ("x",), lambda _value: True)
    model.relate("same clue", ("x",), lambda value: value == 1)
    start = model.clone()

    assert rule_relations(model) is True
    step = next(s for s in model.log if s.rule == "relations")
    move = Move.of("relations", [step])
    assert move is not None
    assert replay(start, [move]).is_false(options[1])


def test_count_move_replays_its_propagation():
    model = Model()
    literal = model.literal("occupied", True)
    model.constrain("room empty", Kind.COUNT, [literal], allowed_counts={0})
    start = model.clone()

    assert rule_count(model) is True
    move = Move.of("count", model.log)
    assert move is not None
    replayed = replay(start, [move])

    assert replayed.is_false(literal)


def test_reified_zero_count_tracks_empty_and_nonempty():
    empty_model = Model()
    first, second = (_variable(empty_model, var, ("yes", "no"))[0] for var in "ab")
    is_empty, _ = _variable(empty_model, "room", ("empty", "occupied"))
    empty_model.constrain(
        "room has no occupants",
        Kind.COUNT,
        [first, second],
        allowed_counts={0},
        reified_by=is_empty,
    )
    empty_model.eliminate(first, "test", "not present")
    empty_model.eliminate(second, "test", "not present")
    empty_solutions = _brute_force_count_solutions(empty_model)

    assert rule_count(empty_model) is True
    assert empty_model.is_true(is_empty)
    _assert_logged_steps_preserve_solutions(empty_model, empty_solutions)

    occupied_model = Model()
    first, second = (_variable(occupied_model, var, ("yes", "no"))[0] for var in "ab")
    is_empty, _ = _variable(occupied_model, "room", ("empty", "occupied"))
    occupied_model.constrain(
        "room has no occupants",
        Kind.COUNT,
        [first, second],
        allowed_counts={0},
        reified_by=is_empty,
    )
    occupied_model.assign(first, "test", "present")
    occupied_solutions = _brute_force_count_solutions(occupied_model)

    assert rule_count(occupied_model) is True
    assert occupied_model.is_false(is_empty)
    _assert_logged_steps_preserve_solutions(occupied_model, occupied_solutions)


def _naked_pair_model():
    """Cells x, y take {1, 2}; z takes 1-4, w {3, 4}; each digit used once."""
    m = Model()
    allowed = {"x": (1, 2), "y": (1, 2), "z": (1, 2, 3, 4), "w": (3, 4)}
    for var, values in allowed.items():
        _variable(m, var, values)
    for d in (1, 2, 3, 4):
        holders = [m.literal(var, d) for var, values in allowed.items() if d in values]
        m.constrain(f"{d} used once", Kind.EXACTLY_ONE, holders)
    return m, {(var, d): m.literal(var, d) for var, values in allowed.items() for d in values}


def test_cover2_is_a_naked_pair():
    m, lit = _naked_pair_model()
    assert rule_subsumption(m) is False
    assert rule_cover(2)(m) is True
    assert m.is_false(lit["z", 1]) and m.is_false(lit["z", 2])
    assert not m.is_false(lit["z", 3]) and not m.is_false(lit["z", 4])


def test_cover_needs_disjoint_anchors():
    """A1 and A2 share their literals, so they place one truth, not two."""
    m = Model()
    a, b, c = m.literal("p", 1), m.literal("p", 2), m.literal("q", 1)
    m.constrain("A1", Kind.EXACTLY_ONE, [a, b])
    m.constrain("A2", Kind.EXACTLY_ONE, [a, b])
    m.constrain("B", Kind.AT_MOST_ONE, [a, c])
    m.constrain("C", Kind.AT_MOST_ONE, [b])
    assert rule_cover(2)(m) is False
    assert not m.is_false(c)


def test_three_way_relation_needs_a_supporting_combination():
    m = Model()
    for var in "abc":
        _variable(m, var, (1, 2, 3))
    m.relate("a is the sum", "abc", lambda a, b, c: a == b + c)
    while rule_relations(m):
        pass
    assert [m.value_of(lit) for lit in m.options("a")] == [2, 3]
    assert [m.value_of(lit) for lit in m.options("b")] == [1, 2]


def test_clone_leaves_the_original_untouched():
    m = Model()
    a, b = _variable(m, "x", (1, 2))
    twin = m.clone()
    twin.assign(a, "test", "chosen")
    assert twin.is_false(b) and not m.is_false(b) and m.log == []


def test_clone_can_preserve_initial_provenance_without_sharing_the_log():
    model = Model()
    a, _ = _variable(model, "x", (1, 2))
    model.assign(a, "given", "stated in the puzzle")

    snapshot = model.clone(keep_log=True)
    assert snapshot.log == model.log
    assert model.clone().log == []
    snapshot.log.clear()
    assert model.log


def test_hidden_domain_participates_in_constraints_but_not_solution_assignments():
    model = Model()
    person = _variable(model, "Ada", ("r1c1", "r1c2"))
    role_yes = model.literal("Ada has role bandit", True)
    role_no = model.literal("Ada has role bandit", False)
    model.constrain(
        "Ada bandit state",
        Kind.EXACTLY_ONE,
        [role_yes, role_no],
        defines="Ada has role bandit",
        hidden=True,
    )
    model.constrain("bandit holds once", Kind.COUNT, [role_yes], allowed_counts={1})

    assert model.variables == ["Ada"]
    assert model.all_variables == ["Ada", "Ada has role bandit"]
    assert model.chosen("Ada has role bandit") is None
    model.assign(person[0], "test", "chosen")
    assert rule_count(model)

    assert model.solution() == {"Ada": "r1c1"}
    assert model.is_true(role_yes)


def test_roles_support_overlap_absence_some_unknown_and_eligibility():
    text = """Size: 5
Regions:
a: room
Grid:
a a a a a
a a a a a
a a a a a
a a a a a
a a a a a
People:
A
B
C
D
E
Roles:
captain: 1
seer: any
RoleEligibility:
captain: A
Rules:
A is role:seer
not B is role:seer
count (?r in roles where C is ?r) >= 1
count (?r in roles where C is ?r) <= 1
count (?r in roles where D is ?r) = 0
every role:captain is role:seer
"""
    board, rules, clues = _murdoku(text)
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    brute_solutions = bruteforce.solutions(text, "murdoku", limit=10)
    _assert_logged_steps_preserve_solutions(model, brute_solutions)
    role = board.role_variable

    assert model.is_true(model.literal(role("A", "captain"), True))
    assert model.is_true(model.literal(role("A", "seer"), True))
    assert model.is_true(model.literal(role("B", "seer"), False))
    assert model.is_true(model.literal(role("C", "seer"), True))
    assert model.is_true(model.literal(role("D", "captain"), False))
    assert model.is_true(model.literal(role("D", "seer"), False))
    assert not model.is_true(model.literal(role("E", "seer"), True))
    assert not model.is_true(model.literal(role("E", "seer"), False))
    assert role("E", "seer") not in model.variables
    model_report = report.describe(model)
    assert "Role membership (10):" in model_report
    assert "A has role captain: present" in model_report
    assert "E has role seer: unknown" in model_report
    rendered = _plain(murdoku.render(board, model, "roles"))
    assert "role membership (+ present, - absent, ? unknown):" in rendered
    assert "seer: A+ B- C+ D- E?" in rendered


def test_cli_narrates_role_membership_without_boolean_literals(capsys):
    model = Model()
    has_role = model.literal("Ada has role bandit", True)
    lacks_role = model.literal("Ada has role bandit", False)
    model.constrain("Ada role", Kind.EXACTLY_ONE, [has_role, lacks_role])
    model.assign(has_role, "single", "known role")

    cli.narrate("single", model.log[:1])

    output = capsys.readouterr().out
    assert "Ada has role bandit" in output
    assert "True" not in output


def test_role_compiler_preserves_one_shot_clue_iterables():
    board = murdoku.Board(
        3,
        [["a"] * 3 for _ in range(3)],
        {"a": "room"},
        [],
        ["A", "B"],
        roles=[murdoku.RoleSpec("captain", frozenset({1}))],
    )
    model = compile_statements(
        board,
        iter(_statements("A in rows:1", "A is role:captain")),
        rules=(),
    )

    assert murdoku.Square(1, 1) not in {model.value_of(lit) for lit in model.options("A")}
    assert model.is_true(model.literal(board.role_variable("A", "captain"), True))


def test_role_below_and_sole_role_companion_match_brute_force():
    below_text = """Size: 2
Regions:
a: room
b: hall
Grid:
a b
a b
People:
A
B
Roles:
scout: 1
Rules:
A is role:scout
Clues:
B dir:down role:scout = 1
"""
    below_solutions = bruteforce.solutions(below_text, "murdoku", limit=10)
    assert below_solutions
    assert all(solution["B"].row == solution["A"].row + 1 for solution in below_solutions)
    board, rules, clues = _murdoku(below_text)
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, below_solutions)

    companion_text = """Size: 2
Regions:
a: room
Grid:
a a
a a
People:
A
B
Roles:
murderer: 1
Clues:
count (people in area of B) = 1 + 1 and every ((people except B) in area of B) is role:murderer
"""
    companion_solutions = bruteforce.solutions(companion_text, "murdoku", limit=10)

    assert companion_solutions
    assert all(solution["A has role murderer"] for solution in companion_solutions)
    board, rules, clues = _murdoku(companion_text)
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, companion_solutions)


def test_global_count_of_object_cells_uses_count_and_matches_brute_force():
    text = """Size: 2
Regions:
a: room
Grid:
a a
a a
Objects:
bed: standable r1c1
People:
Ada
Ben
Clues:
count people on object:bed = 1
"""
    board, rules, clues = _murdoku(text)
    placed = {"Ada": murdoku.Square(0, 0), "Ben": murdoku.Square(1, 1)}
    bed = board.squares_of(["bed"])
    assert sum(square in bed for square in placed.values()) == 1

    solutions = bruteforce.solutions(text, "murdoku", limit=20)
    assert solutions
    assert all(
        sum(solution[person] in bed for person in board.people) == 1 for solution in solutions
    )

    model = _compile_murdoku(board, rules, clues)
    assert any(constraint.kind is Kind.COUNT for constraint in model.constraints)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, solutions)


def test_role_occupant_effect_reuses_conditional_count_hook():
    permitted = """Size: 2
Regions:
a: room
Grid:
a a
a a
People:
A
B
Roles:
bandit: 1
Rules:
every ?p in role:bandit: count (people in area of ?p) >= 2
"""
    allowed_solutions = bruteforce.solutions(permitted, "murdoku", limit=10)
    assert allowed_solutions
    board, rules, clues = _murdoku(permitted)
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, allowed_solutions)

    impossible = permitted.replace(
        "count (people in area of ?p) >= 2", "count (people in area of ?p) = 1"
    )
    assert bruteforce.solutions(impossible, "murdoku", limit=2) == []


def test_global_role_attribute_and_empty_counts_match_brute_force():
    text = """Size: 3
Regions:
a: kitchen
b: hall
c: garden
Grid:
a b c
a b c
a b c
People:
Ada
Ben
AreaTags:
inside: kitchen hall
Attributes:
glasses: Ben
Roles:
guide: any
Marks:
seats: r1c1 r2c2
Clues:
count role:guide = 1
count attribute:glasses = 1
count empty areas = 1
count empty areas in tag:inside <= 1
count empty free cells in mark:seats = 1
"""
    board, rules, clues = _murdoku(text)
    solutions = bruteforce.solutions(text, "murdoku", limit=200)

    assert solutions
    assert all(
        all(_statement_holds(statement, board, solution) for statement in clues)
        for solution in solutions
    )

    model = _compile_murdoku(board, rules, clues)
    assert sum(constraint.kind is Kind.COUNT for constraint in model.constraints) >= 5
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, solutions)
    for solution in solutions:
        candidate = model.clone()
        for variable, value in solution.items():
            candidate.assign(candidate.literal(variable, value), "test", "brute-force solution")
        candidate.check()


def test_global_count_is_visible_in_model_and_step_status():
    text = """Size: 2
Regions:
a: room
Grid:
a a
a a
Objects:
bed: standable r1c1
People:
Ada
Ben
Clues:
count people on object:bed = 1
"""
    puzzle = cli.load(text, "murdoku")

    model_report = report.describe(puzzle.model)
    assert "COUNT" in model_report
    assert "Ada=r1c1" in model_report

    start = puzzle.draw("Start")
    assert "global counts:" in start
    assert "need 1 more" in start
    assert "possible 1" in start and "allowed 1" in start

    count_steps = []
    Solver(puzzle.model).solve(
        on_step=lambda _rule, steps: count_steps.extend(
            step for step in steps if "clue 1" in step.sources
        )
    )
    assert count_steps
    after = puzzle.draw("After count", count_steps)
    assert "cells in the global count scope for this step" in after
    assert "*" in after


def test_global_count_comparisons_and_location_selectors():
    text = """Size: 3
Regions:
a: west
b: east
Grid:
a b b
a b b
a b b
AreaTags:
inside: east
Objects:
bed: standable r1c1
bed: standable r3c3
People:
Ada
Ben
Clues:
count people on object:bed = 1
count people in rows:1,3 = 1
count people in columns:2-3 >= 1
count people in tag:inside odd
count people in area:west 1..1
count people on object_kind:standable = 1
"""
    board, _, clues = _murdoku(text)
    base_text = text.partition("Clues:")[0]
    expected_counts = {
        "= 1": frozenset({1}),
        "<= 1": frozenset({0, 1}),
        ">= 1": frozenset({1, 2}),
        "odd": frozenset({1}),
        "even": frozenset({0, 2}),
        "0..2": frozenset({0, 1, 2}),
    }
    for expression, allowed in expected_counts.items():
        comparison_text = f"{base_text}Clues:\ncount people on object:bed {expression}\n"
        comparison_board, _, comparison_clues = _murdoku(comparison_text)
        bed_cells = comparison_board.squares_of(["bed"])
        matching = set()
        for placement in product(comparison_board.free, repeat=2):
            assignment = {"Ada": placement[0], "Ben": placement[1]}
            if _statement_holds(comparison_clues[0], comparison_board, assignment):
                matching.add(sum(square in bed_cells for square in placement))
        assert matching == allowed
    placed = {"Ada": murdoku.Square(0, 0), "Ben": murdoku.Square(1, 1)}
    assert all(_statement_holds(statement, board, placed) for statement in clues)

    solutions = bruteforce.solutions(text, "murdoku", limit=50)
    assert solutions
    assert all(
        all(_statement_holds(statement, board, solution) for statement in clues)
        for solution in solutions
    )


def test_murdoku_search_matches_direct_placements_with_cross_person_clues():
    text = """Size: 3
Regions:
a: town
Grid:
a a a
a a a
a a a
People:
Ada
Ben
Cal
Clues:
Ada dir:up Ben
Ben dir:left Cal
"""
    board, _, _ = _murdoku(text)
    expected = set()
    for squares in product(board.free, repeat=len(board.people)):
        if len({square.row for square in squares}) == len(board.people) and len(
            {square.col for square in squares}
        ) == len(board.people):
            placement = dict(zip(board.people, squares, strict=True))
            if bruteforce.murdoku.accepts(text, placement):
                expected.add(squares)

    found = bruteforce.murdoku.solutions(text, limit=100)
    assert {tuple(solution[person] for person in board.people) for solution in found} == expected


def test_compiled_global_counts_match_direct_tallies_for_all_small_placements():
    text = """Size: 2
Regions:
a: room
Grid:
a a
a a
Objects:
bed: standable r1c1
bed: standable r2c2
People:
Ada
Ben
Marks:
target: r1c1 r2c2
Clues:
count people on object:bed = 1
count empty free cells in mark:target = 1
"""
    board, rules, clues = _murdoku(text)
    model = _compile_murdoku(board, rules, clues)
    checked = 0
    for squares in product(board.free, repeat=len(board.people)):
        placed = dict(zip(board.people, squares, strict=True))
        if len({square.row for square in squares}) < len(squares):
            continue
        if len({square.col for square in squares}) < len(squares):
            continue
        bed = board.squares_of(["bed"])
        target = board.mark_cells(["target"])
        expected = (
            sum(square in bed for square in squares) == 1
            and len(target) - sum(square in target for square in squares) == 1
        )
        candidate = model.clone()
        possible = True
        try:
            for person, square in placed.items():
                candidate.assign(candidate.literal(person, square), "property", "fixed placement")
            Solver(candidate).solve()
            candidate.check()
        except Contradiction:
            possible = False
        assert possible == expected, placed
        checked += 1
    assert checked > 0


def test_global_counts_preserve_full_and_sparse_board_semantics():
    full = """Size: 2
Regions:
a: west
b: east
Grid:
a b
a b
People:
Ada
Ben
Clues:
count people in rows:1-2 = 2
count empty areas = 0
"""
    sparse = """Size: 3
Regions:
a: west
b: east
c: garden
Grid:
a b c
a b c
a b c
People:
Ada
Ben
Clues:
count empty areas = 1
"""
    for text in (full, sparse):
        solutions = bruteforce.solutions(text, "murdoku", limit=20)
        assert solutions
        board, rules, clues = _murdoku(text)
        assert all(
            all(_statement_holds(statement, board, solution) for statement in clues)
            for solution in solutions
        )
        model = _compile_murdoku(board, rules, clues)
        Solver(model).solve()
        _assert_logged_steps_preserve_solutions(model, solutions)


def test_role_bindings_to_marks_and_object_kinds_match_brute_force():
    text = """Size: 3
Regions:
a: room
Grid:
a a a
a a a
a a a
Objects:
chair: standable r1c1
wall: blocking r2c2
People:
A
B
Roles:
captain: 1
scout: 1
Marks:
seat: r1c1
Rules:
A is role:captain
B is role:scout
if A is role:captain then A on mark:seat
if B is role:scout then B beside object_kind:blocking
"""
    solutions = bruteforce.solutions(text, "murdoku", limit=10)
    board, rules, clues = _murdoku(text)
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()

    assert solutions
    for solution in solutions:
        assert solution[board.role_variable("A", "captain")]
        assert solution[board.role_variable("B", "scout")]
        assert solution["A"] == murdoku.Square(0, 0)
        assert murdoku.steps_between(solution["B"], murdoku.Square(1, 1)) == 1
    for step in model.log:
        for solution in solutions:
            if step.var not in solution:
                continue
            if step.asserted:
                assert solution[step.var] == step.value, step
            else:
                assert solution[step.var] != step.value, step


def test_role_area_minimum_and_distinct_regions_use_count_constraints():
    minimum_text = """Size: 2
Regions:
a: room
b: garden
Grid:
a b
a b
People:
A
B
AreaTags:
outside: room garden
Roles:
scout: any
Rules:
every ?a in tag:outside: some role:scout in ?a
"""
    solutions = bruteforce.solutions(minimum_text, "murdoku", limit=10)
    assert solutions
    board, rules, clues = _murdoku(minimum_text)
    model = _compile_murdoku(board, rules, clues)
    for solution in solutions:
        assert all(solution[f"{person} has role scout"] for person in ("A", "B"))
        candidate = model.clone()
        for person in board.people:
            candidate.assign(candidate.literal(person, solution[person]), "test", "chosen")
        Solver(candidate).solve()
        assert all(
            candidate.chosen(board.role_variable(person, "scout")) is True
            for person in board.people
        )

    distinct_text = """Size: 2
Regions:
a: room
Grid:
a a
a a
People:
A
B
Roles:
scout: 2 different_regions
"""
    assert bruteforce.solutions(distinct_text, "murdoku", limit=2) == []


def test_role_area_policies_match_brute_force_and_model():
    text = """Size: 3
Regions:
a: room
b: hall
c: garden
Grid:
a b c
a b c
a b c
People:
Ada
Ben
AreaTags:
inside: room
Roles:
guide: any
Rules:
Ada is role:guide
Ben is role:guide
if Ada is role:guide then Ada in tag:inside
if Ben is role:guide then not (Ben in tag:inside)
"""
    solutions = bruteforce.solutions(text, "murdoku", limit=50)
    assert solutions
    board, rules, clues = _murdoku(text)
    model = _compile_murdoku(board, rules, clues)

    for solution in solutions:
        assert board.region_of(solution["Ada"]) == "a"
        assert board.region_of(solution["Ben"]) != "a"
        candidate = model.clone()
        for variable, value in solution.items():
            candidate.assign(candidate.literal(variable, value), "test", "brute-force solution")
        candidate.check()


def test_what_if_eliminates_a_literal_that_leads_to_contradiction():
    """x=1 forces both y=1 and z=1, which may not hold together."""
    m = Model()
    for var in "xyz":
        _variable(m, var, (1, 2))
    m.relate("y follows x", "xy", lambda x, y: x != 1 or y == 1)
    m.relate("y avoids z", "yz", lambda y, z: y != 1 or z != 1)
    m.relate("z follows x", "xz", lambda x, z: x != 1 or z == 1)
    assert rule_relations(m) is False
    assert rule_what_if(m) is True
    assert m.is_false(m.literal("x", 1))


def test_what_if_rules_out_the_value_with_the_shortest_refutation():
    """x=1 comes first but fails only after y and z follow it; x=2 fails at
    once, so x=2 is the one ruled out."""
    m = Model()
    for var in "xyz":
        _variable(m, var, (1, 2))
    m.relate("x is never 2", "xy", lambda x, y: x != 2)
    m.relate("y follows x", "xy", lambda x, y: x != 1 or y == 1)
    m.relate("z follows y", "yz", lambda y, z: y != 1 or z == 1)
    m.relate("z avoids x", "xz", lambda x, z: x != 1 or z != 1)
    assert rule_what_if(m) is True
    (step,) = m.log
    assert (step.var, step.value) == ("x", 2)


# --- sudoku ---------------------------------------------------------------


def test_sudoku_model_shape():
    model, _ = sudoku.compile_puzzle((example("sudoku_5_9x9.txt")).read_text())
    assert model.num_literals == 81 * 9
    assert len(model.constraints) == 81 + 3 * 81
    assert model.chosen("r1c6") == 8
    assert model.chosen("r1c1") is None


def test_sudoku_solves_to_a_valid_grid():
    model, puzzle = sudoku.compile_puzzle((example("sudoku_5_9x9.txt")).read_text())
    grid = puzzle.grid
    result = Solver(model).solve()
    assert result.solved

    rows = [[result.assignment[sudoku.cell_name(r, c)] for c in range(9)] for r in range(9)]
    full = list(range(1, 10))
    assert all(sorted(row) == full for row in rows)
    assert all(sorted(rows[r][c] for r in range(9)) == full for c in range(9))
    assert all(
        sorted(rows[br * 3 + r][bc * 3 + c] for r in range(3) for c in range(3)) == full
        for br in range(3)
        for bc in range(3)
    )
    # every given survived
    assert all(grid[r][c] in (0, rows[r][c]) for r in range(9) for c in range(9))


def _before(rule: str) -> tuple[Rule, ...]:
    names = [r.name for r in DEFAULT_RULES]
    return DEFAULT_RULES[: names.index(rule)]


FISH = r"(\d) once in (row|col) \d+"  # a digit in one line; \1 digit, \2 row or col
LINE = r"once in \2 \d+"  # the same digit in another line of the same kind
HOUSE = r"\d once in [a-z]+ [\d,]+"  # any digit in any row, column or box

# file, the rule it needs, and the deduction pattern it must show
GRADED = [
    ("sudoku_17_9x9_pointing.txt", "subsumption", r"once in box"),
    (
        "sudoku_21_9x9_naked_pair.txt",
        "cover2",
        r"^r\dc\d holds one digit, r\dc\d holds one digit use up",
    ),
    ("sudoku_19_9x9_hidden_pair.txt", "cover2", rf"^{HOUSE}, {HOUSE} use up r\dc\d holds"),
    ("sudoku_22_9x9_xwing.txt", "cover2", rf"^{FISH}, \1 {LINE} use up \1 once in (?!\2)"),
    (
        "sudoku_28_9x9_swordfish.txt",
        "cover3",
        rf"^{FISH}, \1 {LINE}, \1 {LINE} use up \1 once in (?!\2)",
    ),
    ("sudoku_33_9x9_chains.txt", "chains", r"holds, by a chain of"),
]


@pytest.mark.parametrize("name, rule, pattern", GRADED)
def test_graded_sudoku_shows_its_pattern(name, rule, pattern):
    model, _ = sudoku.compile_puzzle((example(name)).read_text())
    assert Solver(model).solve().solved
    assert any(s.rule == rule and re.search(pattern, s.reason) for s in model.log)


@pytest.mark.parametrize("name, rule, pattern", GRADED)
def test_graded_sudoku_stalls_without_its_rule(name, rule, pattern):
    model, _ = sudoku.compile_puzzle((example(name)).read_text())
    result = Solver(model, _before(rule)).solve()
    assert not result.solved and result.contradiction is None


def test_sudoku_rejects_a_malformed_grid():
    with pytest.raises(ValueError):
        sudoku.parse("1 2 3\n4 5 6")
    with pytest.raises(ValueError, match="4 or 9"):
        sudoku.parse("\n".join([". " * 5] * 5))
    with pytest.raises(ValueError, match="go up to 4"):
        sudoku.parse("5 . . .\n. . . .\n. . . .\n. . . .")


def test_mini_sudoku_has_two_by_two_boxes():
    model, puzzle = sudoku.compile_puzzle((example("sudoku_1_4x4.txt")).read_text())
    grid = puzzle.grid
    boxes = [c for c in model.constraints if c.family == "each digit once per box"]
    assert len(grid) == 4 and len(boxes) == 4 * 4
    assert all(len(c.literals) == 4 for c in boxes)
    assert Solver(model).solve().solved


def test_jigsaw_boxes_and_x_diagonals_are_houses():
    jigsaw = sudoku.parse((example("sudoku_20_6x6_jigsaw.txt")).read_text())
    assert jigsaw.size == 6 and jigsaw.jigsaw and not jigsaw.extra_houses()
    boxes = [cells for family, _, cells in jigsaw.houses() if family == "box"]
    assert len(boxes) == 6 and all(len(cells) == 6 for cells in boxes)
    x = sudoku.parse((example("sudoku_8_9x9_x.txt")).read_text())
    assert not x.jigsaw and x.extra_houses() == {
        "x": [(i, i) for i in range(9)],
        "y": [(i, 8 - i) for i in range(9)],
    }


def test_x_sudoku_is_unique_only_because_of_its_diagonals():
    text = (example("sudoku_8_9x9_x.txt")).read_text()
    assert len(bruteforce.solutions(text)) == 1
    plain = text[: text.index("# The two diagonals")]
    assert len(bruteforce.solutions(plain)) == 2
    model, _ = sudoku.compile_puzzle(text)
    Solver(model).solve()
    assert any("extra house" in s.reason for s in model.log)


def test_nrc_sudoku_extra_boxes_are_houses_it_needs():
    text = (example("sudoku_6_9x9_nrc.txt")).read_text()
    puzzle = sudoku.parse(text)
    extra = puzzle.extra_houses()
    assert sorted(extra) == ["a", "b", "c", "d"]
    assert extra["a"] == [(r, c) for r in range(1, 4) for c in range(1, 4)]
    assert len(bruteforce.solutions(text)) == 1
    plain = text[: text.index("Extra:")]
    assert len(bruteforce.solutions(plain)) == 2


def test_extra_houses_must_have_n_cells():
    text = "Givens:\n" + ". . . .\n" * 4 + "Extra:\na a . .\na . . .\n. . . .\n. . . .\n"
    with pytest.raises(ValueError, match="do not have 4 cells"):
        sudoku.parse(text)
    shared = "Extra:\nab a . .\na b . .\na b . .\n. b . .\n"
    assert len(sudoku.parse(text[: text.index("Extra")] + shared).extra_houses()["b"]) == 4


@pytest.mark.parametrize(
    "boxes, problem",
    [
        ("a a b b\na a b b\nc c d d\nc c d", "not 4x4"),
        ("a a a b\na a b b\nc c d d\nc c d d", "4 boxes of 4 cells"),
    ],
)
def test_jigsaw_boxes_must_tile_the_grid(boxes, problem):
    text = "Givens:\n" + ". . . .\n" * 4 + "Boxes:\n" + boxes + "\n"
    with pytest.raises(ValueError, match=problem):
        sudoku.parse(text)


# --- murdoku --------------------------------------------------------------


@pytest.fixture
def prrrdoku1():
    text = example("prrrdoku1.txt").read_text()
    return load_board_layout(text), cli.load(text, "murdoku").model


def test_people_are_the_variables(prrrdoku1):
    board, model = prrrdoku1
    assert sorted(model.variables) == sorted(board.people)
    # 7 people x 43 free squares
    assert len(board.free) == 49 - 6
    assert model.num_literals == 7 * 43


def test_prrrdoku1_candidate_lists_after_late_reveal_board_change(prrrdoku1):
    """The region tweak removes r4c2 from Tjitske's next-to candidates."""
    board, model = prrrdoku1
    open_sq = {p: [str(s) for s in sqs] for p, sqs in murdoku.open_squares(board, model).items()}
    assert open_sq["Tim"] == ["r1c1", "r2c2", "r3c1"]
    assert open_sq["Tjitske"] == ["r5c1", "r6c2"]
    assert open_sq["Jos"] == ["r1c4", "r1c5", "r2c4", "r3c4", "r3c5", "r3c6"]
    assert open_sq["Pip"] == ["r1c6", "r1c7", "r2c6", "r2c7", "r4c7", "r5c7"]


def test_prrrdoku1_reaches_the_published_solution(prrrdoku1):
    _, model = prrrdoku1
    result = Solver(model).solve()
    assert result.solved
    assert {p: str(sq) for p, sq in result.assignment.items()} == {
        "Tim": "r1c1",
        "Jos": "r2c4",
        "Anna": "r3c6",
        "Pip": "r4c7",
        "Otto": "r5c5",
        "Tjitske": "r6c2",
        "Vladimir": "r7c3",
    }


def test_vladimir_shares_his_region_with_exactly_tjitske(prrrdoku1):
    """The puzzle's actual question."""
    board, model = prrrdoku1
    result = Solver(model).solve()
    assert result.solved
    vlad_region = board.region_of(result.assignment["Vladimir"])
    company = [
        p
        for p, sq in result.assignment.items()
        if p != "Vladimir" and board.region_of(sq) == vlad_region
    ]
    assert company == ["Tjitske"]
    assert board.region_names[vlad_region] == "kampeerplek"


def test_one_person_per_row_and_column(prrrdoku1):
    board, model = prrrdoku1
    result = Solver(model).solve()
    squares = list(result.assignment.values())
    assert sorted(s.row for s in squares) == list(range(board.size))
    assert sorted(s.col for s in squares) == list(range(board.size))


def test_nobody_stands_on_an_object(prrrdoku1):
    board, model = prrrdoku1
    result = Solver(model).solve()
    assert not set(result.assignment.values()) & board.blocked


def _one_region_board(
    size: int, people: list[str], objects: list[murdoku.BoardObject] | None = None
) -> murdoku.Board:
    """A size x size board that is all region 'a', called 'here'."""
    grid = [["a"] * size for _ in range(size)]
    return murdoku.Board(size, grid, {"a": "here"}, objects or [], people)


def test_objects_declare_kind_and_standable_objects_are_on_targets():
    text = """Size: 3
Regions:
a: room
Grid:
a a a
a a a
a a a
Objects:
wall: blocking r1c1
rug: standable r2c1 r2c2
chair: standable r3c1
chair: standable r3c3
People:
A
B
"""
    board, _, _ = _murdoku(text)
    rug_squares = {murdoku.Square(1, 0), murdoku.Square(1, 1)}

    assert board.blocked == {murdoku.Square(0, 0)}
    assert board.squares_of(["chair"]) == {murdoku.Square(2, 0), murdoku.Square(2, 2)}
    model = _compile_murdoku(board, (), _statements("A on object:rug"))
    assert {model.value_of(lit) for lit in model.options("A")} == rug_squares

    blocked_target = _compile_murdoku(board, (), _statements("A on object:wall"))
    assert blocked_target.options("A") == []


def test_object_kind_is_required_and_each_footprint_is_connected():
    base = """Size: 3
Regions:
a: room
Grid:
a a a
a a a
a a a
Objects:
rug: standable r1c1 r1c2
People:
A
"""
    with pytest.raises(ValueError, match="kind"):
        _murdoku(base.replace("rug: standable", "rug:"))
    with pytest.raises(ValueError, match="connected"):
        _murdoku(base.replace("r1c1 r1c2", "r1c1 r3c3"))
    with pytest.raises(ValueError, match="Furniture: is no longer supported"):
        _murdoku(base.replace("Objects:", "Furniture:"))


def test_object_footprints_cannot_overlap_or_change_kind():
    text = """Size: 2
Regions:
a: room
Grid:
a a
a a
Objects:
wall: blocking r1c1
mat: standable r1c1
People:
A
B
"""
    with pytest.raises(ValueError, match="overlap"):
        _murdoku(text)

    conflicting = text.replace("mat: standable r1c1", "wall: standable r2c2")
    with pytest.raises(ValueError, match="conflicting kinds"):
        _murdoku(conflicting)


def test_people_count_cannot_exceed_board_size():
    with pytest.raises(ValueError):
        _one_region_board(3, ["one", "two", "three", "four"])


def test_sparse_board_allows_empty_rows_and_columns():
    board = _one_region_board(4, ["Ada", "Ben", "Vic"])
    model = murdoku.compile_board(board)
    line_rules = [rule for rule in murdoku.board_rules(board) if rule.about[0] in {"row", "col"}]
    assert len(model.variables) == 3
    assert len(line_rules) == 8
    assert all(rule.kind is Kind.AT_MOST_ONE for rule in line_rules)


def test_sparse_murdoku_mystery_example_solves_unique_murderer():
    text = (example("murdoku_sparse_mystery.txt")).read_text()
    board = load_board_layout(text)
    model = cli.load(text, "murdoku").model
    result = Solver(model).solve()
    (expected,) = bruteforce.solutions(text, "murdoku", limit=2)

    assert result.solved and result.assignment == expected
    assert {person: str(square) for person, square in result.assignment.items()} == {
        "Mara": "r1c2",
        "Nico": "r2c3",
        "Ria": "r4c4",
        "Tomas": "r5c5",
    }
    victim_region = board.region_of(result.assignment["Tomas"])
    companions = [
        person
        for person, square in result.assignment.items()
        if person != "Tomas" and board.region_of(square) == victim_region
    ]
    assert companions == ["Ria"]
    assert len({square.row for square in result.assignment.values()}) == 4
    assert len({square.col for square in result.assignment.values()}) == 4


def test_area_tags_cover_disconnected_regions_and_tagged_clues():
    text = """Size: 2
Regions:
a: island
b: sea
Grid:
a b
b a
AreaTags:
water: island sea
islands: island
Hatched:
islands
People:
A
B
Clues:
A in tag:islands
A dir:areas B = 0
"""
    board, _, _ = _murdoku(text)
    solutions = bruteforce.solutions(text, limit=3)

    assert board.area_tags == {"water": ["island", "sea"], "islands": ["island"]}
    assert board.hatched == {"a"}
    assert len(solutions) == 2
    assert all(
        board.region_of(solution["A"]) == board.region_of(solution["B"]) == "a"
        for solution in solutions
    )


def test_beside_does_not_cross_an_overlay_area_boundary_with_shared_tag():
    text = """Size: 3
Regions:
a: water
b: island
Grid:
a b a
a b a
a b a
AreaTags:
water_areas: water island
Objects:
post: blocking r2c2
People:
A
B
Clues:
A beside object:post
"""
    board, rules, clues = _murdoku(text)
    model = _compile_murdoku(board, rules, clues)
    options = {model.value_of(lit) for lit in model.options("A")}

    assert options == {murdoku.Square(0, 1), murdoku.Square(2, 1)}
    assert board.region_ids(["water"]) == {"a"}
    assert board.tagged_region_ids(["water_areas"]) == {"a", "b"}


def test_rules_can_restrict_people_by_area_tag():
    text = """Size: 2
Regions:
a: island
b: sea
Grid:
a b
b a
AreaTags:
water: island
People:
A
B
Rules:
A in tag:water
not (B in tag:water)
"""
    board, rules, clues = _murdoku(text)
    model = _compile_murdoku(board, rules, clues)

    assert {model.value_of(lit) for lit in model.options("A")} == {
        murdoku.Square(0, 0),
        murdoku.Square(1, 1),
    }
    assert {model.value_of(lit) for lit in model.options("B")} == {
        murdoku.Square(0, 1),
        murdoku.Square(1, 0),
    }


def test_legacy_groups_section_is_rejected():
    text = """Size: 2
Regions:
a: island
Grid:
a a
a a
Groups:
water: island
People:
A
B
"""
    with pytest.raises(ValueError, match="Groups: is no longer supported"):
        _murdoku(text)


def test_area_tags_and_board_rules_restrict_people():
    text = "\n".join(
        [
            "Size: 4",
            "Regions:",
            "a: village",
            "b: noble",
            "Grid:",
            "b b a a",
            "b a a a",
            "a a b a",
            "a a a b",
            "People:",
            "Anna",
            "Betsy",
            "Eli",
            "AreaTags:",
            "noble_areas: noble",
            "Rules:",
            "Anna in tag:noble_areas",
            "not (Betsy in tag:noble_areas)",
            "",
        ]
    )
    board, rules, clues = _murdoku(text)
    model = _compile_murdoku(board, rules, clues)
    assert board.area_tags == {"noble_areas": ["noble"]}
    assert all(board.region_of(model.value_of(lit)) == "b" for lit in model.options("Anna"))
    assert all(board.region_of(model.value_of(lit)) != "b" for lit in model.options("Betsy"))
    assert len(model.options("Eli")) == len(board.free)


def test_exactly_one_noblewoman_one_row_above_eli():
    board = _one_region_board(4, ["Anna", "Betsy", "Eli", "Dean"])
    condition = parse_statement("exactly 1 of (Eli dir:down Anna = 1; Eli dir:down Betsy = 1)")
    square = murdoku.Square
    assert holds(
        condition,
        board,
        {"Anna": square(0, 0), "Eli": square(1, 1), "Betsy": square(2, 2)},
        {},
    )
    assert holds(
        condition,
        board,
        {"Anna": square(0, 0), "Eli": square(3, 1), "Betsy": square(2, 2)},
        {},
    )
    assert not holds(
        condition,
        board,
        {"Anna": square(0, 0), "Eli": square(2, 1), "Betsy": square(3, 2)},
        {},
    )


def test_relations_prunes_a_whole_relation_in_one_step():
    m = Model()
    _variable(m, "a", (1, 2, 3, 4))
    _variable(m, "b", (1, 2, 3, 4))
    m.relate("a below 2 and b above 3", "ab", lambda a, b: a < 2 and b > 3)
    assert rule_relations(m) is True
    assert [m.value_of(lit) for lit in m.options("a")] == [1]
    assert [m.value_of(lit) for lit in m.options("b")] == [4]
    assert rule_relations(m) is False


def _plain(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


def test_render_crosses_out_squares_nobody_can_reach():
    board = _one_region_board(2, ["A", "B"])
    model = murdoku.compile_board(board)
    sq = murdoku.Square
    model.eliminate(model.literal("A", sq(0, 0)), "test", "gone")
    rows = _plain(murdoku.render(board, model, "t")).splitlines()[3:5]
    assert [row.split() for row in rows] == [["1", ".", "."], ["2", ".", "."]]
    steps_from = len(model.log)
    model.eliminate(model.literal("B", sq(0, 0)), "test", "gone")
    drawn = murdoku.render(board, model, "t", model.log[steps_from:])
    assert _plain(drawn).splitlines()[3].split() == ["1", "x", "."]
    assert "3 of 4 empty squares still possible" in _plain(drawn)
    assert re.search(r"B\s+-1\s+3 left", _plain(drawn))


def test_parse_square_rejects_garbage():
    assert parse_square("R2C5") == murdoku.Square(1, 4)
    with pytest.raises(ValueError):
        parse_square("r2x5")


@pytest.mark.parametrize("name", [p.name for p in all_examples()])
def test_every_step_is_logged_under_its_rule_name(name):
    """Narration groups steps by rule, so the names in the log must match the ladder."""
    text = (example(name)).read_text()
    model = cli.load(text, cli.detect(text)).model
    fired: list[tuple[str, set[str]]] = []
    Solver(model).solve(on_step=lambda rule, steps: fired.append((rule, {s.rule for s in steps})))
    assert fired
    for rule, logged in fired:
        assert logged == {rule}


# --- prrrdoku 2 and 3 -----------------------------------------------------


def _load(name):
    text = example(name).read_text()
    return load_board_layout(text), cli.load(text, "murdoku").model


def _open(board, model):
    return {p: [str(s) for s in sqs] for p, sqs in murdoku.open_squares(board, model).items()}


def test_prrrdoku2_candidate_lists_match_the_document():
    board, model = _load("prrrdoku2.txt")
    open_sq = _open(board, model)
    assert open_sq["Tim"] == ["r1c2", "r2c1", "r2c3", "r3c2"]
    assert open_sq["Tjitske"] == ["r5c2", "r6c1", "r6c3", "r7c2"]
    assert open_sq["Otto"] == ["r5c6", "r6c5", "r6c7", "r7c6"]
    assert open_sq["Luna"] == ["r7c4", "r8c3", "r8c5", "r9c4"]


def test_prrrdoku2_region_borders_match_the_document():
    """'De speeltuin grenst aan het klimgebied, de keukenwinkel, het cafe en de kampeerplek.'"""
    board, _ = _load("prrrdoku2.txt")
    speeltuin = board.region_id("speeltuin")
    touching = {
        name for rid, name in board.region_names.items() if board.regions_touch(speeltuin, rid)
    }
    assert touching == {"klimgebied", "keukenwinkel", "cafe", "kampeerplek"}


def test_prrrdoku3_candidate_lists_after_late_reveal_board_change():
    """The connected-region redesign retains the late-reveal candidate lists."""
    board, model = _load("prrrdoku3.txt")
    open_sq = _open(board, model)
    assert open_sq["Tjitske"] == ["r4c1", "r5c2"]
    assert open_sq["Jos"] == ["r1c2", "r1c3", "r3c4", "r3c5", "r8c3", "r8c4"]
    assert open_sq["Tim"] == ["r1c6", "r3c6", "r6c7", "r6c9", "r7c6", "r9c6"]
    assert len(open_sq["Anna"]) == 8
    assert "r2c5" in open_sq["Anna"]
    assert len(open_sq["Luna"]) == 19


def test_prrrdoku3_bankastraat_is_connected():
    board, _ = _load("prrrdoku3.txt")
    region = board.region_id("bankastraat")
    cells = {
        (row, col)
        for row in range(board.size)
        for col in range(board.size)
        if board.regions[row][col] == region
    }
    reached = {next(iter(cells))}
    pending = list(reached)
    while pending:
        row, col = pending.pop()
        for neighbor in ((row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)):
            if neighbor in cells and neighbor not in reached:
                reached.add(neighbor)
                pending.append(neighbor)
    assert reached == cells


PUBLISHED = {
    "prrrdoku2.txt": (
        {
            "Jos": "r1c4",
            "Pip": "r2c8",
            "Tim": "r3c2",
            "Anna": "r4c7",
            "Vladimir": "r5c5",
            "Tjitske": "r6c1",
            "Otto": "r7c6",
            "Luna": "r8c3",
            "Mao": "r9c9",
        },
        "cafe",
        ["Otto"],
    ),
    "prrrdoku3.txt": (
        {
            "Anna": "r1c4",
            "Mao": "r2c9",
            "Tim": "r3c6",
            "Vladimir": "r4c5",
            "Tjitske": "r5c2",
            "Otto": "r6c7",
            "Luna": "r7c1",
            "Jos": "r8c3",
            "Pip": "r9c8",
        },
        "moestuin",
        ["Tim"],
    ),
}


@pytest.mark.parametrize("name", sorted(PUBLISHED))
def test_later_prrrdokus_reach_the_published_solution(name):
    solution, vlad_region, company = PUBLISHED[name]
    board, model = _load(name)
    result = Solver(model).solve()
    assert result.solved
    assert {p: str(sq) for p, sq in result.assignment.items()} == solution
    region = board.region_of(result.assignment["Vladimir"])
    assert board.region_names[region] == vlad_region
    assert [
        p
        for p, sq in result.assignment.items()
        if p != "Vladimir" and board.region_of(sq) == region
    ] == company


def test_prrrdoku2_still_needs_what_if():
    """The clue replacement preserves the answer and late reveal, but needs what-if."""
    _, model = _load("prrrdoku2.txt")
    result = Solver(model, _before("what_if")).solve()
    assert not result.solved and result.contradiction is None


def test_prrrdoku3_still_needs_what_if():
    _, model = _load("prrrdoku3.txt")
    result = Solver(model, _before("what_if")).solve()
    assert not result.solved and result.contradiction is None


def _chain_model(weak_by_relation: bool) -> Model:
    """A1 or A2, B1 or B2, T1 or T2; A2 and B1 exclude each other, and T1
    excludes both A1 and B2. Chain: A1 false, A2 true, B1 false, B2 true."""
    m = Model()
    lits = {(v, i): m.literal(v, i) for v in "ABT" for i in (1, 2)}
    for v in "ABT":
        m.constrain(f"{v} one", Kind.EXACTLY_ONE, [lits[v, 1], lits[v, 2]], defines=v)
    if weak_by_relation:
        m.relate("not A2 with B1", ("A", "B"), lambda a, b: (a, b) != (2, 1))
    else:
        m.constrain("A2 or B1", Kind.AT_MOST_ONE, [lits["A", 2], lits["B", 1]])
    m.constrain("A1 or T1", Kind.AT_MOST_ONE, [lits["A", 1], lits["T", 1]])
    m.constrain("B2 or T1", Kind.AT_MOST_ONE, [lits["B", 2], lits["T", 1]])
    return m


@pytest.mark.parametrize("weak_by_relation", [False, True])
def test_chains_rule_out_what_excludes_both_ends(weak_by_relation):
    m = _chain_model(weak_by_relation)
    assert not rule_relations(m) and not rule_subsumption(m)
    assert rule_chains(m)
    (step,) = m.log
    assert (step.var, step.value, step.asserted) == ("T", 1, False)
    assert step.chain == (("A", 1), ("A", 2), ("B", 1), ("B", 2))
    assert step.sources == ("A one", "not A2 with B1" if weak_by_relation else "A2 or B1", "B one")


def test_follow_chain_refuses_a_broken_chain():
    m = _chain_model(False)
    a1, a2, b1, b2 = (m.literal(v, i) for v, i in (("A", 1), ("A", 2), ("B", 1), ("B", 2)))
    assert not follow_chain(m, [a1, b1, a2, b2])
    assert not m.log


def test_standable_objects_can_be_stood_on_and_blocking_objects_cannot():
    sq = murdoku.Square
    board = _one_region_board(
        2,
        ["A", "B"],
        [
            murdoku.BoardObject("rock", "blocking", (sq(0, 0),)),
            murdoku.BoardObject("bank", "standable", (sq(1, 0), sq(1, 1))),
        ],
    )
    assert board.free == [sq(0, 1), sq(1, 0), sq(1, 1)]
    model = compile_statements(board, _statements("A on object:bank"))
    assert sorted(model.value_of(lit) for lit in model.options("A")) == [sq(1, 0), sq(1, 1)]


def test_edge_items_and_point_objects_expose_touched_cells():
    text = """Size: 3
Regions:
a: west
b: east
Grid:
a b a
a b a
a b a
People:
A
B
 C
EdgeItems:
gate: door r1c1 r1c2
gate: door r2c1 r2c2
window: window r3c3
PointObjects:
critter: r2.5c2.5
Clues:
A on edge_item:gate
B on edge_item:window
C on point_object:critter
"""
    board, rules, clues = _murdoku(text)
    square = murdoku.Square

    assert len(board.edge_items) == 3
    assert board.edge_item_cells(["gate"]) == {
        square(0, 0),
        square(0, 1),
        square(1, 0),
        square(1, 1),
    }
    assert board.edge_item_cells(["window"]) == {square(2, 2)}
    assert board.point_object_cells(["critter"]) == {
        square(1, 1),
        square(1, 2),
        square(2, 1),
        square(2, 2),
    }
    assert len(board.free) == 9
    assert {sq for sq in board.free if holds(clues[1], board, {"B": sq}, {})} == {square(2, 2)}
    assert {
        sq for sq in board.free if holds(clues[0], board, {"A": sq}, {})
    } == board.edge_item_cells(["gate"])
    assert {
        sq for sq in board.free if holds(clues[2], board, {"C": sq}, {})
    } == board.point_object_cells(["critter"])
    rendered = _plain(murdoku.render(board, _compile_murdoku(board, rules, clues), "t"))
    assert "edge items: gate door r1c1 r1c2, gate door r2c1 r2c2, window window r3c3" in rendered
    assert "point objects: critter r2.5c2.5 r2c2 r2c3 r3c2 r3c3" in rendered


def test_named_cell_marks_can_overlap_and_filter_occupants():
    text = """Size: 2
Regions:
a: room
Grid:
a a
a a
People:
A
B
Marks:
quiet: r1c1 r1c2
social: r1c2
Clues:
A on mark:quiet
not (B on mark:social)
"""
    board, rules, clues = _murdoku(text)
    model = _compile_murdoku(board, rules, clues)

    assert board.mark_names == {"quiet", "social"}
    assert board.mark_cells(["quiet", "social"]) == {
        murdoku.Square(0, 0),
        murdoku.Square(0, 1),
    }
    assert len(board.free) == 4
    assert {model.value_of(lit) for lit in model.options("A")} == board.mark_cells(["quiet"])
    assert murdoku.Square(0, 1) not in {model.value_of(lit) for lit in model.options("B")}
    rendered = _plain(murdoku.render(board, model, "marks"))
    assert "marks: quiet r1c1 r1c2, social r1c2" in rendered


def test_person_attributes_drive_uniqueness_and_role_membership():
    text = """Size: 3
Regions:
a: room
Grid:
a a a
a a a
a a a
People:
Ada
Ben
Cal
Attributes:
glasses: Ada
Roles:
scout: 1
RoleEligibility:
scout: attribute:glasses
Rules:
every attribute:glasses is role:scout
every role:scout is attribute:glasses
Clues:
Ada is attribute:glasses
not Ben is attribute:glasses
count attribute:glasses = 1
"""
    board, rules, clues = _murdoku(text)
    assert board.attributes["glasses"] == frozenset({"Ada"})
    assert board.pronouns == {}
    assert board.roles[0].eligible_people == frozenset({"Ada"})

    solutions = bruteforce.solutions(text, "murdoku", limit=10)
    assert solutions
    assert all(solution[board.role_variable("Ada", "scout")] for solution in solutions)
    assert all(
        not solution[board.role_variable(person, "scout")]
        for solution in solutions
        for person in ("Ben", "Cal")
    )

    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, solutions)

    repeated = text.replace("glasses: Ada", "glasses: Ada Ben")
    with pytest.raises(ValueError, match="comparison has no feasible value"):
        bruteforce.solutions(repeated, "murdoku", limit=2)


@pytest.mark.parametrize(
    "selector",
    [
        "Ben",
        "attribute:bearded",
        "role:bandit",
        "area:east",
        "tag:inside",
        "object_kind:standable",
        "object:chair",
        "mark:seat",
    ],
)
@pytest.mark.parametrize("role_is_known", [False, True])
def test_alone_with_quantified_targets_match_brute_force(selector, role_is_known):
    known_role = "Ben is role:bandit\n" if role_is_known else ""
    if selector == "Ben":
        companion_predicate = "Ben in area of Ada"
    elif selector.startswith(("attribute:", "role:")):
        companion_predicate = f"every ((people except Ada) in area of Ada) is {selector}"
    else:
        relation = "in" if selector.startswith(("area:", "tag:")) else "on"
        companion_predicate = f"every ((people except Ada) in area of Ada) {relation} {selector}"
    clue = f"count (people in area of Ada) = 1 + 1 and {companion_predicate}"
    text = f"""Size: 3
Regions:
a: west
b: east
Grid:
a b b
a b b
a b b
People:
Ada
Ben
Attributes:
bearded: Ben
AreaTags:
inside: east
Objects:
chair: standable r1c2
Roles:
bandit: any
Marks:
seat: r1c2
Rules:
{known_role}Clues:
{clue}
"""
    solutions = bruteforce.solutions(text, "murdoku", limit=20)
    assert solutions
    board, rules, clues = _murdoku(text)
    assert all(_statement_holds(clues[0], board, solution) for solution in solutions)
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, solutions)


def test_row_column_area_corner_adjacency_and_mark_set_semantics_match_brute_force():
    text = """Size: 3
Regions:
a: kitchen
b: hall
Grid:
a a b
a b b
b b b
People:
Ada
Ben
Cal
Marks:
quiet: r2c3
social: r3c3
Clues:
Ada in rows:2
Ada in area:kitchen
not (Ben in rows:1)
not (Ben in columns:1)
Cal in columns:3
not (Cal on mark:quiet,social)
Ada dir:areas Ben = 1
"""
    board, rules, clues = _murdoku(text)
    square = murdoku.Square
    assert holds(clues[0], board, {"Ada": square(1, 0)}, {})
    assert not holds(clues[0], board, {"Ada": square(0, 0)}, {})
    assert holds(clues[1], board, {"Ada": square(1, 0)}, {})
    assert not holds(clues[1], board, {"Ada": square(1, 1)}, {})
    corners = {square(0, 0), square(0, 2), square(2, 0), square(2, 2)}
    assert square(0, 0) in corners and square(1, 0) not in corners
    assert holds(clues[6], board, {"Ada": square(1, 0), "Ben": square(2, 1)}, {})
    assert not holds(clues[5], board, {"Cal": square(1, 2)}, {})
    assert not holds(clues[5], board, {"Cal": square(2, 2)}, {})
    assert holds(clues[5], board, {"Cal": square(0, 2)}, {})
    assert holds(clues[5], board, {"Cal": square(0, 1)}, {})

    solutions = bruteforce.solutions(text, "murdoku", limit=10)
    assert len(solutions) == 1
    (solution,) = solutions
    assert solution["Ada"] == square(1, 0)
    assert solution["Ben"] == square(2, 1)
    assert solution["Cal"] == square(0, 2)
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, solutions)


def test_touches_accepts_a_mark_target_and_stays_distinct_from_on_the_mark():
    """`touches X mark:<name>` is beside any cell of the mark, in any area.

    A mark is a property of its squares rather than furniture in one area, so it
    counts across an area border; standing on a marked square is not "next to" it.
    """
    text = """Size: 3
Regions:
a: room
b: yard
Grid:
a a a
a a a
b b b
People:
Ada
Ben
Cal
Marks:
special: r2c2
Clues:
Ada touches mark:special
not (Ben touches mark:special)
Cal on mark:special
"""
    board, _, clues = _murdoku(text)
    square = murdoku.Square
    assert all(
        holds(clues[0], board, {"Ada": square(*position)}, {})
        for position in ((0, 1), (1, 0), (1, 2), (2, 1))
    )
    assert not holds(clues[0], board, {"Ada": square(1, 1)}, {})
    assert not holds(clues[0], board, {"Ada": square(0, 0)}, {})
    assert holds(clues[1], board, {"Ben": square(1, 1)}, {})
    assert not holds(clues[1], board, {"Ben": square(0, 1)}, {})
    assert holds(clues[2], board, {"Cal": square(1, 1)}, {})
    assert not holds(clues[2], board, {"Cal": square(0, 1)}, {})


def test_touches_a_mark_agrees_with_the_independent_brute_force():
    text = """Size: 3
Regions:
a: room
b: yard
Grid:
a a a
a a a
b b b
People:
Ada
Ben
Cal
Marks:
special: r2c2
Clues:
Ada touches mark:special
Ben in rows:1
Cal in columns:1
"""
    board, rules, clues = _murdoku(text)
    solutions = bruteforce.solutions(text, "murdoku", limit=10)
    assert solutions
    for solution in solutions:
        assert holds(clues[0], board, solution, {})
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, solutions)


def test_busiest_and_quietest_area_clues_agree_with_the_brute_force():
    most_clue = (
        "every ?b in (areas except area:Bravo): count (people in ?b) < count (people in area:Bravo)"
    )
    least_clue = (
        "every ?b in (area of free cells except area:Alpha): "
        "count (people in ?b) > count (people in area:Alpha)"
    )
    text = f"""Size: 5
Regions:
a: Alpha
b: Bravo
c: Charlie
Grid:
a a a b b
a a b b b
a b b b b
c c c c c
c c c c c
People:
Ada
Ben
Cal
Dot
Eve
Clues:
{most_clue}
{least_clue}
"""
    board, rules, clues = _murdoku(text)
    placements = bruteforce.solutions(text, "murdoku", limit=20)
    assert placements
    bravo, charlie, alpha = (
        board.region_id("Bravo"),
        board.region_id("Charlie"),
        board.region_id("Alpha"),
    )
    for placement in placements:
        assert all(_statement_holds(statement, board, placement) for statement in clues)
        counts = {
            region: sum(board.region_of(square) == region for square in placement.values())
            for region in board.region_ids(list(board.region_names.values()))
        }
        assert (counts[bravo], counts[charlie], counts[alpha]) == (3, 2, 0)
    # Bravo holding three people cannot also be the quietest area.
    contradiction_clue = (
        "every ?b in (area of free cells except area:Bravo): "
        "count (people in ?b) > count (people in area:Bravo)"
    )
    contradiction = text.replace(most_clue, contradiction_clue)
    assert not bruteforce.solutions(contradiction, "murdoku", limit=1)
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, placements)


def test_area_population_capacity_solves_samen_onderweg_without_what_if():
    """Issue #224: the count rule finds the human argument, so no case split."""
    text = (example("japan-2-samen-onderweg.txt")).read_text()
    board = load_board_layout(text)
    model = cli.load(text, "murdoku").model
    fired: list[str] = []
    rules = tuple(rule for rule in DEFAULT_RULES if rule.name != "what_if")
    result = Solver(model, rules).solve(lambda name, steps: fired.append(name))

    assert result.solved
    assert set(result.assignment) == set(board.people)
    assert "count" in fired
    assert "what_if" not in fired
    okinawa = board.region_id("Okinawa")
    assert all(board.region_of(square) != okinawa for square in result.assignment.values())


@pytest.mark.parametrize(
    "clue",
    [
        (
            "every ?b in (areas except area:Alpha): "
            "count (people in ?b) < count (people in area:Alpha)"
        ),
        (
            "count (people in area:Bravo) = count (people in area:Alpha) and "
            "every ?b in (areas except area:Alpha,area:Bravo): "
            "count (people in ?b) < count (people in area:Alpha)"
        ),
        (
            "every ?b in (area of free cells except area:Alpha): "
            "count (people in ?b) > count (people in area:Alpha)"
        ),
        (
            "count (people in area:Bravo) = count (people in area:Alpha) and "
            "every ?b in (area of free cells except area:Alpha,area:Bravo): "
            "count (people in ?b) > count (people in area:Alpha)"
        ),
    ],
)
def test_area_population_compilation_matches_every_brute_force_placement(clue):
    text = f"""Size: 3
Regions:
a: Alpha
b: Bravo
c: Charlie
Grid:
a c c
c b c
c a c
People:
Ada
Ben
Clues:
{clue}
"""
    board, rules, clues = _murdoku(text)
    expected = {
        tuple(placement[person] for person in board.people)
        for placement in bruteforce.solutions(text, "murdoku", limit=1000)
    }
    model = _compile_murdoku(board, rules, clues)
    rules = (Rule("single", rule_single), Rule("count", rule_count))
    for squares in product(board.free, repeat=len(board.people)):
        if len({square.row for square in squares}) < len(squares):
            continue
        if len({square.col for square in squares}) < len(squares):
            continue
        candidate = model.clone()
        try:
            for person, square in zip(board.people, squares, strict=True):
                candidate.assign(candidate.literal(person, square), "test", "fixed placement")
            accepted = Solver(candidate, rules).solve().solved
        except Contradiction:
            accepted = False
        assert accepted == (squares in expected), (clue, squares)


def test_both_area_population_clues_take_multiple_areas():
    most_clue = (
        "every ?b in (areas except area:Bravo): count (people in ?b) < count (people in area:Bravo)"
    )
    least_clue = (
        "every ?b in (area of free cells except area:Alpha): "
        "count (people in ?b) > count (people in area:Alpha)"
    )
    base = f"""Size: 5
Regions:
a: Alpha
b: Bravo
c: Charlie
Grid:
a a a b b
a a b b b
a b b b b
c c c c c
c c c c c
People:
Ada
Ben
Cal
Dot
Eve
Clues:
{most_clue}
{least_clue}
"""
    square = murdoku.Square
    bravo_tie = {
        "Ada": square(0, 0),  # Alpha
        "Ben": square(0, 3),  # Bravo
        "Cal": square(1, 3),  # Bravo
        "Dot": square(3, 0),  # Charlie
        "Eve": square(4, 1),  # Charlie
    }
    quiet_tie = {
        "Ada": square(0, 0),  # Alpha
        "Ben": square(0, 3),  # Bravo
        "Cal": square(1, 3),  # Bravo
        "Dot": square(2, 2),  # Bravo
        "Eve": square(3, 0),  # Charlie
    }
    tied_bravo = (
        "count (people in area:Charlie) = count (people in area:Bravo) and "
        "every ?b in (areas except area:Bravo,area:Charlie): "
        "count (people in ?b) < count (people in area:Bravo)"
    )
    tied_alpha = (
        "count (people in area:Charlie) = count (people in area:Alpha) and "
        "every ?b in (area of free cells except area:Alpha,area:Charlie): "
        "count (people in ?b) > count (people in area:Alpha)"
    )
    for old, new, placement in (
        (
            most_clue,
            tied_bravo,
            bravo_tie,
        ),
        (
            least_clue,
            tied_alpha,
            quiet_tie,
        ),
    ):
        text = base.replace(old, new)
        board, _, clues = _murdoku(text)
        assert _statement_holds(clues[0], board, placement)


@pytest.mark.parametrize("section", ["Rules", "Clues"])
@pytest.mark.parametrize("kind", ["most_populated", "least_populated"])
@pytest.mark.parametrize("targets", ["area:Blocked", "area:Alpha area:Blocked"])
def test_area_population_with_blocked_areas_matches_independent_search(section, kind, targets):
    selected = ",".join(targets.split())
    target_area = targets.split()[-1].removeprefix("area:")
    if kind == "most_populated":
        statement = (
            f"every ?b in (areas except {selected}): "
            "count (people in ?b) < count (people in area:"
            f"{target_area})"
        )
    else:
        statement = (
            f"every ?b in (area of free cells except {selected}): "
            "count (people in ?b) > count (people in area:"
            f"{target_area})"
        )
    text = f"""Size: 2
Regions:
a: Alpha
b: Blocked
Grid:
a b
a a
Objects:
rock: blocking r1c2
People:
Ada
{section}:
{statement}
"""
    board, rules, clues = _murdoku(text)
    expected = {solution["Ada"] for solution in bruteforce.solutions(text, "murdoku", limit=10)}
    model = _compile_murdoku(board, rules, clues)
    for square in board.free:
        candidate = model.clone()
        candidate.assign(candidate.literal("Ada", square), "test", "fixed placement")
        assert Solver(candidate).solve().solved == (square in expected)


@pytest.mark.parametrize("kind", ["most_populated", "least_populated"])
def test_area_population_ignores_unnamed_areas_without_free_squares(kind):
    statement = (
        "every ?b in (areas except area:Alpha): count (people in ?b) < count (people in area:Alpha)"
        if kind == "most_populated"
        else "every ?b in (area of free cells except area:Alpha): "
        "count (people in ?b) > count (people in area:Alpha)"
    )
    text = f"""Size: 2
Regions:
a: Alpha
b: Blocked
Grid:
a b
a a
Objects:
rock: blocking r1c2
People:
Ada
Clues:
{statement}
"""
    board, rules, clues = _murdoku(text)
    placements = bruteforce.solutions(text, "murdoku", limit=10)
    assert len(placements) == 3
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, placements)


def test_population_tie_wording_preserves_both_areas_and_the_comparison():
    from csp.story import clue_texts

    one = """Size: 2
Language: nl
Regions:
a: Alpha
b: Bravo
Grid:
a b
a b
People:
Ada
Ben
Clues:
"""
    one += (
        "every ?b in (area of free cells except area:Alpha): "
        "count (people in ?b) > count (people in area:Alpha)\n"
    )
    tie = one.replace(
        "every ?b in (area of free cells except area:Alpha):",
        "count (people in area:Bravo) = count (people in area:Alpha) and "
        "every ?b in (area of free cells except area:Alpha,area:Bravo):",
    )
    assert clue_texts(one) == [
        "Gebied Alpha heeft minder personen dan ieder ander gebied met een vrij vakje."
    ]
    (caption,) = clue_texts(tie)
    assert "Alpha" in caption and "Bravo" in caption
    assert "evenveel personen" in caption and "minder personen dan" in caption


def test_touching_a_mark_wording_names_the_marked_set():
    from csp.story import clue_texts

    text = """Size: 2
Language: nl
Regions:
a: kamer
Grid:
a a
a a
People:
Ada
Ben
Words:
vak: het vak
Marks:
vak: r1c1
Clues:
Ada touches mark:vak
"""
    assert clue_texts(text) == ["Ada is rakend aan een vakje met de markering het vak."]


def test_mark_names_cells_and_conditions_are_validated():
    base = """Size: 2
Regions:
a: room
Grid:
a a
a a
People:
A
B
"""
    with pytest.raises(ValueError, match="off the grid"):
        _murdoku(base + "Marks:\nquiet: r1c3\n")
    with pytest.raises(ValueError, match="defined more than once"):
        _murdoku(base + "Marks:\nquiet: r1c1\nquiet: r2c2\n")
    with pytest.raises(ValueError, match="use alone or not_alone"):
        _murdoku(base + "Marks:\nquiet: r1c1 ; crowded\n")

    board, _, _ = _murdoku(base + "Marks:\nquiet: r1c1\n")
    with pytest.raises(ValueError, match="unknown mark"):
        compile_statements(board, _statements("A on mark:missing"))


def test_mark_occupant_conditions_are_conditional_and_match_brute_force():
    text = """Size: 2
Regions:
a: room
Grid:
a a
a a
People:
A
B
Marks:
quiet: r1c1 ; alone
social: r1c2 ; not_alone
Clues:
A on mark:social
not (B on mark:quiet)
"""
    (expected,) = bruteforce.solutions(text, "murdoku", limit=10)
    board, rules, clues = _murdoku(text)
    model = _compile_murdoku(board, rules, clues)
    result = Solver(model).solve()
    quiet = board.mark_cells(["quiet"])

    assert result.solved
    assert {person: result.assignment[person] for person in board.people} == expected
    assert not set(expected.values()) & quiet
    for step in model.log:
        if step.var not in board.people:
            continue
        if step.asserted:
            assert expected[step.var] == step.value, step
        else:
            assert expected[step.var] != step.value, step


def test_triggered_alone_mark_allows_other_regions_to_be_occupied():
    text = """Size: 2
Regions:
a: room
b: garden
Grid:
a b
a b
People:
A
B
Marks:
quiet: r1c1 ; alone
plain: r2c2
Clues:
A on mark:quiet
not (B in area:room)
"""
    (expected,) = bruteforce.solutions(text, "murdoku", limit=5)
    board, rules, clues = _murdoku(text)
    result = Solver(_compile_murdoku(board, rules, clues)).solve()

    assert result.solved
    assert {person: result.assignment[person] for person in board.people} == expected
    assert expected["A"] == murdoku.Square(0, 0)
    assert expected["B"] == murdoku.Square(1, 1)


def test_mark_occupant_conditions_only_count_the_marked_logical_area():
    text = """Size: 4
Regions:
a: room
b: garden
Grid:
a a b b
a a b b
a a b b
a a b b
People:
A
B
C
Marks:
quiet: r1c1 ; alone
social: r2c1 ; not_alone
"""
    board, _, _ = _murdoku(text)
    model = murdoku.compile_board(board)
    square = murdoku.Square

    def valid(positions):
        candidate = model.clone()
        try:
            for person, position in zip(board.people, positions, strict=True):
                candidate.assign(candidate.literal(person, position), "test", "fixed placement")
            return Solver(candidate).solve().solved
        except Contradiction:
            return False

    assert not valid((square(0, 0), square(1, 1), square(2, 2)))
    assert valid((square(0, 0), square(1, 2), square(2, 3)))
    assert valid((square(0, 1), square(1, 0), square(2, 2)))
    assert valid((square(1, 0), square(0, 1), square(2, 2)))
    assert not valid((square(1, 0), square(0, 2), square(2, 3)))
    assert valid((square(0, 0), square(1, 3), square(3, 2)))


def test_edge_item_geometry_is_validated():
    base = """Size: 3
Regions:
a: west
b: east
Grid:
a b a
a b a
a b a
People:
A
B
"""
    with pytest.raises(ValueError, match="two neighboring cells"):
        _murdoku(base + "EdgeItems:\ngate: door r1c1\n")
    with pytest.raises(ValueError, match="one inside cell"):
        _murdoku(base + "EdgeItems:\nwindow: window r1c1 r1c2\n")
    with pytest.raises(ValueError, match="neighboring cells"):
        _murdoku(base + "EdgeItems:\ngate: door r1c1 r3c2\n")
    with pytest.raises(ValueError, match="area boundary"):
        _murdoku(base + "EdgeItems:\ngate: door r1c1 r2c1\n")
    with pytest.raises(ValueError, match="no longer supported"):
        _murdoku(base + "CornerObjects:\ncritter: r1c1 r1c2 r2c1 r2c2\n")
    with pytest.raises(ValueError, match="bad point object"):
        _murdoku(base + "PointObjects:\ncritter: r1c1 r1c2 r2c1 r2c2\n")
    with pytest.raises(ValueError, match="half steps"):
        _murdoku(base + "PointObjects:\ncritter: r1.25c1.5\n")
    with pytest.raises(ValueError, match="cell centre"):
        _murdoku(base + "PointObjects:\ncritter: r2c2\n")
    with pytest.raises(ValueError, match="off the board"):
        _murdoku(base + "PointObjects:\ncritter: r4.5c1.5\n")
    with pytest.raises(ValueError, match="off the board"):
        _murdoku(base + "PointObjects:\ncritter: r0c1.5\n")
    with pytest.raises(ValueError, match="overlaps another item"):
        _murdoku(base + "EdgeItems:\ncritter: window r1c1\nPointObjects:\ncritter: r1.5c1.5\n")


@pytest.mark.parametrize(
    "anchor, cells",
    [
        ("r2.5c2.5", {(1, 1), (1, 2), (2, 1), (2, 2)}),  # interior vertex
        ("r0.5c1.5", {(0, 0), (0, 1)}),  # vertex on the top edge
        ("r3.5c2.5", {(2, 1), (2, 2)}),  # vertex on the bottom edge
        ("r1.5c0.5", {(0, 0), (1, 0)}),  # vertex on the left edge
        ("r2.5c3.5", {(1, 2), (2, 2)}),  # vertex on the right edge
        ("r0.5c0.5", {(0, 0)}),  # board corners
        ("r0.5c3.5", {(0, 2)}),
        ("r3.5c0.5", {(2, 0)}),
        ("r3.5c3.5", {(2, 2)}),
        ("r1.5c2", {(0, 1), (1, 1)}),  # middle of an inner cell side
        ("r2c1.5", {(1, 0), (1, 1)}),
        ("r3.5c2", {(2, 1)}),  # middle of an outer cell side
        ("r2c0.5", {(1, 0)}),
    ],
)
def test_point_objects_touch_the_cells_around_their_anchor(anchor, cells):
    text = f"""Size: 3
Regions:
a: west
b: east
Grid:
a b a
a b a
a b a
People:
A
PointObjects:
critter: {anchor}
Clues:
A on point_object:critter
"""
    board, _, clues = _murdoku(text)
    touched = {murdoku.Square(row, col) for row, col in cells}

    assert board.point_object_cells(["critter"]) == touched
    assert {sq for sq in board.free if holds(clues[0], board, {"A": sq}, {})} == touched
    not_on = parse_statement("not (A on point_object:critter)")
    assert {sq for sq in board.free if not holds(not_on, board, {"A": sq}, {})} == touched


def test_king_distance_excludes_sides_and_corners_across_areas():
    from csp.murdoku_expression_file import load_expression_board
    from csp.murdoku_lower import compile_statements

    text = """Size: 4
Language: nl
Regions:
a: west
b: east
Grid:
a a b b
a a b b
a a b b
a a b b
Objects:
pot: blocking r2c2
People:
A
Clues:
A dir:king object:pot >= 2
"""
    board, rules, clues = load_expression_board(text)
    model = compile_statements(board, clues, rules=rules)
    far = {(sq.row, sq.col) for sq in board.free if max(abs(sq.row - 1), abs(sq.col - 1)) >= 2}

    assert board.region_of(murdoku.Square(0, 2)) != board.region_of(murdoku.Square(1, 1))
    remaining = {model.value_of(literal) for literal in model.options("A")}
    assert {(sq.row, sq.col) for sq in remaining} == far
    assert {
        (solution["A"].row, solution["A"].col)
        for solution in bruteforce.solutions(text, "murdoku", limit=20)
    } == far
    assert story.clue_texts(text) == [
        "A staat op een koningsstapafstand van een vakje van de pot (afstand minstens 2)."
    ]


def test_on_point_object_crosses_area_boundaries():
    text = """Size: 3
Regions:
a: west
b: east
Grid:
a b a
a b a
a b a
People:
A
PointObjects:
mouse: r0.5c1.5
"""
    board, _, _ = _murdoku(text)
    square = murdoku.Square
    condition = parse_statement("A on point_object:mouse")

    assert board.region_of(square(0, 0)) != board.region_of(square(0, 1))
    assert holds(condition, board, {"A": square(0, 0)}, {})
    assert holds(condition, board, {"A": square(0, 1)}, {})
    assert not holds(condition, board, {"A": square(1, 0)}, {})


def test_next_to_objects_stays_in_area_but_edge_items_cross_boundaries():
    square = murdoku.Square
    board = murdoku.Board(
        2,
        [["west", "east"], ["west", "east"]],
        {"west": "west", "east": "east"},
        [murdoku.BoardObject("lamp", "blocking", (square(0, 0),))],
        ["A", "B"],
        edge_items=[murdoku.EdgeItem("gate", "door", (square(1, 0), square(1, 1)))],
    )
    object_condition, door_condition = _statements("A beside object:lamp", "B on edge_item:gate")

    assert holds(object_condition, board, {"A": square(1, 0)}, {})
    assert not holds(object_condition, board, {"A": square(0, 1)}, {})
    assert holds(door_condition, board, {"B": square(1, 0)}, {})
    assert holds(door_condition, board, {"B": square(1, 1)}, {})


def test_next_to_uses_orthogonal_neighbors_within_the_same_area():
    text = """Size: 3
Regions:
west: western_room
east: eastern_room
Grid:
west west east
west west east
west west east
Objects:
lamp: blocking r2c2
People:
A
Clues:
A beside object:lamp
"""
    board, _, clues = _murdoku(text)
    square = murdoku.Square

    assert {
        candidate for candidate in board.free if holds(clues[0], board, {"A": candidate}, {})
    } == {
        square(0, 1),
        square(1, 0),
        square(2, 1),
    }


def test_not_on_excludes_a_standable_object_set():
    sq = murdoku.Square
    board = _one_region_board(
        3,
        ["A", "B", "C"],
        [murdoku.BoardObject("chair", "standable", (sq(0, 0), sq(0, 1)))],
    )
    model = compile_statements(board, _statements("not (A on object:chair)"))
    chair = board.squares_of(["chair"])
    assert all(model.value_of(lit) not in chair for lit in model.options("A"))


def test_only_on_standable_object_excludes_everyone_else_from_the_set():
    sq = murdoku.Square
    board = _one_region_board(
        3,
        ["A", "B", "C"],
        [murdoku.BoardObject("bed", "standable", (sq(0, 0), sq(0, 1)))],
    )
    model = compile_statements(board, _statements("(people on object:bed) = A"))
    bed = board.squares_of(["bed"])
    assert {model.value_of(lit) for lit in model.options("A")} == bed
    assert all(
        model.value_of(lit) not in bed for person in ("B", "C") for lit in model.options(person)
    )


def test_in_corner_filters_to_the_four_grid_corners():
    board = _one_region_board(4, ["A", "B", "C"])
    assert {square for square in board.free if square.row in {0, 3} and square.col in {0, 3}} == {
        murdoku.Square(0, 0),
        murdoku.Square(0, 3),
        murdoku.Square(3, 0),
        murdoku.Square(3, 3),
    }


def test_left_of_can_require_an_exact_column_gap():
    board = _one_region_board(4, ["A", "B", "C", "D"])
    model = compile_statements(board, _statements("A dir:left B = 1"))
    (relation,) = model.relations
    assert relation.holds(murdoku.Square(0, 0), murdoku.Square(1, 1))
    assert not relation.holds(murdoku.Square(0, 0), murdoku.Square(1, 2))


def test_knight_move_and_shared_object_names():
    sq = murdoku.Square
    board = _one_region_board(
        3,
        ["A", "B", "C"],
        [
            murdoku.BoardObject("koffer", "blocking", (sq(0, 0),)),
            murdoku.BoardObject("koffer", "blocking", (sq(2, 2),)),
        ],
    )
    model = compile_statements(board, _statements("A dir:knight object:koffer"))
    reachable = sorted(model.value_of(lit) for lit in model.options("A"))
    assert reachable == [sq(0, 1), sq(1, 0), sq(1, 2), sq(2, 1)]
    with pytest.raises(ValueError):
        compile_statements(board, _statements("A beside object:suitcase"))


def test_furthest_is_strict():
    board = _one_region_board(2, ["A", "B"])
    statement = parse_statement("A dir:furthest B")
    assert holds(statement, board, {"A": murdoku.Square(0, 0), "B": murdoku.Square(1, 1)}, {})
    board = _one_region_board(3, ["A", "B", "C"])
    sq = murdoku.Square
    assert holds(statement, board, {"A": sq(0, 0), "B": sq(2, 2), "C": sq(1, 1)}, {})
    assert not holds(statement, board, {"A": sq(0, 2), "B": sq(2, 2), "C": sq(2, 0)}, {})


def test_unknown_region_name_is_rejected():
    board = _one_region_board(2, ["A", "B"])
    with pytest.raises(ValueError):
        compile_statements(board, _statements("A in area:nowhere"))


def test_not_beside_rules_out_the_squares_beside_a_thing():
    sq = murdoku.Square
    board = _one_region_board(
        3, ["A", "B", "C"], [murdoku.BoardObject("vaas", "blocking", (sq(1, 1),))]
    )
    model = compile_statements(board, _statements("not (A beside object:vaas)"))
    left = sorted(model.value_of(lit) for lit in model.options("A"))
    assert left == [sq(0, 0), sq(0, 2), sq(2, 0), sq(2, 2)]


def test_counting_clue_parses_its_parts():
    statement = parse_statement("exactly 1 of (A dir:left B; A dir:up B)")
    board = _one_region_board(3, ["A", "B", "C"])
    assert holds(statement, board, {"A": murdoku.Square(0, 0), "B": murdoku.Square(2, 0)}, {})


def test_counting_clue_holds_when_exactly_n_parts_do():
    sq = murdoku.Square
    board = _one_region_board(3, ["A", "B", "C"])
    statement = parse_statement("exactly 1 of (A dir:left B; A dir:up B)")
    model = compile_statements(board, [statement])
    (rel,) = model.relations
    assert rel.variables == ("A", "B")
    assert rel.holds(sq(1, 0), sq(0, 2))  # left of, not above
    assert not rel.holds(sq(0, 0), sq(2, 2))  # both
    assert not rel.holds(sq(2, 2), sq(0, 0))  # neither


def test_counting_clue_about_one_person_filters_at_compile_time():
    sq = murdoku.Square
    board = _one_region_board(2, ["A", "B"], [murdoku.BoardObject("vaas", "blocking", (sq(0, 0),))])
    clue = parse_statement("exactly 1 of (A beside object:vaas; not (A beside object:vaas))")
    model = compile_statements(board, [clue])
    assert not model.relations and len(model.options("A")) == 3


@pytest.mark.parametrize(
    "expression",
    [
        "exactly x of (A dir:left B)",
        "exactly 1 of (A dir:left B;)",
        "exactly 1 of (A dir:left B; A dir:)",
    ],
)
def test_exactly_rejects_malformed_native_statements(expression):
    with pytest.raises(ValueError):
        parse_statement(expression)


@pytest.mark.parametrize("role_is_known", [False, True])
def test_quantified_position_relation_can_target_a_role(role_is_known):
    known_role = "Ben is role:guide\n" if role_is_known else ""
    text = f"""Size: 3
Regions:
a: room
Grid:
a a a
a a a
a a a
People:
Ada
Ben
Roles:
guide: any
Rules:
{known_role}Clues:
some role:guide dir:down Ada = 1
"""
    solutions = bruteforce.solutions(text, "murdoku", limit=10)
    assert solutions
    board, rules, clues = _murdoku(text)
    assert all(solution["Ada"].row < solution["Ben"].row for solution in solutions)
    assert all(solution[board.role_variable("Ben", "guide")] for solution in solutions)

    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    assert murdoku.role_statuses(board, model)[("Ben", "guide")] is True
    _assert_logged_steps_preserve_solutions(model, solutions)


def test_numeric_region_ids_still_read():
    """Ids are just tokens: older files numbered their regions."""
    text = (example("prrrdoku1.txt")).read_text()
    numbered = text.replace("\na: ", "\n0: ").replace("\nb: ", "\n1: ")
    numbered = re.sub(
        r"(?m)^([a-f] )+[a-f]$",
        lambda m: m[0].replace("a", "0").replace("b", "1"),
        numbered,
    )
    board = load_board_layout(numbered)
    assert board.region_names["0"] == "klimgebied"
    assert board.region_of(murdoku.Square(0, 3)) == "1"


# --- calcudoku -----------------------------------------------------------


# file, the rule it needs
CALCUDOKUS = [
    ("calcudoku_1_4x4.txt", "relations"),
    ("calcudoku_3_6x6.txt", "relations"),
    ("calcudoku_4_6x6.txt", "cover2"),
    ("calcudoku_12_6x6.txt", "what_if"),
    ("calcudoku_11_7x7.txt", "cover3"),
]


@pytest.mark.parametrize("name, rule", CALCUDOKUS)
def test_calcudoku_solution_obeys_every_rule(name, rule):
    """A property check: Latin square, and every cage makes its target."""
    text = (example(name)).read_text()
    model, puzzle = calcudoku.compile_puzzle(text)
    result = Solver(model).solve()
    assert result.solved
    n = puzzle.size
    grid = [[result.assignment[calcudoku.cell_name((r, c))] for c in range(n)] for r in range(n)]
    assert all(sorted(row) == list(range(1, n + 1)) for row in grid)
    assert all(sorted(col) == list(range(1, n + 1)) for col in zip(*grid, strict=True))
    assert all(cage.holds([grid[r][c] for r, c in cage.cells]) for cage in puzzle.cages)


@pytest.mark.parametrize("name, rule", [c for c in CALCUDOKUS if c[1] != "relations"])
def test_calcudoku_stalls_without_its_rule(name, rule):
    model, _ = calcudoku.compile_puzzle((example(name)).read_text())
    result = Solver(model, _before(rule)).solve()
    assert not result.solved and result.contradiction is None


@pytest.mark.parametrize(
    "grid, cages, problem",
    [
        ("a a\nb b", "a: 3+", "no rule for cages"),
        ("a a\nb b", "a: 3+\nb: 3+\nc: 1", "not on the grid"),
        ("a b\nb a", "a: 3+\nb: 3+", "not one connected piece"),
        ("a a\nb c", "a: 1-\nb: 1\nc: 2/x", "bad rule"),
        ("a a\na b", "a: 2-\nb: 1", "needs exactly two cells"),
        ("a a\nb c", "a: 3\nb: 1\nc: 2", "need an operator"),
    ],
)
def test_calcudoku_rejects_malformed_files(grid, cages, problem):
    with pytest.raises(ValueError, match=problem):
        calcudoku.parse(f"Size: 2\nGrid:\n{grid}\nCages:\n{cages}\n")


def test_cage_arithmetic():
    cage = calcudoku.Cage
    assert cage(2, "/", ((0, 0), (0, 1))).holds([3, 6])
    assert cage(2, "/", ((0, 0), (0, 1))).holds([6, 3])
    assert not cage(2, "/", ((0, 0), (0, 1))).holds([4, 6])
    assert cage(3, "-", ((0, 0), (0, 1))).holds([1, 4])
    assert cage(24, "x", ((0, 0), (0, 1), (1, 0))).holds([2, 3, 4])


def test_cli_detects_calcudoku():
    text = (example("calcudoku_1_4x4.txt")).read_text()
    assert cli.detect(text) == "calcudoku"
    assert cli.main([str(example("calcudoku_1_4x4.txt"))]) == 0


# --- futoshiki ------------------------------------------------------------


def test_futoshiki_solution_obeys_every_sign_and_needs_chains():
    text = (example("futoshiki_3_5x5.txt")).read_text()
    assert cli.detect(text) == "futoshiki"
    model, puzzle = futoshiki.compile_puzzle(text)
    assert len(model.relations) == len(puzzle.signs) == 8
    result = Solver(model).solve()
    assert result.solved
    value = {
        (r, c): result.assignment[futoshiki.cell_name((r, c))] for r in range(5) for c in range(5)
    }
    assert all(value[s.smaller] < value[s.larger] for s in puzzle.signs)
    model, _ = futoshiki.compile_puzzle(text)
    stalled = Solver(model, _before("chains")).solve()
    assert not stalled.solved and stalled.contradiction is None


def test_futoshiki_signs_read_either_way_round():
    text = "Grid:\n" + ". . . .\n" * 4 + "Signs:\nr1c2 > r1c1\nr2c1 < R3C1\n"
    puzzle = futoshiki.parse(text)
    assert [(s.smaller, s.larger) for s in puzzle.signs] == [((0, 0), (0, 1)), ((1, 0), (2, 0))]
    assert puzzle.sign_between == {((0, 0), (0, 1)): "<", ((1, 0), (2, 0)): "<"}


@pytest.mark.parametrize(
    "grid, signs, problem",
    [
        (". . . .\n" * 3, "", "4x4 to 9x9"),
        (". . . .\n" * 3 + ". . . 5\n", "", "expected 1-4"),
        (". . . .\n" * 4, "r1c1 < r2c2", "not between neighbouring"),
        (". . . .\n" * 4, "r4c4 < r4c5", "off the grid"),
        (". . . .\n" * 4, "r1c1 = r1c2", "bad sign"),
    ],
)
def test_futoshiki_rejects_malformed_files(grid, signs, problem):
    with pytest.raises(ValueError, match=problem):
        futoshiki.parse(f"Grid:\n{grid}Signs:\n{signs}\n")


# --- brute force ----------------------------------------------------------


@pytest.mark.parametrize("name", [p.name for p in all_examples()])
def test_every_example_is_unique_and_the_engine_finds_it(name):
    text = (example(name)).read_text()
    (expected,) = bruteforce.solutions(text)
    result = Solver(cli.load(text, cli.detect(text)).model).solve()
    assert result.solved
    shared = result.assignment.keys() & expected.keys()
    assert {variable: result.assignment[variable] for variable in shared} == {
        variable: expected[variable] for variable in shared
    }


@pytest.mark.parametrize("name", [p.name for p in all_examples()])
def test_no_step_ever_contradicts_the_brute_force_solution(name):
    """Every placement is right and every elimination removes a wrong value,
    compile time included: the soundness contract, checked step by step."""
    text = (example(name)).read_text()
    (expected,) = bruteforce.solutions(text)
    model = cli.load(text, cli.detect(text)).model
    Solver(model).solve()
    for step in model.log:
        if step.var not in expected:
            continue  # Hidden count helpers are checked by complete-solution model validation.
        assert (step.value == expected[step.var]) == step.asserted, step


def test_bruteforce_never_touches_the_engine():
    """Its whole point is independence: no import from csp.core, directly."""
    import ast

    package = Path(bruteforce.__file__).parent
    for source in package.glob("*.py"):
        tree = ast.parse(source.read_text())
        imported = {
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module is not None
        }
        imported |= {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        assert not {m for m in imported if m.endswith("core")}, source.name


@pytest.mark.parametrize(
    "kind, text, count",
    [
        ("calcudoku", "Size: 2\nGrid:\na a\nb b\nCages:\na: 3+\nb: 3+\n", 2),
        ("calcudoku", "Size: 2\nGrid:\na a\nb b\nCages:\na: 4+\nb: 3+\n", 0),
        ("murdoku", "Size: 2\nRegions:\na: here\nGrid:\na a\na a\nPeople:\nA\nB\n", 4),
        ("sudoku", "\n".join(["5 5 . . . . . . ."] + [". " * 9] * 8), 0),
        ("futoshiki", "Grid:\n" + ". . . .\n" * 4 + "Signs:\n", 5),
        ("futoshiki", "Grid:\n" + ". . . .\n" * 4 + "Signs:\nr1c1 < r1c2\nr1c2 < r1c1\n", 0),
    ],
)
def test_bruteforce_reports_non_unique_and_impossible_puzzles(kind, text, count):
    assert len(bruteforce.solutions(text, kind, limit=5)) == count


def test_bruteforce_sudoku_stops_at_the_limit():
    empty = "\n".join([". " * 9] * 9)
    assert len(bruteforce.solutions(empty, "sudoku", limit=3)) == 3


@pytest.mark.parametrize("name", ["murdoku_1_first_case.txt", "sudoku_1_4x4.txt"])
@pytest.mark.parametrize("show_model", [False, True])
def test_cli_nosolution_prints_only_the_start(name, show_model, monkeypatch, capsys):
    def unexpected(*args, **kwargs):
        pytest.fail("puzzle-only output must not run the solver")

    monkeypatch.setattr(cli.Solver, "solve", unexpected)
    options = ["--show-model"] if show_model else []
    assert cli.main([str(example(name)), "--nosolution", *options]) == 0
    output = capsys.readouterr().out
    assert "Start" in output
    assert "Solved" not in output
    assert ("The model" in output) == show_model


def test_cli_nosolution_accepts_a_puzzle_the_rules_cannot_solve(tmp_path, monkeypatch, capsys):
    puzzle = tmp_path / "empty.txt"
    puzzle.write_text("Givens:\n" + ". . . .\n" * 4)
    assert cli.main([str(puzzle)]) == 1
    assert "needs a rule beyond" in capsys.readouterr().out

    def unexpected(*args, **kwargs):
        pytest.fail("puzzle-only output must not run the solver")

    monkeypatch.setattr(cli.Solver, "solve", unexpected)
    assert cli.main([str(puzzle), "--nosolution"]) == 0
    assert "Start" in capsys.readouterr().out


@pytest.mark.parametrize(
    "option",
    [
        "--brute-force",
        "--explain",
        "--grade",
        "--require-forward",
        "--track-person",
        "--verbose",
        "--step",
        "--export",
    ],
)
def test_cli_nosolution_rejects_solving_options(option, tmp_path, capsys):
    extra = {
        "--track-person": ["Vladimir"],
        "--export": [str(tmp_path / "site")],
    }.get(option, [])
    with pytest.raises(SystemExit) as error:
        cli.main([str(example("prrrdoku1.txt")), "--nosolution", option, *extra])
    assert error.value.code == 2
    assert f"--nosolution cannot be combined with {option}" in capsys.readouterr().err
    assert not (tmp_path / "site").exists()


def test_cli_nosolution_allows_lint(monkeypatch, capsys):
    def unexpected(*args, **kwargs):
        pytest.fail("lint must not run the solver")

    monkeypatch.setattr(cli.Solver, "solve", unexpected)
    assert cli.main([str(example("murdoku_1_first_case.txt")), "--lint", "--nosolution"]) == 0
    assert capsys.readouterr().out


def test_cli_brute_force_exit_codes(tmp_path, capsys):
    assert cli.main([str(example("prrrdoku2.txt")), "--brute-force"]) == 0
    assert "unique solution" in capsys.readouterr().out
    two = tmp_path / "two.txt"
    two.write_text("Size: 2\nGrid:\na a\nb b\nCages:\na: 3+\nb: 3+\n")
    assert cli.main([str(two), "--brute-force"]) == 1
    assert "more than one solution" in capsys.readouterr().out


def test_cli_lint_reports_missing_icons_unreachable_areas_and_unused_roles(tmp_path, capsys):
    puzzle = tmp_path / "lint.txt"
    puzzle.write_text(
        """Size: 2
Regions:
a: room
b: attic
Grid:
a b
a b
Objects:
zeppelin: blocking r1c2 r2c2
People:
A
Roles:
unused: any
"""
    )

    assert cli.main([str(puzzle), "--lint"]) == 0
    output = capsys.readouterr().out
    assert "missing icon for zeppelin" in output
    assert "area attic is fully blocked" in output
    assert "role unused is declared but unused" in output


def test_cli_lint_reports_invalid_declarations_as_errors(tmp_path, capsys):
    puzzle = tmp_path / "invalid.txt"
    puzzle.write_text(
        """Size: 2
Regions:
a: room
Grid:
a a
a a
People:
A
Objects:
rock: blocking r1c3
"""
    )

    assert cli.main([str(puzzle), "--lint"]) == 1
    assert "lint error in invalid.txt" in capsys.readouterr().err


def test_cli_require_forward_rejects_a_stalled_puzzle(tmp_path, capsys):
    puzzle = tmp_path / "stalled.txt"
    puzzle.write_text(
        """Size: 2
Regions:
a: room
Grid:
a a
a a
People:
Ada
"""
    )

    assert cli.main([str(puzzle), "--require-forward"]) == 1
    assert "does not solve using forward rules without what_if" in capsys.readouterr().err


def test_cli_tracks_murdoku_person_candidates(capsys):
    assert cli.main([str(example("prrrdoku1.txt")), "--track-person", "Vladimir"]) == 0
    out = capsys.readouterr().out
    assert "tracked Vladimir:" in out
    assert "region-overlap companions:" in out
    assert "tracked Vladimir: r7c3 (kampeerplek)" in out


@pytest.mark.parametrize("name", ["prrrdoku1.txt", "prrrdoku2.txt", "prrrdoku3.txt"])
def test_prrrdokus_keep_vladimir_open_until_last(name):
    text = example(name).read_text()
    board = load_board_layout(text)
    model = cli.load(text, "murdoku").model
    placements = []
    before_last = []

    def inspect_open_target():
        remaining_people = [
            person
            for person in board.people
            if person != "Vladimir" and model.chosen(person) is None
        ]
        if model.chosen("Vladimir") is None and remaining_people:
            squares, companions = murdoku.track_person_candidates(board, model, "Vladimir")
            before_last.append((len(squares), len(companions)))

    inspect_open_target()

    def on_step(rule, steps):
        assigned = [step.var for step in steps if step.asserted and step.var in board.people]
        placements.extend(assigned)
        if "Vladimir" in assigned:
            assert assigned == ["Vladimir"]
            assert all(
                model.chosen(person) is not None for person in board.people if person != "Vladimir"
            )
        else:
            inspect_open_target()

    result = Solver(model).solve(on_step=on_step)
    assert result.solved
    assert placements[-1] == "Vladimir"
    assert before_last
    assert all(
        square_count > 1 and companion_count > 1 for square_count, companion_count in before_last
    )
    squares, companions = murdoku.track_person_candidates(board, model, "Vladimir")
    assert len(squares) == 1
    assert len(companions) == 1


# --- model report ---------------------------------------------------------


def test_report_describes_prrrdoku1_as_the_engine_sees_it():
    _, model = _load("prrrdoku1.txt")
    text = report.describe(model)
    assert "7 variables, 301 literals, 64 constraints, 4 relations." in text
    assert re.search(r"each square holds at most one person\s+AT_MOST_ONE\s+43\s+7", text)
    assert "Every literal sits in exactly 4 constraints." in text
    assert re.search(r"clue 1\s+40 ruled out", text)
    assert re.search(r"clue 5\s+12 of 86", text)
    assert all(re.search(rf"\d\. {rule.name}\s", text) for rule in DEFAULT_RULES)
    assert re.search(
        r"cover2\s+Find covers whose inner constraints guarantee `2` additional\s+truths", text
    )


def test_report_describes_count_constraints_and_reifiers():
    model = Model()
    first = model.literal("person_a", "west")
    second = model.literal("person_b", "west")
    empty = model.literal("west_empty", True)
    model.constrain(
        "west occupancy",
        Kind.COUNT,
        [first, second],
        allowed_counts={0, 2},
        reified_by=empty,
        family="area occupancy",
    )

    text = report.describe(model)

    assert "COUNT (1 here):" in text
    assert "COUNT {0, 2}" in text
    assert "allowed counts 0, 2; reified by west_empty=True" in text


def test_report_shows_known_and_unknown_role_membership():
    text = """Size: 2
Regions:
a: room
Grid:
a a
a a
People:
A
B
Roles:
bandit: any
Rules:
A is role:bandit
"""
    board, rules, clues = _murdoku(text)
    text = report.describe(_compile_murdoku(board, rules, clues))

    assert "Role membership (2):" in text
    assert "A has role bandit: present" in text
    assert "B has role bandit: unknown" in text


def test_report_groups_unlabelled_constraints_by_name():
    m = Model()
    lits = _variable(m, "x", (1, 2, 3))
    m.constrain("pair 1", Kind.AT_MOST_ONE, lits[:2])
    m.constrain("pair 2", Kind.AT_MOST_ONE, lits[1:])
    assert re.search(r"pair #\s+AT_MOST_ONE\s+2\s+2", report.describe(m))


def test_report_leaves_the_model_untouched():
    model, _ = sudoku.compile_puzzle((example("sudoku_22_9x9_xwing.txt")).read_text())
    before = (len(model.log), model.assignment(), [model.options(v) for v in model.variables])
    report.describe(model)
    assert before == (
        len(model.log),
        model.assignment(),
        [model.options(v) for v in model.variables],
    )


def test_grade_is_the_hardest_rung_used():
    assert report.grade(["single", "cover2", "relations", "single"]) == "cover2"
    assert report.grade([]) == "none"
    assert report.rules_used(["single", "cover2", "single"]) == (
        "rules used: single 2, cover2 1; grade: cover2"
    )


def test_beyond_deduction_is_exactly_the_top_rung_of_the_ladder():
    # `what_if` is the fallback, so it is the last rung of the ladder.
    assert report.DEFAULT_RULES[-1].name == "what_if"
    assert report.beyond_deduction(["single", "what_if"])
    assert report.beyond_deduction(["what_if"])
    assert not report.beyond_deduction(["single", "cover2", "relations"])
    assert not report.beyond_deduction([])


@pytest.mark.parametrize(
    "name, grade",
    [
        ("sudoku_5_9x9.txt", "single"),
        ("sudoku_17_9x9_pointing.txt", "subsumption"),
        ("sudoku_28_9x9_swordfish.txt", "cover3"),
        ("sudoku_33_9x9_chains.txt", "chains"),
        ("prrrdoku2.txt", "what_if"),
        ("prrrdoku3.txt", "what_if"),
    ],
)
def test_cli_grade_prints_only_the_grade(name, grade, capsys):
    assert cli.main([str(example(name)), "--grade"]) == 0
    assert capsys.readouterr().out == f"{grade}\n"


def test_show_model_explains_and_does_not_solve(capsys):
    assert cli.main([str(example("sudoku_5_9x9.txt")), "--show-model"]) == 0
    out = capsys.readouterr().out
    assert "each digit once per box" in out
    assert "How the solver will run" in out
    assert "Solved" not in out
    assert max(len(line) for line in out.split("Start", 1)[1].splitlines()) <= report.WIDTH


def test_show_model_reports_empty_domain(tmp_path, capsys):
    puzzle = tmp_path / "repro.txt"
    puzzle.write_text(
        "Size: 2\nRegions:\na: room\nGrid:\na a\na a\nPeople:\nAda\nBen\n"
        "Clues:\nAda in rows:1\nnot Ada in rows:1\n"
    )
    assert cli.main([str(puzzle), "--show-model"]) == 0
    out = capsys.readouterr().out
    assert "Invalid model: contradiction" in out
    assert "Ada" in out


def _colour_family(hex_colour):
    import colorsys

    r, g, b = (int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, _ = colorsys.rgb_to_hsv(r, g, b)
    if s < 0.12:
        return {"grey", "gray", "grijs", "white", "wit"}
    deg = h * 360
    if deg < 20 or deg >= 340:
        return {"red", "rood", "pink", "roze"}
    if deg < 45:
        return {"orange", "oranje", "brown", "bruin"}
    if deg < 70:
        return {"yellow", "geel", "gold"}
    if deg < 170:
        return {"green", "groen"}
    if deg < 260:
        return {"blue", "blauw"}
    return {"purple", "paars", "violet", "lilac", "pink", "roze"}


def test_colour_words_in_region_names_match_their_background():
    all_words = {
        "red", "rood", "pink", "roze", "orange", "oranje", "brown", "bruin", "yellow",
        "geel", "green", "groen", "blue", "blauw", "purple", "paars", "grey", "gray",
        "grijs", "white", "wit", "violet", "lilac", "gold",
    }  # fmt: skip
    checked = 0
    for path in all_examples():
        text = path.read_text()
        if "People:" not in text or cli.detect(text) != "murdoku":
            continue
        board = load_board_layout(text)
        for rid, name in board.region_names.items():
            colour = board.colours.get(rid)
            for word in set(name.lower().split("_")) & all_words:
                checked += 1
                assert colour, f"{path.name}: {name} has no colour"
                assert word in _colour_family(colour), f"{path.name}: {name} is {colour}"
    assert checked >= 1


@pytest.mark.parametrize(
    "rule",
    [
        "count (people in area of V) = 2 + 1",
        "count (people in area of V) = 2 + 1 and "
        "every ((people except V) in area of V) is attribute:food",
    ],
)
def test_with_takes_an_optional_selector_and_companion_count(rule):
    text = f"""Size: 3
Regions:
a: west
b: east
Grid:
a a a
a a b
a b b
People:
A
B
V
Attributes:
food: A B
Rules:
{rule}
"""
    board, rules, _ = _murdoku(text)
    square = murdoku.Square
    together = {"A": square(0, 0), "B": square(1, 1), "V": square(2, 2)}
    assert not holds(rules[0], board, together, {})
    together["V"] = square(0, 2)
    assert holds(rules[0], board, together, {})
    solutions = bruteforce.solutions(text, "murdoku", limit=50)
    assert solutions and all(
        {board.region_of(solution[p]) for p in "ABV"} == {"a"} for solution in solutions
    )


def test_alone_with_rejects_a_bad_count():
    with pytest.raises(ValueError):
        parse_statement("with A in same area exactly 0")


def test_a_window_may_name_the_wall_it_sits_against():
    text = """Size: 2
Regions:
a: room
b: hall
Grid:
a b
a b
People:
A
B
EdgeItems:
raam: window r1c1 top
deur: door r1c1 r1c2
Clues:
A on edge_item:raam
"""
    board, _, _ = _murdoku(text)
    sides = {item.name: item.side for item in board.edge_items}
    assert sides == {"raam": "top", "deur": None}
    with pytest.raises(ValueError):
        _murdoku(text.replace("r1c1 top", "r1c1 up"))
    with pytest.raises(ValueError):
        murdoku.EdgeItem("deur", "door", (murdoku.Square(0, 0), murdoku.Square(0, 1)), side="top")


def test_a_seat_may_name_the_wall_its_back_is_against():
    text = """Size: 2
Regions:
a: room
Grid:
a a
a a
People:
A
B
Objects:
bank: standable r1c2 r2c2 right
kast: blocking r1c1
"""
    board, _, _ = _murdoku(text)
    assert {obj.name: obj.side for obj in board.objects} == {"bank": "right", "kast": None}
    with pytest.raises(ValueError):
        murdoku.BoardObject("bank", "standable", (murdoku.Square(0, 0),), side="up")  # type: ignore[arg-type]


def test_a_fully_blocked_area_does_not_break_area_occupancy_rules():
    """A role-based area count must not crash when another area has no free square."""
    base = """Size: 4
Regions:
a: west
b: east
c: rocks
Grid:
a a b b
a c c b
a c c b
a a b b
Objects:
rots: blocking r2c2 r2c3 r3c2 r3c3
Roles:
dader: 1
People:
A
B
C
D
Rules:
every ?p in role:dader: count (people in area of ?p) >= 2
Clues:
A dir:up B
"""
    merged = base.replace("c: rocks\n", "").replace("a c c b", "a a a b")
    assert len(bruteforce.solutions(base, limit=500)) == len(
        bruteforce.solutions(merged, limit=500)
    )
    assert len(bruteforce.solutions(base, limit=500)) > 0


SELECTOR_SUBJECT = """Size: 3
Regions:
a: room
Grid:
a a a
a a a
a a a
Objects:
robe: standable r1c1
robe: standable r1c3
slippers: standable r2c2
slippers: standable r3c1
People:
A
B
C
Attributes:
tall: B
Clues:
{clue}
"""


@pytest.mark.parametrize(
    ("clue", "subject_holds"),
    [
        (
            "some (people on object:robe) dir:up (people on object:slippers) = 1",
            lambda person, square: square.row == 0,
        ),
        (
            "some attribute:tall dir:up (people on object:slippers) = 1",
            lambda person, square: person == "B",
        ),
    ],
)
def test_selector_subject_clue_matches_an_independent_count(clue, subject_holds):
    """Cell and attribute selectors can constrain both sides of a direction relation."""
    from itertools import permutations

    text = SELECTOR_SUBJECT.format(clue=clue)
    board, rules, clues = _murdoku(text)
    robes = {murdoku.Square(0, 0), murdoku.Square(0, 2)}
    slippers = {murdoku.Square(1, 1), murdoku.Square(2, 0)}

    def holds(placed):
        return any(
            first != second
            and (placed[first] in robes if "object:robe" in clue else subject_holds(first, None))
            and placed[second] in slippers
            and placed[second].row == placed[first].row + 1
            for first in placed
            for second in placed
        )

    expected = []
    for rows in permutations(range(3)):
        for cols in permutations(range(3)):
            placed = {
                person: murdoku.Square(rows[i], cols[i]) for i, person in enumerate(board.people)
            }
            if holds(placed):
                expected.append(placed)
    found = bruteforce.solutions(text, "murdoku", limit=1000)
    as_sets = {tuple(sorted(solution.items())) for solution in found}
    assert as_sets == {tuple(sorted(placed.items())) for placed in expected}

    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, found)


def test_cell_selectors_on_both_sides_compile_to_square_pairs():
    clue = "some (people on object:robe) dir:up (people on object:slippers) = 1"
    board, rules, clues = _murdoku(SELECTOR_SUBJECT.format(clue=clue))
    model = _compile_murdoku(board, rules, clues)
    witnesses = [c for c in model.constraints if "witness r" in c.name and c.kind is Kind.COUNT]
    # Only robe r1c1 / r1c3 above slippers r2c2 fits one row apart.
    assert sorted(c.name.split("witness ")[1] for c in witnesses) == ["r1c1 r2c2", "r1c3 r2c2"]
    assert all(c.reified_by is not None and c.allowed_counts == {2} for c in witnesses)


def test_selector_subject_accepts_a_role():
    clue = "some role:spy dir:up (people on object:slippers) = 1"
    text = SELECTOR_SUBJECT.format(clue=clue).replace("Clues:", "Roles:\nspy: 1\nClues:")
    board, rules, clues = _murdoku(text)
    solutions = bruteforce.solutions(text, "murdoku", limit=1000)
    assert solutions
    model = _compile_murdoku(board, rules, clues)
    Solver(model).solve()
    _assert_logged_steps_preserve_solutions(model, solutions)


def test_incremental_relation_scan_matches_a_full_scan():
    """Issue #200: skipping relations whose variables did not change yields the
    same deductions as re-scanning every relation each pass."""
    from csp.core import prune_relation

    def full_scan(model):
        return any(prune_relation(model, relation) for relation in model.relations)

    def build():
        model = Model()
        for var in "abc":
            _variable(model, var, (0, 1, 2))
        model.relate("a<b", ["a", "b"], lambda x, y: x < y)
        model.relate("b<c", ["b", "c"], lambda x, y: x < y)
        return model

    def rules(relation_rule):
        return tuple(
            Rule("relations", relation_rule) if rule.name == "relations" else rule
            for rule in DEFAULT_RULES
        )

    def solve_log(relation_rule):
        model = build()
        result = Solver(model, rules(relation_rule)).solve()
        return result.solved, [(step.var, step.value, step.asserted) for step in model.log]

    assert solve_log(rule_relations) == solve_log(full_scan)


def test_quoted_region_display_name_is_preserved_in_expression_board():
    """Quoted layout names remain intact alongside canonical area identifiers."""
    text = """Size: 2
Regions:
a: "Graanschuur A" #F4CBC3
b: Veld
Grid:
a a
b b
People:
Ada
Ben
Clues:
Ada in area:Veld
"""
    board, _, clues = _murdoku(text)
    assert board.region_names["a"] == "Graanschuur A"
    assert _statement_holds(
        clues[0], board, {"Ada": murdoku.Square(1, 0), "Ben": murdoku.Square(0, 0)}
    )
