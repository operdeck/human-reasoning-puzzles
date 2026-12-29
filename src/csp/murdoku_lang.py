"""Murdoku's use of the shared expression language, plus its legacy parse hints.

The grammar, AST and formatter live in `expression` because Rooms reads the same
language. This module keeps Murdoku's imports stable, adds the hints that point
an old clue form at its replacement, and evaluates a statement over a board.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from .expression import (
    RESERVED_IDENTIFIERS,
    AdjectiveAtom,
    AdjectiveFilter,
    Aggregate,
    Arithmetic,
    Atom,
    Binary,
    Choice,
    Comprehension,
    Count,
    Difference,
    Filter,
    Formula,
    Integer,
    Measure,
    Name,
    Negation,
    Number,
    NumberComparison,
    NumberRange,
    Operand,
    Parity,
    Projection,
    Qualified,
    Quantified,
    SetComparison,
    Statement,
    Token,
    Union,
    format_statement,
)
from .expression import parse_formula as _parse_formula
from .expression import parse_operand as _parse_operand
from .expression import parse_statement as _parse_statement
from .murdoku import Board, Square

__all__ = [
    "RESERVED_IDENTIFIERS",
    "AdjectiveAtom",
    "AdjectiveFilter",
    "Aggregate",
    "Arithmetic",
    "Atom",
    "Binary",
    "Board",
    "Choice",
    "Comprehension",
    "Count",
    "Difference",
    "Filter",
    "Formula",
    "Integer",
    "Measure",
    "Name",
    "Negation",
    "Number",
    "NumberComparison",
    "NumberRange",
    "Operand",
    "Parity",
    "Projection",
    "Qualified",
    "Quantified",
    "SetComparison",
    "Square",
    "Statement",
    "Token",
    "Union",
    "format_statement",
    "holds",
    "parse_formula",
    "parse_operand",
    "parse_statement",
]


def _legacy_hint(source: str) -> str | None:
    """Suggest replacements only after parsing an old-form statement fails."""
    patterns = (
        (r"\bis\s+not\b", "not P is X"),
        (
            r"^\s*not_(?:in|on|beside|touches)\s+",
            "not P in X (or not P on/beside/touches X)",
        ),
        (
            r"^\s*not\s+(?:in|on|beside|touches)\s+\S+\s+\S+",
            "not P in X (or not P on/beside/touches X)",
        ),
        (
            r"^\s*(?:in|on|beside|touches)\s+\S+\s+\S+",
            "P in X (or P on/beside/touches X)",
        ),
        (r"^\s*(?:not\s+)?dir\s+", "P dir:mode X (or not P dir:mode X)"),
        (
            r"\bnot\s+has\s+\S+\s+(?:role|attribute):",
            "not P is role:x (or not P is attribute:x)",
        ),
        (
            r"\bhas\s+\S+\s+(?:role|attribute):",
            "P is role:x (or P is attribute:x)",
        ),
        (
            r"\b(?:if|then)\s+(?:not\s+)?(?:in|on|beside|touches|dir)\s+\S+",
            "if P in X then Q on Y (use not for negative predicates)",
        ),
        (r"^\s*subset\s+", "every role:a is role:b"),
        (r"^\s*alone\s+", "count people in area:x = 1 or count (people in area of P) = 1"),
        (r"^\s*only\s+", "(people on X) = P"),
        (
            r"^\s*most_populated\s+",
            "count comparisons over areas, with equalities for any tied areas",
        ),
        (
            r"^\s*least_populated\s+",
            "count comparisons over area of free cells, with equalities for any tied areas",
        ),
        (
            r"^\s*no_adjacent_occupied\s+",
            "every ?a in occupied areas: no (occupied areas touches ?a)",
        ),
        (r"^\s*count\s+roles\s+of\s+", "a role quantifier such as at most N ?r in roles: P is ?r"),
        (r"^\s*count\s+people\s+with\s+(?:role|attribute):", "count role:x or count attribute:x"),
        (
            r"^\s*count\s+people\s+(?:in|on|beside|touches)\s+\S+\s+with\s+(?:role|attribute):",
            "count (role:y in X) or count (attribute:y in X), with the corresponding relation",
        ),
        (
            r"^\s*count\s+people\s+from\s+people:",
            "count (A, B is attribute:t)",
        ),
        (r"^\s*for\s+each\s+area\s+", "every ?a in areas: ..."),
        (r"^\s*with\s+role:", "some role:y in area:x and count people in area:x >= 2"),
        (
            r"^\s*with\s+.*\bin\s+same\s+area\b",
            "count (people in area of P) = N + 1 and any needed attribute filter",
        ),
        (
            r"^\s*(?:exactly|at\s+least|at\s+most)\s+\d+\s+"
            r"(?:in|on|beside|touches|dir|has|not)\s+",
            "exactly N of (P in X; Q in Y)",
        ),
    )
    return next((hint for pattern, hint in patterns if re.search(pattern, source)), None)


def _operand_connective_hint(source: str) -> str | None:
    identifier = r"(?:[^\W\d]|_)[\w:-]*"
    subject_union = (
        rf"^\s*(?:(?:some|every|no)\s+)?{identifier}\s+(?:and|or)\s+"
        rf"{identifier}\s+(?:in|on|beside|touches|is|dir:[\w:+-]+)\b"
    )
    dangling_operand = rf"\b(?:and|or)\s+{identifier}\s*$"
    if re.search(subject_union, source) or re.search(dangling_operand, source):
        return "and/or connect formulas; use a comma for set union and add a determiner if needed"
    return None


def _hint(source: str) -> str | None:
    """The suffix a Murdoku parse error gains, naming the form to write instead."""
    if (legacy := _legacy_hint(source)) is not None:
        return f"this legacy form is removed; use {legacy}"
    return _operand_connective_hint(source)


def parse_operand(source: str, *, line: int = 1) -> Operand:
    """Parse a set expression without resolving or typechecking names."""
    return _parse_operand(source, line=line)


def parse_formula(source: str, *, line: int = 1) -> Formula:
    """Parse a formula without board-dependent checks."""
    return _parse_formula(source, line=line, hint=_hint)


def parse_statement(source: str, *, line: int = 1) -> Statement:
    """Parse a formula and preserve its optional author-supplied wording."""
    return _parse_statement(source, line=line, hint=_hint)


def holds(
    statement: Statement,
    board: Board,
    placed: Mapping[str, Square],
    roles: Mapping[tuple[str, str], bool],
) -> bool:
    """Evaluate a statement over a complete placement and role assignment."""
    from .murdoku_eval import holds as evaluate

    return evaluate(statement, board, placed, roles)


def upper_first(text: str) -> str:
    """Capitalise the first letter only, keeping names such as "El Greco"; the
    Dutch "ij" is one letter, so "ijsmeer" becomes "IJsmeer"."""
    count = 2 if text.startswith("ij") else 1
    return text[:count].upper() + text[count:]
