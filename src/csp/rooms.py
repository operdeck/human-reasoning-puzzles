"""Cluedo-style room puzzles: every person takes one room, rooms have capacities.

The board is a plan of rooms rather than a grid of squares. Several people may
share a room, a room may stay empty, and a room's capacity caps how many fit.
Clues talk about rooms through their properties ("a room with a mirror"), about
company ("was not alone"), about counts ("exactly one person in the garden")
and about direction ("directly north of" — the top of the plan is north). The
people are the variables and a
room is a value, so every clue becomes a count or a relation over a handful of
variables: a small model that still asks real questions.

A puzzle file:

    Family: rooms
    Language: en
    Plan:
    a a b
    c d e
    Rooms:
    a: 3 #CBE6B9 living room
    b: 1 #FADFB5 hall
    c: 2 #C4DCF2 kitchen
    d: 1 #F4CBC3 study
    e: 2 #E8D5F2 attic
    Tags:
    window: a d e
    People:
    Ada
    Ben
    Cleo
    Dirk
    Clues:
    Ada in area:c
    not (Ben in area:window)
    count (people in area:a) = 2
    count (people in area of Cleo) = 1
    Ada in area of Cleo
    Ben dir:north Ada
    Dirk beside Cleo
    exactly 1 of (Ben in area:e; Dirk in area:e)

Clues use the shared expression language (`expression`), the one Murdoku
writes: Rooms supplies its own people, rooms and tags and refuses every form it
does not give a meaning. `Plan:` positions the rooms on a grid for direction
clues; a room may cover several plan cells. A clue may end in `| wording` to
replace the generated sentence, and `Words:` renames a room or a group in the
text the solver writes ("a: the living room").
"""

import itertools
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, fields, is_dataclass
from typing import Any, Protocol

from . import expression
from .core import Kind, Model, Step
from .puzzlefile import read_sections

STEPS = {"north": (-1, 0), "south": (1, 0), "west": (0, -1), "east": (0, 1)}
# The plan's top is north, so `up`/`down`/`left`/`right` in a clue are the same
# sides as north/south/west/east; the compass spellings are the canonical ones.
STEP_ALIASES = {"up": "north", "down": "south", "left": "west", "right": "east"}
STEP_WORDS = {
    "en": {
        "north": "directly north of",
        "south": "directly south of",
        "west": "directly west of",
        "east": "directly east of",
    },
    "nl": {
        "north": "direct ten noorden van",
        "south": "direct ten zuiden van",
        "west": "direct ten westen van",
        "east": "direct ten oosten van",
    },
}
COUNT_WORDS = {
    "en": {"=": "exactly", "<": "fewer than", ">": "more than", "<=": "at most", ">=": "at least"},
    "nl": {"=": "precies", "<": "minder dan", ">": "meer dan", "<=": "hoogstens", ">=": "minstens"},
}
NUMBERS = {
    "en": ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"),
    "nl": ("geen", "één", "twee", "drie", "vier", "vijf", "zes", "zeven", "acht", "negen", "tien"),
}
# The names the model gives its constraints and relations, in the puzzle's language,
# so `--show-model`, `--step` and the worked solution read in the same language.
LABELS = {
    "en": {
        "room": "{person}'s room",
        "capacity": "{room} holds at most {capacity}",
        "one_room": "each person is in one room",
        "capacities": "room capacity",
        "clue": "a clue",
        "rule": "a puzzle rule",
        "sharing": "sharing a room",
        "shared": "{first} and {second} share a room",
        "state": "{name} state",
        "together_rule": "people who are together are in the same room",
        "not": "it is not the case that {sentence}",
    },
    "nl": {
        "room": "de kamer van {person}",
        "capacity": "{room} heeft plaats voor hoogstens {capacity}",
        "one_room": "iedereen staat in één kamer",
        "capacities": "capaciteit per kamer",
        "clue": "een aanwijzing",
        "rule": "een spelregel",
        "sharing": "samen in een kamer",
        "shared": "{first} en {second} delen een kamer",
        "state": "{name}: toestand",
        "together_rule": "wie samen zit, zit in dezelfde kamer",
        "not": "het is niet zo dat {sentence}",
    },
}


def labels(language: str) -> dict[str, str]:
    """The solver's own names for this family, in the puzzle's language."""
    return LABELS.get(language, LABELS["en"])


_ROOM_LINE = re.compile(r"^(\S+)\s*:\s*(\d+)\s+(#[0-9A-Fa-f]{6})\s*(.*)$")
# The clue grammar is the shared expression language; `rooms` supplies the names
# and sorts it knows and refuses everything else. These hints only fire when an
# old Rooms form no longer parses, and they name its replacement.
_LEGACY = (
    (re.compile(r"^(\w+)\s+alone$"), r"count (people in area of \1) = 1"),
    (re.compile(r"^not\s*\(\s*(\w+)\s+alone\s*\)$"), r"count (people in area of \1) > 1"),
    (re.compile(r"^(\w+)\s+together\s+(\w+)$"), r"\1 in area of \2"),
    (re.compile(r"^(\w+)\s+apart\s+(\w+)$"), r"not (\1 in area of \2)"),
    (re.compile(r"^(sum\s*\(\s*ages of)\s+([^()]+)\)$"), r"\1 (\2))"),
)
_LEGACY_ALLOWED = re.compile(r"^(count\s*\(\s*people in area:\S+?\s*\))\s+in\s+([\d,\s]+)$")


@dataclass(frozen=True)
class Room:
    """One room: its capacity, its colour and the plan cells it covers."""

    key: str
    label: str
    capacity: int
    colour: str
    cells: tuple[tuple[int, int], ...] = ()

    @property
    def title(self) -> str:
        return self.label[:1].upper() + self.label[1:]


class Clue(Protocol):
    """What a clue says: a test on a full placement, and a sentence for it."""

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        """Whether a placement (person -> room key) satisfies the clue."""

    def describe(self, puzzle: "Puzzle") -> str:
        """The clue as one sentence in the puzzle's language."""


@dataclass(frozen=True)
class InRoom:
    """A person stands in one of these areas, or in none of them."""

    person: str
    area: str
    negated: bool = False

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        inside = where[self.person] in puzzle.areas(self.area)
        return not inside if self.negated else inside

    def describe(self, puzzle: "Puzzle") -> str:
        place = puzzle.phrase(self.area)
        if puzzle.language == "nl":
            return f"{self.person} zit {'niet ' if self.negated else ''}in {place}."
        return f"{self.person} is {'not ' if self.negated else ''}in {place}."


@dataclass(frozen=True)
class Population:
    """How many people stand in an area."""

    area: str
    operator: str
    number: int

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        rooms = puzzle.areas(self.area)
        return compare(sum(room in rooms for room in where.values()), self.operator, self.number)

    def describe(self, puzzle: "Puzzle") -> str:
        group = len(puzzle.areas(self.area)) > 1
        place = puzzle.group_phrase(self.area) if group else puzzle.phrase(self.area)
        place = place[:1].upper() + place[1:]
        if self.operator == "=" and self.number == 0:
            if puzzle.language == "nl":
                return f"{place} zijn leeg." if group else f"{place} is leeg."
            return f"{place} are empty." if group else f"{place} is empty."
        word = number_word(puzzle.language, self.number)
        count = COUNT_WORDS[puzzle.language][self.operator]
        if self.operator == ">=" and self.number == 1:
            if puzzle.language == "nl":
                return f"{place} {'zijn niet leeg.' if group else 'is niet leeg.'}"
            return f"{place} {'are not empty.' if group else 'is not empty.'}"
        if puzzle.language == "nl":
            people = "persoon" if self.number == 1 else "personen"
            verb = "bevatten samen" if group else "bevat"
            return f"{place} {verb} {count} {word} {people}."
        people = "person" if self.number == 1 else "people"
        if group:
            return f"{place} hold {count} {word} {people} together."
        return f"{place} holds {count} {word} {people}."


@dataclass(frozen=True)
class Alone:
    """A person shares a room with nobody, or with at least one other person."""

    person: str
    negated: bool = False

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        room = where[self.person]
        alone = sum(other == room for other in where.values()) == 1
        return not alone if self.negated else alone

    def describe(self, puzzle: "Puzzle") -> str:
        if puzzle.language == "nl":
            return f"{self.person} zit {'niet ' if self.negated else ''}alleen."
        return f"{self.person} is {'not ' if self.negated else ''}alone."


@dataclass(frozen=True)
class Allowed:
    """How many people an area holds, chosen from a set of counts."""

    area: str
    numbers: tuple[int, ...]

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        rooms = puzzle.areas(self.area)
        return sum(room in rooms for room in where.values()) in self.numbers

    def describe(self, puzzle: "Puzzle") -> str:
        group = len(puzzle.areas(self.area)) > 1
        place = puzzle.group_phrase(self.area) if group else puzzle.phrase(self.area)
        place = place[:1].upper() + place[1:]
        joiner = " of " if puzzle.language == "nl" else " or "
        joined = joiner.join(number_word(puzzle.language, number) for number in self.numbers)
        if puzzle.language == "nl":
            people = "persoon" if self.numbers == (1,) else "personen"
            verb = "bevatten" if group else "bevat"
            return f"{place} {verb} {joined} {people}."
        people = "person" if self.numbers == (1,) else "people"
        verb = "hold" if group else "holds"
        return f"{place} {verb} {joined} {people}."


@dataclass(frozen=True)
class AgeTotal:
    """The ages of the people in an area add up to a total."""

    area: str
    operator: str
    number: int

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        rooms = puzzle.areas(self.area)
        total = sum(puzzle.ages[person] for person, room in where.items() if room in rooms)
        return compare(total, self.operator, self.number)

    def describe(self, puzzle: "Puzzle") -> str:
        group = len(puzzle.areas(self.area)) > 1
        place = puzzle.group_phrase(self.area) if group else puzzle.phrase(self.area)
        if self.operator == "=":
            if puzzle.language == "nl":
                return f"De personen in {place} zijn samen {self.number} jaar."
            return f"The people in {place} are {self.number} years old together."
        word = COUNT_WORDS[puzzle.language][self.operator]
        if puzzle.language == "nl":
            return f"De personen in {place} zijn samen {word} {self.number} jaar."
        return f"The people in {place} are {word} {self.number} years old together."


@dataclass(frozen=True)
class AgeOldest:
    """How the oldest person in an area compares to an age."""

    area: str
    operator: str
    number: int

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        rooms = puzzle.areas(self.area)
        ages = [puzzle.ages[person] for person, room in where.items() if room in rooms]
        if not ages:
            return self.operator in ("<", "<=")
        return compare(max(ages), self.operator, self.number)

    def describe(self, puzzle: "Puzzle") -> str:
        group = len(puzzle.areas(self.area)) > 1
        place = puzzle.group_phrase(self.area) if group else puzzle.phrase(self.area)
        if puzzle.language == "nl":
            if self.operator == "<=":
                return f"In {place} is niemand ouder dan {self.number}."
            if self.operator == "<":
                return f"In {place} is niemand {self.number} of ouder."
            if self.operator == "=":
                return f"De oudste persoon in {place} is {self.number}."
            if self.operator == ">":
                return f"In {place} is iemand ouder dan {self.number}."
            return f"In {place} is iemand {self.number} of ouder."
        if self.operator == "<=":
            return f"Nobody in {place} is older than {self.number}."
        if self.operator == "<":
            return f"Nobody in {place} is {self.number} or older."
        if self.operator == "=":
            return f"The oldest person in {place} is {self.number}."
        if self.operator == ">":
            return f"Someone in {place} is older than {self.number}."
        return f"Someone in {place} is {self.number} or older."


@dataclass(frozen=True)
class AgeCompare:
    """An area's total age compared to the sum of two or three people."""

    area: str
    operator: str
    people: tuple[str, ...]

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        rooms = puzzle.areas(self.area)
        total = sum(puzzle.ages[person] for person, room in where.items() if room in rooms)
        other = sum(puzzle.ages[person] for person in self.people)
        return compare(total, self.operator, other)

    def describe(self, puzzle: "Puzzle") -> str:
        group = len(puzzle.areas(self.area)) > 1
        place = puzzle.group_phrase(self.area) if group else puzzle.phrase(self.area)
        conjunction = "en" if puzzle.language == "nl" else "and"
        names = (
            f"{self.people[0]} {conjunction} {self.people[1]}"
            if len(self.people) == 2
            else f"{self.people[0]}, {self.people[1]} {conjunction} {self.people[2]}"
        )
        if puzzle.language == "nl":
            if self.operator == "<":
                return f"De personen in {place} zijn samen jonger dan {names} samen."
            if self.operator == "<=":
                return f"De personen in {place} zijn samen hoogstens zo oud als {names} samen."
            if self.operator == ">":
                return f"De personen in {place} zijn samen ouder dan {names} samen."
            return f"De personen in {place} zijn samen minstens zo oud als {names} samen."
        if self.operator == "<":
            return f"The people in {place} are younger together than {names}."
        if self.operator == "<=":
            return f"The people in {place} are at most as old together as {names}."
        if self.operator == ">":
            return f"The people in {place} are older together than {names}."
        return f"The people in {place} are at least as old together as {names}."


@dataclass(frozen=True)
class Company:
    """Two people share a room, or they do not."""

    first: str
    second: str
    together: bool

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        together = where[self.first] == where[self.second]
        return together if self.together else not together

    def describe(self, puzzle: "Puzzle") -> str:
        if puzzle.language == "nl":
            return f"{self.first} en {self.second} zitten {'' if self.together else 'niet '}samen."
        return f"{self.first} and {self.second} are {'' if self.together else 'not '}together."


@dataclass(frozen=True)
class Beside:
    """Two people share a room or stand in rooms that touch along a side."""

    first: str
    second: str
    negated: bool = False

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        first, second = where[self.first], where[self.second]
        if first == second:
            return not self.negated
        touching = any(
            (row + dr, col + dc) in puzzle.room(second).cells
            for row, col in puzzle.room(first).cells
            for dr, dc in STEPS.values()
        )
        return touching != self.negated

    def describe(self, puzzle: "Puzzle") -> str:
        if puzzle.language == "nl":
            return f"{self.first} zit {'niet ' if self.negated else ''}naast {self.second}."
        return f"{self.first} is {'not ' if self.negated else ''}next to {self.second}."


@dataclass(frozen=True)
class Direction:
    """One person's room touches the other's in that direction."""

    first: str
    step: str
    second: str

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        first, second = where[self.first], where[self.second]
        if first == second:
            return False
        dr, dc = STEPS[self.step]
        behind = {(row + dr, col + dc) for row, col in puzzle.room(second).cells}
        return bool(set(puzzle.room(first).cells) & behind)

    def describe(self, puzzle: "Puzzle") -> str:
        words = STEP_WORDS[puzzle.language][self.step]
        if puzzle.language == "nl":
            return f"{self.first} zit {words} {self.second}."
        return f"{self.first} is {words} {self.second}."


@dataclass(frozen=True)
class Choice:
    """Exactly `number` of these room clauses hold."""

    number: int
    atoms: tuple["Simple", ...]

    def holds(self, where: Mapping[str, str], puzzle: "Puzzle") -> bool:
        return sum(atom.holds(where, puzzle) for atom in self.atoms) == self.number

    def describe(self, puzzle: "Puzzle") -> str:
        body = "; ".join(atom.describe(puzzle).removesuffix(".") for atom in self.atoms)
        word = number_word(puzzle.language, self.number)
        how_many = number_word(puzzle.language, len(self.atoms))
        if puzzle.language == "nl":
            return f"Precies {word} van deze {how_many} geldt: {body}."
        return f"Exactly {word} of these {how_many} holds: {body}."


Simple = InRoom | Population | Alone
ClueType = (
    Simple | Company | Beside | Choice | Direction | Allowed | AgeTotal | AgeOldest | AgeCompare
)


def number_word(language: str, number: int) -> str:
    """A small number as a word, so clues read like sentences; digits beyond ten."""
    words = NUMBERS[language]
    return words[number] if 0 <= number < len(words) else str(number)


@dataclass(frozen=True)
class Puzzle:
    """A parsed room puzzle: the plan, the rooms, the groups, the people and the clues."""

    rooms: tuple[Room, ...]
    plan: tuple[tuple[str, ...], ...]
    tags: dict[str, tuple[str, ...]]
    people: tuple[str, ...]
    clues: tuple[ClueType, ...]
    words: dict[str, str] = field(default_factory=dict)
    wording: dict[int, str] = field(default_factory=dict)
    language: str = "en"
    group_words: dict[str, str] = field(default_factory=dict)
    rules: tuple[ClueType, ...] = ()
    rule_wording: dict[int, str] = field(default_factory=dict)
    ages: dict[str, int] = field(default_factory=dict)

    def room(self, key: str) -> Room:
        """The room with that key."""
        return next(room for room in self.rooms if room.key == key)

    def areas(self, selector: str) -> tuple[str, ...]:
        """The rooms an area names: one room key, or a group of rooms."""
        if selector in self.tags:
            return self.tags[selector]
        if any(room.key == selector for room in self.rooms):
            return (selector,)
        raise ValueError(f"unknown area {selector!r}")

    def phrase(self, selector: str) -> str:
        """How a room or group reads inside a sentence about one person."""
        if selector in self.words:
            return self.words[selector]
        if selector in self.tags:
            return selector.replace("_", " ")
        article = "de " if self.language == "nl" else "the "
        return article + self.room(selector).label

    def group_phrase(self, selector: str) -> str:
        """How a group reads in a count, which speaks for several rooms at once."""
        if selector in self.group_words:
            return self.group_words[selector]
        if selector in self.tags:
            name = selector.replace("_", " ")
            return f"de {name}kamers" if self.language == "nl" else f"the {name} rooms"
        return self.phrase(selector)

    def sentence(self, number: int) -> str:
        """The clue's own sentence, with the file's `| wording` if it has one."""
        if number in self.wording:
            return self.wording[number]
        return self.clues[number - 1].describe(self)

    def rule_sentence(self, number: int) -> str:
        """A puzzle rule as a sentence, with the file's `| wording` if it has one."""
        if number in self.rule_wording:
            return self.rule_wording[number]
        return self.rules[number - 1].describe(self)

    @property
    def rule_lines(self) -> list[str]:
        """Every puzzle rule as a sentence, numbered from one."""
        return [self.rule_sentence(number) for number in range(1, len(self.rules) + 1)]

    @property
    def clue_lines(self) -> list[str]:
        """Every clue as a sentence, numbered from one."""
        return [self.sentence(number) for number in range(1, len(self.clues) + 1)]

    @property
    def age_lines(self) -> list[str]:
        """The declared ages as a line the puzzle sheet can show."""
        if not self.ages:
            return []
        listed = ", ".join(
            f"{person} {self.ages[person]}" for person in self.people if person in self.ages
        )
        if self.language == "nl":
            return [f"Leeftijden: {listed}."]
        return [f"Ages: {listed}."]

    @property
    def width(self) -> int:
        return len(self.plan[0])

    @property
    def height(self) -> int:
        return len(self.plan)


def read_plan(lines: Sequence[str]) -> tuple[tuple[str, ...], ...]:
    """The plan grid: one line per row, room keys or `.` for no room."""
    plan = tuple(tuple(line.split()) for line in lines)
    if not plan or not plan[0]:
        raise ValueError("Plan: needs at least one row of room keys")
    width = len(plan[0])
    if any(len(row) != width for row in plan):
        raise ValueError("every Plan: row needs the same number of cells")
    return plan


def read_rooms(lines: Sequence[str], plan: tuple[tuple[str, ...], ...]) -> tuple[Room, ...]:
    """The `Rooms:` declarations, with the plan cells each room covers."""
    cells: dict[str, list[tuple[int, int]]] = {}
    for row, plan_row in enumerate(plan):
        for col, key in enumerate(plan_row):
            if key != ".":
                cells.setdefault(key, []).append((row, col))
    rooms: list[Room] = []
    for line in lines:
        match = _ROOM_LINE.match(line.strip())
        if not match:
            raise ValueError(f"bad room {line!r}, expected 'key: capacity #RRGGBB [label]'")
        key, capacity, colour, label = match.groups()
        if key not in cells:
            raise ValueError(f"room {key!r} is not on the plan")
        rooms.append(
            Room(
                key,
                label.strip() or key.replace("_", " "),
                int(capacity),
                colour,
                tuple(cells[key]),
            )
        )
    if not rooms:
        raise ValueError("Rooms: needs at least one room")
    missing = set(cells) - {room.key for room in rooms}
    if missing:
        raise ValueError(f"rooms on the plan without a Rooms: line: {sorted(missing)}")
    if len({room.label for room in rooms}) != len(rooms):
        raise ValueError("two rooms share a label; clues would not tell them apart")
    return tuple(rooms)


def read_tags(lines: Sequence[str], rooms: Sequence[Room]) -> dict[str, tuple[str, ...]]:
    """`Tags:` lines name groups of rooms; a clue may use a tag as its area."""
    keys = {room.key for room in rooms}
    tags: dict[str, tuple[str, ...]] = {}
    for line in lines:
        name, separator, rest = line.partition(":")
        name, members = name.strip(), tuple(rest.split())
        if not separator or not name or not members:
            raise ValueError(f"bad tag {line!r}, expected 'name: room room ...'")
        if name in keys:
            raise ValueError(f"tag {name!r} has the same name as a room")
        if name in tags:
            raise ValueError(f"tag {name!r} is defined more than once")
        unknown = set(members) - keys
        if unknown:
            raise ValueError(f"tag {name!r} names unknown rooms {sorted(unknown)}")
        tags[name] = members
    return tags


def read_ages(lines: Sequence[str], people: Sequence[str]) -> dict[str, int]:
    """`Ages:` lines give a person's age; an age clue needs all of them."""
    ages: dict[str, int] = {}
    for line in lines:
        name, separator, value = line.partition(":")
        name, value = name.strip(), value.strip()
        if not separator or not name or not value.isdigit():
            raise ValueError(f"bad age {line!r}, expected 'person: years'")
        if name not in people:
            raise ValueError(f"age for unknown person {name!r}")
        if name in ages:
            raise ValueError(f"age for {name!r} is given more than once")
        ages[name] = int(value)
    return ages


def compare(count: int, operator: str, number: int) -> bool:
    """Whether `count` satisfies `count operator number`."""
    if operator == "=":
        return count == number
    if operator == "<":
        return count < number
    if operator == ">":
        return count > number
    if operator == "<=":
        return count <= number
    return count >= number


def parse(text: str) -> Puzzle:
    """Read a room puzzle, checking that every name it uses is declared."""
    sections = read_sections(text)
    for required in ("Family", "Plan", "Rooms", "People"):
        if required not in sections:
            raise ValueError(f"puzzle file is missing a {required}: section")
    if len(sections["Family"]) != 1 or sections["Family"][0].casefold() != "rooms":
        raise ValueError("Family must be 'rooms'")
    plan = read_plan(sections["Plan"])
    rooms = read_rooms(sections["Rooms"], plan)
    tags = read_tags(sections.get("Tags", []), rooms)
    people = tuple(sections["People"])
    if len(set(people)) != len(people):
        raise ValueError("People: repeats a name")
    if any(len(name.split()) != 1 for name in people):
        raise ValueError("every person needs a single-word name")
    for room in rooms:
        if room.capacity > len(people):
            raise ValueError(
                f"{room.label} holds {room.capacity} but there are only {len(people)} people"
            )
    if sum(room.capacity for room in rooms) < len(people):
        raise ValueError("the rooms have less room than the number of people")
    ages = read_ages(sections.get("Ages", []), people)
    words: dict[str, str] = {}
    group_words: dict[str, str] = {}
    for line in sections.get("Words", []):
        name, separator, phrase = line.partition(":")
        single, _, group = phrase.partition("|")
        if not separator or not name.strip() or not single.strip():
            raise ValueError(f"bad word {line!r}, expected 'name: words [| words for a group]'")
        words[name.strip()] = single.strip()
        if group.strip():
            group_words[name.strip()] = group.strip()
    language = (sections.get("Language") or ["en"])[0].casefold()
    if language not in NUMBERS:
        raise ValueError(f"unknown Language {language!r}")
    empty = Puzzle(rooms, plan, tags, people, (), words, {}, language, group_words, ages=ages)
    rules: list[ClueType] = []
    rule_wording: dict[int, str] = {}
    for number, line in _section_lines(text, "Rules"):
        rule, written = _parse_line(line, empty, number)
        rules.append(rule)
        if written:
            rule_wording[len(rules)] = written
    clues: list[ClueType] = []
    wording: dict[int, str] = {}
    for number, line in _section_lines(text, "Clues"):
        clue, written = _parse_line(line, empty, number)
        clues.append(clue)
        if written:
            wording[len(clues)] = written
    if not clues:
        raise ValueError("Clues: needs at least one clue")
    if any(
        isinstance(clue, (AgeTotal, AgeOldest, AgeCompare)) for clue in (*rules, *clues)
    ) and set(ages) != set(people):
        raise ValueError("age clues need an age for every person")
    return Puzzle(
        rooms,
        plan,
        tags,
        people,
        tuple(clues),
        words,
        wording,
        language,
        group_words,
        tuple(rules),
        rule_wording,
        ages=ages,
    )


def _section_lines(text: str, wanted: str) -> list[tuple[int, str]]:
    """The non-blank lines of one section, with their one-based file line numbers."""
    found: list[tuple[int, str]] = []
    current: str | None = None
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.endswith(":") and " " not in line[:-1]:
            current = line[:-1]
        elif current == wanted:
            found.append((number, raw.rstrip()))
    return found


def parse_clue(line: str, puzzle: Puzzle) -> ClueType:
    """Read one clue in the shared expression language, as `Clues:` writes it."""
    return _parse_line(line, puzzle, 1)[0]


def _parse_line(line: str, puzzle: Puzzle, number: int) -> tuple[ClueType, str | None]:
    """One clue line: its meaning and the `| wording` it carries, if any."""
    statement = expression.parse_statement(line, line=number, hint=_legacy_hint)
    return _clue(statement.formula, puzzle), statement.wording


def _legacy_hint(source: str) -> str | None:
    """Name the replacement for an old-form Rooms clue that no longer parses."""
    text = source.strip()
    if match := _LEGACY_ALLOWED.match(text):
        numbers = [part for part in match[2].replace(" ", "").split(",") if part]
        return "this legacy form is removed; use " + " or ".join(
            f"{match[1]} = {number}" for number in numbers
        )
    for pattern, replacement in _LEGACY:
        if match := pattern.match(text):
            return f"this legacy form is removed; use {match.expand(replacement)}"
    return None


def _error(token: expression.Token, message: str) -> ValueError:
    return ValueError(f"line {token.line}, column {token.column}: {message}")


def _first_token(node: object) -> expression.Token:
    """The first source position inside a parsed expression, for error messages."""
    if isinstance(node, expression.Token):
        return node
    if isinstance(node, tuple) and node:
        return _first_token(node[0])
    if is_dataclass(node) and not isinstance(node, type):
        for item in fields(node):
            value = getattr(node, item.name)
            if value is not None:
                return _first_token(value)
    return expression.Token("", 1, 1)


def _person(puzzle: Puzzle, operand: expression.Operand) -> str:
    """The one person an operand names."""
    if not isinstance(operand, expression.Name):
        raise _error(_first_token(operand), "expected one person")
    token = operand.token
    if token.text in puzzle.people:
        return token.text
    if token.text == "people":
        raise _error(token, "'people' is not a person; write one name here")
    if token.text.startswith("area:"):
        raise _error(token, f"{token.text!r} is an area; write a person")
    for room in puzzle.rooms:
        if token.text in (room.key, room.label):
            raise _error(token, f"{token.text!r} is a room; write area:{room.key}")
    if token.text in puzzle.tags:
        raise _error(token, f"{token.text!r} is a group of rooms; write area:{token.text}")
    raise _error(token, f"unknown person {token.text!r}")


def _people(puzzle: Puzzle, operand: expression.Operand) -> tuple[str, ...]:
    """Every person an operand names."""
    if isinstance(operand, expression.Name) and operand.token.text == "people":
        return puzzle.people
    if isinstance(operand, expression.Union):
        return tuple(_person(puzzle, item) for item in operand.items)
    return (_person(puzzle, operand),)


def _area(puzzle: Puzzle, operand: expression.Operand) -> str:
    """The room key or tag an `area:NAME` operand selects."""
    if not isinstance(operand, expression.Name):
        raise _error(_first_token(operand), "expected an area such as area:kitchen")
    token = operand.token
    kind, separator, name = token.text.partition(":")
    if not separator:
        kind, name = "", token.text
    if kind and kind != "area":
        raise _error(token, f"Rooms knows area: names, not {kind + ':'!r}")
    if name in puzzle.tags or any(room.key == name for room in puzzle.rooms):
        if not separator:
            raise _error(token, f"write area:{name}")
        return name
    raise _error(token, f"unknown room or group {name!r}")


def _person_room(puzzle: Puzzle, operand: expression.Operand) -> str | None:
    """The person whose own room an `area of P` projection names, if it is one."""
    if isinstance(operand, expression.Projection) and operand.kind.text == "area":
        return _person(puzzle, operand.operand)
    return None


@dataclass(frozen=True)
class _Ages:
    """The numbers an age aggregate reads: one area's people, or named people."""

    area: str | None = None
    people: tuple[str, ...] = ()


def _ages(puzzle: Puzzle, operand: expression.Operand) -> _Ages:
    """The ages an aggregate reads, from an area or from named people."""
    if (
        isinstance(operand, expression.Filter)
        and operand.operator.text == "in"
        and operand.measure is None
    ):
        source = operand.source
        if not (isinstance(source, expression.Name) and source.token.text != "people"):
            raise _error(_first_token(source), "an age aggregate reads ages, not people")
        if source.token.text not in {"ages", "age"}:
            raise _error(source.token, f"unknown set {source.token.text!r}; write ages")
        return _Ages(area=_area(puzzle, operand.target))
    if isinstance(operand, expression.Projection) and operand.kind.text in {"ages", "age"}:
        return _Ages(people=_people(puzzle, operand.operand))
    raise _error(_first_token(operand), "write ages in area:A or ages of (Person, ...)")


def _clue(formula: expression.Formula, puzzle: Puzzle) -> ClueType:
    """The meaning of a parsed expression, in this puzzle's people and rooms."""
    match formula:
        case expression.Negation(formula=inner):
            return _negated(inner, puzzle)
        case expression.Atom(
            subject=subject, operator=operator, target=target, determiner=None, measure=None
        ):
            return _atom(subject, operator, target, puzzle)
        case expression.NumberComparison(left=left, operator=operator, right=right):
            return _comparison(left, operator, right, puzzle)
        case expression.Binary(left=left, operator=operator, right=right) if operator.text == "or":
            return _either(left, right, puzzle)
        case expression.Choice(quantifier=quantifier, count=count, choices=choices):
            if " ".join(quantifier.text.split()) != "exactly":
                raise _error(quantifier, "Rooms choices are 'exactly N of (...)'")
            atoms = tuple(_simple(choice, puzzle) for choice in choices)
            number = int(count.text)
            if number > len(atoms):
                raise _error(count, f"only {len(atoms)} clauses are listed")
            return Choice(number, atoms)
        case _:
            raise _error(_first_token(formula), _FORMS)


_FORMS = (
    "Rooms clues are P in area:A, P beside Q, P dir:<side> Q, P in area of Q, "
    "count (people in area:A) <op> n, count (people in area of P) = 1, "
    "sum (ages in area:A) <op> n, max (age in area:A) <op> n, "
    "sum (ages in area:A) <op> sum (ages of (P, Q)) and exactly N of (...)"
)


def _atom(
    subject: expression.Operand,
    operator: expression.Token,
    target: expression.Operand,
    puzzle: Puzzle,
) -> ClueType:
    person = _person(puzzle, subject)
    if operator.text == "in":
        other = _person_room(puzzle, target)
        if other is not None:
            return Company(person, other, True)
        return InRoom(person, _area(puzzle, target))
    if operator.text == "beside":
        return Beside(person, _person(puzzle, target))
    if operator.text.startswith("dir:"):
        return Direction(person, _side(operator), _person(puzzle, target))
    raise _error(operator, f"Rooms has no {operator.text!r} clue; use in, beside or dir:<side>")


def _side(operator: expression.Token) -> str:
    mode = operator.text.removeprefix("dir:")
    side = STEP_ALIASES.get(mode, mode)
    if side not in STEPS:
        raise _error(
            operator,
            f"unknown direction {mode!r}; use north, south, east or west "
            "(up, down, left and right are the same sides)",
        )
    return side


def _negated(inner: expression.Formula, puzzle: Puzzle) -> ClueType:
    clue = _clue(inner, puzzle)
    if not isinstance(clue, (InRoom, Alone, Beside, Company)):
        raise _error(
            _first_token(inner), "only a room clause, two people or 'alone' can be negated"
        )
    return negate(clue)


def _simple(formula: expression.Formula, puzzle: Puzzle) -> Simple:
    clue = _clue(formula, puzzle)
    if not isinstance(clue, (InRoom, Population, Alone)):
        raise _error(_first_token(formula), "only a room clause belongs inside a choice")
    return clue


def _comparison(
    left: expression.Number,
    operator: expression.Token,
    right: expression.Number,
    puzzle: Puzzle,
) -> ClueType:
    if operator.text not in {"=", "<", "<=", ">", ">="}:
        raise _error(operator, f"Rooms compares with =, <, <=, > or >=, not {operator.text!r}")
    if isinstance(left, expression.Count):
        return _population_clue(left.operand, operator.text, right, puzzle)
    if isinstance(left, expression.Aggregate):
        return _age_clue(left, operator.text, right, puzzle)
    raise _error(_first_token(left), "a Rooms clue compares a count or an age total with a number")


def _population_clue(
    operand: expression.Operand, operator: str, right: expression.Number, puzzle: Puzzle
) -> ClueType:
    if not isinstance(right, expression.Integer):
        raise _error(_first_token(right), "compare a count with a number")
    number = int(right.value.text)
    if not (isinstance(operand, expression.Filter) and operand.operator.text == "in"):
        raise _error(
            _first_token(operand), "a Rooms count counts people in an area or in one person's room"
        )
    if operand.measure is not None:
        raise _error(operand.measure.comparison, "a Rooms count takes no measure")
    if not (isinstance(operand.source, expression.Name) and operand.source.token.text == "people"):
        raise _error(_first_token(operand.source), "count people, not another set")
    person = _person_room(puzzle, operand.target)
    if person is None:
        return Population(_area(puzzle, operand.target), operator, number)
    if (operator, number) == ("=", 1):
        return Alone(person)
    if (operator, number) in {(">", 1), (">=", 2)}:
        return Alone(person, negated=True)
    raise _error(
        _first_token(right),
        "a count over one person's room only says whether that person is alone; write = 1 or > 1",
    )


def _age_clue(
    aggregate: expression.Aggregate, operator: str, right: expression.Number, puzzle: Puzzle
) -> ClueType:
    kind = aggregate.kind.text
    numbers = _ages(puzzle, aggregate.operand)
    if isinstance(right, expression.Integer):
        if numbers.area is None:
            raise _error(
                _first_token(aggregate.operand),
                "compare named people's ages with the ages in an area, not a number",
            )
        if kind == "sum":
            return AgeTotal(numbers.area, operator, int(right.value.text))
        return AgeOldest(numbers.area, operator, int(right.value.text))
    if isinstance(right, expression.Aggregate) and kind == right.kind.text == "sum":
        if numbers.area is None:
            raise _error(
                _first_token(aggregate.operand),
                "write the area's total first, then sum (ages of (Person, ...))",
            )
        names = _ages(puzzle, right.operand).people
        if len(names) not in (2, 3) or len(set(names)) != len(names):
            raise _error(_first_token(right), "name two or three different people")
        return AgeCompare(numbers.area, operator, names)
    raise _error(
        _first_token(right),
        "compare an age total with a number or with sum (ages of (Person, ...))",
    )


def _either(left: expression.Formula, right: expression.Formula, puzzle: Puzzle) -> ClueType:
    first = _allowed_term(left, puzzle)
    second = _allowed_term(right, puzzle)
    if first is None or second is None or first[0] != second[0]:
        raise _error(
            _first_token(left),
            "join two 'count (people in area:A) = n' clauses over one area with or, "
            "or use exactly N of (...)",
        )
    if first[1] == second[1]:
        return Population(first[0], "=", first[1])
    return Allowed(first[0], tuple(sorted({first[1], second[1]})))


def _allowed_term(formula: expression.Formula, puzzle: Puzzle) -> tuple[str, int] | None:
    """A single `count (people in area:A) = n` clause, for an `or` of counts."""
    if not isinstance(formula, expression.NumberComparison):
        return None
    if formula.operator.text != "=" or not isinstance(formula.right, expression.Integer):
        return None
    if not isinstance(formula.left, expression.Count):
        return None
    operand = formula.left.operand
    if not (
        isinstance(operand, expression.Filter)
        and operand.operator.text == "in"
        and operand.measure is None
    ):
        return None
    if not (isinstance(operand.source, expression.Name) and operand.source.token.text == "people"):
        return None
    if _person_room(puzzle, operand.target) is not None:
        return None
    return _area(puzzle, operand.target), int(formula.right.value.text)


def compile_puzzle(text: str) -> tuple[Model, Puzzle]:
    """Compile a room puzzle: one variable per person, a count per room capacity.

    A variable's values are the rooms' labels, so the solver's own output,
    `--step` and the worked solution all read as rooms rather than as codes.
    """
    model, puzzle, _ = _compile(text)
    return model, puzzle


@dataclass
class StoryWords:
    """How a worked solution reads what the model keeps hidden.

    `hidden` maps a hidden yes/no value to its sentence ("Dirk and Ada are
    together"); `sources` maps a helper constraint's name to the clue or rule
    a player knows it by.
    """

    hidden: dict[tuple[str, Any], str] = field(default_factory=dict)
    sources: dict[str, str] = field(default_factory=dict)


def story_words(text: str) -> StoryWords:
    """The sentences a worked solution uses for this puzzle's hidden helpers."""
    return _compile(text)[2]


def negate(clue: ClueType) -> ClueType:
    """The opposite of a clue that can be negated."""
    if isinstance(clue, InRoom):
        return InRoom(clue.person, clue.area, True)
    if isinstance(clue, Alone):
        return Alone(clue.person, True)
    if isinstance(clue, Beside):
        return Beside(clue.first, clue.second, not clue.negated)
    if isinstance(clue, Company):
        return Company(clue.first, clue.second, not clue.together)
    raise ValueError("only a room clause, a pair or 'alone' can be negated")


def format_clue(clue: ClueType) -> str:
    """A clue as shared-language source, so `parse_clue` can read it back."""
    return expression.format_statement(expression.Statement(_formula(clue)))


def _token(text: str) -> expression.Token:
    """A token for an AST a formatter or a clue search builds, not a parsed line."""
    return expression.Token(text, 1, 1)


def _name(text: str) -> expression.Name:
    return expression.Name(_token(text))


def _count_formula(area: str, operator: str, number: int) -> expression.Formula:
    return expression.NumberComparison(
        expression.Count(expression.Filter(_name("people"), _token("in"), _name(f"area:{area}"))),
        _token(operator),
        expression.Integer(_token(str(number))),
    )


def _alone_formula(person: str, negated: bool) -> expression.Formula:
    room = expression.Projection(_token("area"), _name(person))
    return expression.NumberComparison(
        expression.Count(expression.Filter(_name("people"), _token("in"), room)),
        _token(">" if negated else "="),
        expression.Integer(_token("1")),
    )


def _ages_formula(area: str, *, oldest: bool) -> expression.Aggregate:
    name = "age" if oldest else "ages"
    return expression.Aggregate(
        _token("max" if oldest else "sum"),
        expression.Filter(_name(name), _token("in"), _name(f"area:{area}")),
    )


def _formula(clue: ClueType) -> expression.Formula:
    """A clue as shared-language AST, so `format_statement` can write it back."""
    if isinstance(clue, InRoom):
        atom = expression.Atom(_name(clue.person), _token("in"), _name(f"area:{clue.area}"))
        return _negation(atom) if clue.negated else atom
    if isinstance(clue, Population):
        return _count_formula(clue.area, clue.operator, clue.number)
    if isinstance(clue, Allowed):
        terms = [_count_formula(clue.area, "=", number) for number in clue.numbers]
        return _joined(terms)
    if isinstance(clue, AgeTotal):
        total = _ages_formula(clue.area, oldest=False)
        return expression.NumberComparison(
            total, _token(clue.operator), expression.Integer(_token(str(clue.number)))
        )
    if isinstance(clue, AgeOldest):
        oldest = _ages_formula(clue.area, oldest=True)
        return expression.NumberComparison(
            oldest, _token(clue.operator), expression.Integer(_token(str(clue.number)))
        )
    if isinstance(clue, AgeCompare):
        others = expression.Aggregate(
            _token("sum"),
            expression.Projection(
                _token("ages"), expression.Union(tuple(_name(name) for name in clue.people))
            ),
        )
        return expression.NumberComparison(
            _ages_formula(clue.area, oldest=False), _token(clue.operator), others
        )
    if isinstance(clue, Alone):
        return _alone_formula(clue.person, clue.negated)
    if isinstance(clue, Company):
        room = expression.Projection(_token("area"), _name(clue.second))
        atom = expression.Atom(_name(clue.first), _token("in"), room)
        return atom if clue.together else _negation(atom)
    if isinstance(clue, Beside):
        atom = expression.Atom(_name(clue.first), _token("beside"), _name(clue.second))
        return _negation(atom) if clue.negated else atom
    if isinstance(clue, Direction):
        return expression.Atom(_name(clue.first), _token(f"dir:{clue.step}"), _name(clue.second))
    assert isinstance(clue, Choice)
    return expression.Choice(
        _token("exactly"), _token(str(clue.number)), tuple(_formula(atom) for atom in clue.atoms)
    )


def _negation(formula: expression.Formula) -> expression.Negation:
    return expression.Negation(_token("not"), formula)


def _joined(terms: Sequence[expression.Formula]) -> expression.Formula:
    """`a or b or ...`, the shared language's spelling of an allowed-count set."""
    result = terms[0]
    for term in terms[1:]:
        result = expression.Binary(result, _token("or"), term)
    return result


def _compile(text: str) -> tuple[Model, Puzzle, StoryWords]:
    puzzle = parse(text)
    say = labels(puzzle.language)
    words = StoryWords()
    model = Model()
    for person in puzzle.people:
        model.constrain(
            say["room"].format(person=person),
            Kind.EXACTLY_ONE,
            [model.literal(person, room.label) for room in puzzle.rooms],
            defines=person,
            family=say["one_room"],
        )
    for room in puzzle.rooms:
        model.constrain(
            say["capacity"].format(room=room.title, capacity=room.capacity),
            Kind.COUNT,
            [model.literal(person, room.label) for person in puzzle.people],
            allowed_counts=range(room.capacity + 1),
            family=say["capacities"],
        )
    shares = _Shares(model, puzzle, say, words)
    seen: set[str] = set()
    for number, rule in enumerate(puzzle.rules, 1):
        name = puzzle.rule_sentence(number).removesuffix(".")
        if name in seen:
            raise ValueError(f"two rules read the same: {name!r}")
        seen.add(name)
        _compile_clue(model, puzzle, rule, shares, name, say, words, rule=True)
    for number, clue in enumerate(puzzle.clues, 1):
        name = puzzle.sentence(number).removesuffix(".")
        if name in seen:
            raise ValueError(f"two clues read the same: {name!r}")
        seen.add(name)
        _compile_clue(model, puzzle, clue, shares, name, say, words)
    return model, puzzle, words


class _Shares:
    """One hidden Boolean per pair of people: whether they share a room.

    "Was not alone" then becomes a count over those Booleans, which keeps the
    clue a small `COUNT` instead of a relation over every person at once.
    """

    def __init__(
        self, model: Model, puzzle: Puzzle, say: dict[str, str], words: StoryWords
    ) -> None:
        self._model = model
        self._puzzle = puzzle
        self._say = say
        self._words = words
        self._literals: dict[frozenset[str], int] = {}

    def literal(self, first: str, second: str) -> int:
        """The literal that is true exactly when both stand in one room."""
        pair = frozenset((first, second))
        if pair in self._literals:
            return self._literals[pair]
        name = self._say["shared"].format(first=first, second=second)
        variable, yes, _ = _hidden_boolean(
            self._model, "rooms", name, self._say["sharing"], self._say
        )
        self._model.relate(name, (first, second, variable), lambda a, b, shared: shared == (a == b))
        for together in (True, False):
            sentence = Company(first, second, together).describe(self._puzzle)
            self._words.hidden[variable, together] = sentence.removesuffix(".")
        self._words.sources[name] = self._say["together_rule"]
        self._literals[pair] = yes
        return yes


def _hidden_boolean(
    model: Model, prefix: str, name: str, family: str, say: dict[str, str]
) -> tuple[str, int, int]:
    """A hidden true/false variable, with the constraint that defines it."""
    number = 1
    while f"{prefix} {number}" in model.all_variables:
        number += 1
    variable = f"{prefix} {number}"
    yes, no = model.literal(variable, True), model.literal(variable, False)
    model.constrain(
        say["state"].format(name=name),
        Kind.EXACTLY_ONE,
        [yes, no],
        defines=variable,
        hidden=True,
        family=family,
    )
    return variable, yes, no


def _compile_clue(
    model: Model,
    puzzle: Puzzle,
    clue: ClueType,
    shares: _Shares,
    name: str,
    say: dict[str, str],
    words: StoryWords,
    *,
    rule: bool = False,
) -> None:
    """Add the constraint a clue states, named after the sentence it reads as."""
    family = say["rule"] if rule else say["clue"]
    if isinstance(clue, InRoom):
        literals = _room_literals(model, puzzle, clue.area, clue.person)
        _count(model, name, literals, {0} if clue.negated else {1}, say, family)
    elif isinstance(clue, Population):
        _population(model, name, puzzle, clue, say, family)
    elif isinstance(clue, (AgeTotal, AgeOldest, AgeCompare)):
        labels = {room.label: room.key for room in puzzle.rooms}

        def aging(*values: str) -> bool:
            placed = {
                person: labels[value] for person, value in zip(puzzle.people, values, strict=True)
            }
            return clue.holds(placed, puzzle)

        model.relate(name, puzzle.people, aging)
    elif isinstance(clue, Allowed):
        rooms = puzzle.areas(clue.area)
        literals = [
            model.literal(person, puzzle.room(room).label)
            for person in puzzle.people
            for room in rooms
        ]
        _count(model, name, literals, set(clue.numbers), say, family)
    elif isinstance(clue, Company):
        model.relate(name, (clue.first, clue.second), lambda a, b: (a == b) == clue.together)
    elif isinstance(clue, Direction):
        labels = {room.label: room.key for room in puzzle.rooms}
        placed: dict[str, str] = {}

        def holding(first: str, second: str) -> bool:
            placed[clue.first], placed[clue.second] = labels[first], labels[second]
            return clue.holds(placed, puzzle)

        model.relate(name, (clue.first, clue.second), holding)
    elif isinstance(clue, Beside):
        labels = {room.label: room.key for room in puzzle.rooms}
        side: dict[str, str] = {}

        def touching(first: str, second: str) -> bool:
            side[clue.first], side[clue.second] = labels[first], labels[second]
            return clue.holds(side, puzzle)

        model.relate(name, (clue.first, clue.second), touching)
    elif isinstance(clue, Alone):
        others = [other for other in puzzle.people if other != clue.person]
        literals = [shares.literal(clue.person, other) for other in others]
        allowed = set(range(1, len(literals) + 1)) if clue.negated else {0}
        _count(model, name, literals, allowed, say)
    else:
        assert isinstance(clue, Choice)
        truths = [
            _reify(
                model,
                puzzle,
                atom,
                f"{name}: {atom.describe(puzzle).removesuffix('.')}",
                shares,
                say,
                words,
                clue=name,
            )
            for atom in clue.atoms
        ]
        _count(model, name, truths, {clue.number}, say)


def _room_literals(model: Model, puzzle: Puzzle, area: str, person: str) -> list[int]:
    """One person's literals for every room an area names, as the solver's values."""
    return [model.literal(person, puzzle.room(key).label) for key in puzzle.areas(area)]


def _population(
    model: Model, name: str, puzzle: Puzzle, clue: Population, say: dict[str, str], family: str
) -> None:
    """The count of people in an area, as one `COUNT` over its room literals."""
    rooms = puzzle.areas(clue.area)
    literals = [
        model.literal(person, puzzle.room(room).label) for person in puzzle.people for room in rooms
    ]
    _count(model, name, literals, _allowed(literals, clue.operator, clue.number, name), say, family)


def _allowed(literals: Sequence[int], operator: str, number: int, name: str) -> set[int]:
    """The counts a comparison allows, or an error when it allows none."""
    allowed = {count for count in range(len(literals) + 1) if compare(count, operator, number)}
    if not allowed:
        raise ValueError(f"clue {name!r} can never hold")
    return allowed


def _count(
    model: Model,
    name: str,
    literals: Sequence[int],
    allowed: set[int],
    say: dict[str, str],
    family: str | None = None,
) -> None:
    model.constrain(
        name, Kind.COUNT, literals, allowed_counts=allowed, family=family or say["clue"]
    )


def _reify(
    model: Model,
    puzzle: Puzzle,
    atom: Simple,
    name: str,
    shares: _Shares,
    say: dict[str, str],
    words: StoryWords,
    clue: str,
) -> int:
    """A hidden literal that is true exactly when the clause holds."""
    variable, yes, _ = _hidden_boolean(model, "clue", name, say["clue"], say)
    sentence = atom.describe(puzzle).removesuffix(".")
    if isinstance(atom, Population):
        opposite = say["not"].format(sentence=sentence[:1].lower() + sentence[1:])
    else:
        opposite = negate(atom).describe(puzzle).removesuffix(".")
    words.hidden[variable, True] = sentence
    words.hidden[variable, False] = opposite
    words.sources[f"{name} count"] = clue
    if isinstance(atom, InRoom):
        literals = _room_literals(model, puzzle, atom.area, atom.person)
        allowed = {0} if atom.negated else {1}
    elif isinstance(atom, Population):
        rooms = puzzle.areas(atom.area)
        literals = [
            model.literal(person, puzzle.room(room).label)
            for person in puzzle.people
            for room in rooms
        ]
        allowed = _allowed(literals, atom.operator, atom.number, name)
    else:
        assert isinstance(atom, Alone)
        others = [other for other in puzzle.people if other != atom.person]
        literals = [shares.literal(atom.person, other) for other in others]
        allowed = set(range(1, len(literals) + 1)) if atom.negated else {0}
    model.constrain(
        f"{name} count",
        Kind.COUNT,
        literals,
        allowed_counts=allowed,
        reified_by=yes,
        family="a clue",
    )
    return yes


def render(puzzle: Puzzle, model: Model, title: str, steps: Sequence[Step] = ()) -> str:
    """The plan, with each room's certain and possible people."""
    changed = {(step.var, step.value) for step in steps if step.asserted}
    width = max(len(room.title) for room in puzzle.rooms)
    out = [f"\n{title}"]
    for room in puzzle.rooms:
        placed = [person for person in puzzle.people if model.chosen(person) == room.label]
        if placed:
            mark = ", ".join(placed)
        else:
            possible = [
                person
                for person in puzzle.people
                if model.chosen(person) is None
                and model.literal(person, room.label) in model.options(person)
            ]
            mark = " ".join(f"{person}?" for person in possible) or "-"
        line = f"  {room.title:<{width}} ({room.capacity})  {mark}"
        if any((person, room.label) in changed for person in puzzle.people):
            line = f"\033[38;5;21m{line}\033[0m"
        out.append(line)
    return "\n".join(out)


def people_of(clue: ClueType) -> frozenset[str]:
    """Every person a clue talks about, so a search knows when it can judge the clue."""
    names = {
        name
        for name in (
            getattr(clue, "person", None),
            getattr(clue, "first", None),
            getattr(clue, "second", None),
        )
        if name is not None
    }
    for atom in getattr(clue, "atoms", ()):
        names |= people_of(atom)
    return frozenset(names)


def needs_everyone(clue: ClueType) -> bool:
    """Whether a clue's truth depends on people it does not name.

    A count in an area and "alone" both speak for every person, so a search may
    only judge them once the whole placement is known; a membership, a pair or a
    direction mentions everyone it depends on.
    """
    if isinstance(clue, (Population, Alone, Allowed, AgeTotal, AgeOldest, AgeCompare)):
        return True
    return any(needs_everyone(atom) for atom in getattr(clue, "atoms", ()))


def candidate_clues(puzzle: Puzzle, where: Mapping[str, str]) -> list[tuple[int, str]]:
    """Every clue that is true of a placement, with a rank: 0 is the sharpest.

    The rank is the difficulty dial an author turns. A clue that names one
    person's room comes first, then a group's, then a count, a pair or being
    alone; the weakest comparisons and the direction clues, which much of any
    plan satisfies, come last. Ties keep the puzzle file's own order.
    """
    keys = [room.key for room in puzzle.rooms]
    found: set[tuple[int, str]] = set()

    def add(rank: int, clue: ClueType) -> None:
        if clue.holds(where, puzzle):
            found.add((rank, format_clue(clue)))

    def add_either(rank: int, clue: InRoom | Alone) -> None:
        add(rank, clue if clue.holds(where, puzzle) else negate(clue))

    for person in puzzle.people:
        for room in keys:
            add_either(0 if where[person] == room else 1, InRoom(person, room))
        for tag in puzzle.tags:
            add_either(2 if where[person] in puzzle.tags[tag] else 3, InRoom(person, tag))
        alone = sum(other == where[person] for other in where.values()) == 1
        add_either(5 if alone else 7, Alone(person))
        for other in puzzle.people:
            if other > person:
                same = where[other] == where[person]
                found.add((4 if same else 6, format_clue(Company(person, other, same))))
                add(6, Beside(person, other))
        for step in STEPS:
            for other in puzzle.people:
                if other != person:
                    add(9, Direction(person, step, other))
    for area in (*keys, *puzzle.tags):
        total = sum(room in puzzle.areas(area) for room in where.values())
        add(3, Population(area, "=", total))
        if total:
            add(8, Population(area, ">=", total))
            add(8, Population(area, "<=", total))
    if puzzle.ages:
        for area in (*keys, *puzzle.tags):
            rooms = puzzle.areas(area)
            ages = [puzzle.ages[person] for person, room in where.items() if room in rooms]
            total = sum(ages)
            add(3, AgeTotal(area, "=", total))
            add(8, AgeTotal(area, ">=", total))
            add(8, AgeTotal(area, "<=", total))
            if ages:
                oldest = max(ages)
                add(3, AgeOldest(area, "=", oldest))
                add(8, AgeOldest(area, "<=", oldest))
                add(8, AgeOldest(area, ">=", oldest))
    for first, second in itertools.combinations(puzzle.tags, 2):
        for one, two in itertools.permutations(puzzle.people, 2):
            clause = (InRoom(one, first), InRoom(two, second))
            if sum(atom.holds(where, puzzle) for atom in clause) == 1:
                found.add((7, format_clue(Choice(1, clause))))
    return sorted(found)
