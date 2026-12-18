"""Command line front end."""

import argparse
import dataclasses
import glob
import importlib.util
import json
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any

from . import (
    akari,
    battleships,
    binairo,
    bridges,
    bruteforce,
    calcudoku,
    collection,
    coloured_shikaku,
    dominosa,
    futoshiki,
    generic_story,
    hidato,
    hitori,
    icons,
    kakurasu,
    kakuro,
    magnets,
    mapcolour,
    minesweeper,
    mosaic,
    murdoku,
    murdoku_expr_lint,
    murdoku_expression_report,
    murdoku_expression_words,
    murdoku_story,
    pattern,
    picture,
    rectangles,
    report,
    rooms,
    slitherlink,
    square_jam,
    starbattle,
    story,
    sudoku,
    sudoku_story,
    suguru,
    tents,
    thermometers,
    towers,
    undead,
    unique_marker,
    web,
)
from .bruteforce import murdoku_expr as expression_brute
from .core import DEFAULT_RULES, Contradiction, Kind, Model, Solver, Step
from .murdoku_expression_file import load_expression_board
from .murdoku_lang import Statement
from .murdoku_lower import (
    ExpressionCompilation,
    compile_statements_with_origins,
    object_count_scope,
)
from .puzzlefile import (
    KINDS,
    detect,
    display_family,
    language_of,
    load_board_layout,
    load_presentation,
)

_PNG_DEFAULT = object()
_DOCX_DEFAULT = object()
_EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@dataclass(frozen=True)
class Puzzle:
    """A compiled puzzle, and how to draw any state of its model."""

    kind: str
    model: Model
    render: Callable[[Model, str, Sequence[Step]], str]

    def draw(self, title: str, steps: Sequence[Step] = (), model: Model | None = None) -> str:
        """Draw `model` (by default the puzzle's own), highlighting `steps`."""
        return self.render(model or self.model, title, steps)


def load(text: str, kind: str) -> Puzzle:
    """Compile puzzle text of the given kind. Raises ValueError if malformed."""
    if kind == "queens":
        kind = "starbattle"
    if kind == "sudoku":
        model, layout = sudoku.compile_puzzle(text)
        return Puzzle(kind, model, partial(sudoku.render, layout))
    if kind == "calcudoku":
        model, cages = calcudoku.compile_puzzle(text)
        return Puzzle(kind, model, partial(calcudoku.render, cages))
    if kind == "futoshiki":
        model, signs = futoshiki.compile_puzzle(text)
        return Puzzle(kind, model, partial(futoshiki.render, signs))
    if kind == "suguru":
        model, suguru_puzzle = suguru.compile_puzzle(text)
        return Puzzle(kind, model, partial(suguru.render, suguru_puzzle))
    if kind == "rooms":
        model, rooms_puzzle = rooms.compile_puzzle(text)
        return Puzzle(kind, model, partial(rooms.render, rooms_puzzle))
    if kind == "starbattle":
        model, starbattle_puzzle = starbattle.compile_puzzle(text)
        return Puzzle(kind, model, partial(starbattle.render, starbattle_puzzle))
    if kind == "binairo":
        model, binairo_puzzle = binairo.compile_puzzle(text)
        return Puzzle(kind, model, partial(binairo.render, binairo_puzzle))
    if kind == "tents":
        model, tents_puzzle = tents.compile_puzzle(text)
        return Puzzle(kind, model, partial(tents.render, tents_puzzle))
    if kind == "minesweeper":
        model, minesweeper_puzzle = minesweeper.compile_puzzle(text)
        return Puzzle(kind, model, partial(minesweeper.render, minesweeper_puzzle))
    if kind == "akari":
        model, akari_puzzle = akari.compile_puzzle(text)
        return Puzzle(kind, model, partial(akari.render, akari_puzzle))
    if kind == "kakurasu":
        model, kakurasu_puzzle = kakurasu.compile_puzzle(text)
        return Puzzle(kind, model, partial(kakurasu.render, kakurasu_puzzle))
    if kind == "thermometers":
        model, thermometers_puzzle = thermometers.compile_puzzle(text)
        return Puzzle(kind, model, partial(thermometers.render, thermometers_puzzle))
    if kind == "bridges":
        model, bridges_puzzle = bridges.compile_puzzle(text)
        return Puzzle(kind, model, partial(bridges.render, bridges_puzzle))
    if kind == "hidato":
        model, hidato_puzzle = hidato.compile_puzzle(text)
        return Puzzle(kind, model, partial(hidato.render, hidato_puzzle))
    if kind == "kakuro":
        model, kakuro_puzzle = kakuro.compile_puzzle(text)
        return Puzzle(kind, model, partial(kakuro.render, kakuro_puzzle))
    if kind == "map":
        model, map_puzzle = mapcolour.compile_puzzle(text)
        return Puzzle(kind, model, partial(mapcolour.render, map_puzzle))
    if kind == "pattern":
        model, pattern_puzzle = pattern.compile_puzzle(text)
        return Puzzle(kind, model, partial(pattern.render, pattern_puzzle))
    if kind == "undead":
        model, undead_puzzle = undead.compile_puzzle(text)
        return Puzzle(kind, model, partial(undead.render, undead_puzzle))
    if kind == "magnets":
        model, magnets_puzzle = magnets.compile_puzzle(text)
        return Puzzle(kind, model, partial(magnets.render, magnets_puzzle))
    if kind == "rectangles":
        model, rectangles_puzzle = rectangles.compile_puzzle(text)
        return Puzzle(kind, model, partial(rectangles.render, rectangles_puzzle))
    if kind == "coloured-shikaku":
        model, coloured_puzzle = coloured_shikaku.compile_puzzle(text)
        return Puzzle(kind, model, partial(coloured_shikaku.render, coloured_puzzle))
    if kind == "square-jam":
        model, square_puzzle = square_jam.compile_puzzle(text)
        return Puzzle(kind, model, partial(square_jam.render, square_puzzle))
    if kind == "unique-marker":
        model, marker_puzzle = unique_marker.compile_puzzle(text)
        return Puzzle(kind, model, partial(unique_marker.render, marker_puzzle))
    if kind == "dominosa":
        model, dominosa_puzzle = dominosa.compile_puzzle(text)
        return Puzzle(kind, model, partial(dominosa.render, dominosa_puzzle))
    if kind == "mosaic":
        model, mosaic_puzzle = mosaic.compile_puzzle(text)
        return Puzzle(kind, model, partial(mosaic.render, mosaic_puzzle))
    if kind == "hitori":
        model, hitori_puzzle = hitori.compile_puzzle(text)
        return Puzzle(kind, model, partial(hitori.render, hitori_puzzle))
    if kind == "slitherlink":
        model, slitherlink_puzzle = slitherlink.compile_puzzle(text)
        return Puzzle(kind, model, partial(slitherlink.render, slitherlink_puzzle))
    if kind == "towers":
        model, towers_puzzle = towers.compile_puzzle(text)
        return Puzzle(kind, model, partial(towers.render, towers_puzzle))
    if kind == "battleships":
        model, battleships_puzzle = battleships.compile_puzzle(text)
        return Puzzle(kind, model, partial(battleships.render, battleships_puzzle))
    board, rules, clues = load_expression_board(text)
    compilation = compile_statements_with_origins(board, clues, rules=rules)
    return Puzzle(
        kind,
        compilation.model,
        partial(
            murdoku.render,
            board,
            count_progress=_murdoku_count_progress(compilation, text),
            count_scope=object_count_scope(board, (*rules, *clues)),
        ),
    )


def narrate(rule: str, steps: Sequence[Step]) -> None:
    """Print one rule firing: what it placed, or a sample of what it ruled out."""
    placed = [s for s in steps if s.asserted]
    dropped = [s for s in steps if not s.asserted]
    print(f"\n{rule}")
    for s in placed:
        prefix, message = "=", s.literal
        if " has role " in s.var and isinstance(s.value, bool):
            person, _, role = s.var.partition(" has role ")
            message = f"{person} {'has' if s.value else 'does not have'} role {role}"
        print(f"  {prefix} {message}  ({s.reason})")
    if dropped and not placed:
        step = dropped[0]
        message = step.literal
        if " has role " in step.var and isinstance(step.value, bool):
            person, _, role = step.var.partition(" has role ")
            message = f"{person} {'has' if step.value else 'does not have'} role {role}"
        print(f"  x {message}  ({step.reason})")
    if dropped:
        print(f"  ... {len(dropped)} option{'s' if len(dropped) != 1 else ''} ruled out")


class _Fired:
    """Collects each rule firing of one solve."""

    def __init__(self) -> None:
        self.items: list[tuple[str, Sequence[Step]]] = []

    def append_step(self, rule: str, steps: Sequence[Step]) -> None:
        self.items.append((rule, steps))


def pattern_story(
    kind: str,
    text: str,
    start: Model,
    fired: Sequence[tuple[str, Sequence[Step]]] | None = None,
) -> generic_story.Explanation:
    """A worked solution told by patterns: Sudoku's own story, else the generic one.

    `start` is the compiled model before solving; it is never changed. Without
    `fired` the puzzle is solved on a copy first.
    """
    if fired is None:
        history: list[tuple[str, Sequence[Step]]] = []
        Solver(start.clone()).solve(on_step=lambda rule, steps: history.append((rule, steps)))
        fired = history
    if kind == "sudoku":
        told = sudoku_story.explain(text, start=start.clone(), fired=fired)
        if told.complete:
            return generic_story.Explanation(told.paragraphs, True)
    if kind == "murdoku":
        return murdoku_story.explain(text, start=start.clone(), fired=fired)
    if kind == "rooms":
        words = rooms.story_words(text)
        explanation = generic_story.explain(
            text, start.clone(keep_log=True), fired, words.sources, kind, words.hidden
        )
        room_board = rooms.parse(text)
        wording = story.Wording.read(text)
        rows = " / ".join(
            ", ".join(room_board.room(key).label if key != "." else "-" for key in row)
            for row in room_board.plan
        )
        context = [wording("generic.rooms_plan", rows=rows)]
        if room_board.tags:
            groups: list[str] = []
            for tag, members in room_board.tags.items():
                group = room_board.group_phrase(tag)
                if not groups:
                    group = group[:1].upper() + group[1:]
                groups.append(
                    wording(
                        "generic.rooms_tag",
                        group=group,
                        rooms=wording.join([room_board.room(key).label for key in members]),
                    )
                )
            context.append(wording("generic.rooms_tags", groups="; ".join(groups)))
        return generic_story.Explanation((*context, *explanation.paragraphs), explanation.complete)
    if kind == "bridges":
        bridge_board = bridges.parse(text)
        dutch = language_of(text) == "nl"
        hidden: dict[tuple[str, Any], str] = {}
        sources = {}
        for pair in bridge_board.pairs:
            name = bridges.pair_name(pair)
            a, b = map(bridges.cell_name, pair)
            between = f"tussen {a} en {b}" if dutch else f"between {a} and {b}"
            counts = (
                ("geen bruggen", "één brug", "twee bruggen")
                if dutch
                else ("no bridges", "one bridge", "two bridges")
            )
            for count, label in enumerate(counts):
                hidden[name, count] = f"{label} {between}"
            for threshold in (1, 2):
                variable = f"{name} at least {threshold}"
                if dutch:
                    yes = "minstens één brug" if threshold == 1 else "twee bruggen"
                    no = "geen bruggen" if threshold == 1 else "hoogstens één brug"
                else:
                    yes = "at least one bridge" if threshold == 1 else "two bridges"
                    no = "no bridges" if threshold == 1 else "at most one bridge"
                hidden[variable, True] = f"{yes} {between}"
                hidden[variable, False] = f"{no} {between}"
                label = f"het aantal bruggen {between}" if dutch else f"the bridge count {between}"
                sources[f"{variable} is true or false"] = label
                sources[f"{variable} matches its bridge count"] = label
            sources[f"{name} has zero, one or two bridges"] = (
                f"hoogstens twee bruggen {between}" if dutch else f"at most two bridges {between}"
            )
        for island, count in bridge_board.islands.items():
            cell = bridges.cell_name(island)
            unit = "brug" if count == 1 else "bruggen"
            sources[f"island {cell} has {count} bridges"] = (
                f"eiland {cell} heeft {count} {unit}"
                if dutch
                else f"island {cell} has {count} {'bridge' if count == 1 else 'bridges'}"
            )
        return generic_story.explain(text, start.clone(keep_log=True), fired, sources, kind, hidden)
    if kind == "calcudoku":
        wording = story.Wording.read(text)
        explanation = generic_story.explain(text, start.clone(keep_log=True), fired, kind=kind)
        puzzle = calcudoku.parse(text)
        if any(cage.operator is not None for cage in puzzle.cages):
            return generic_story.Explanation(
                (wording("generic.calcudoku_cages", size=puzzle.size), *explanation.paragraphs),
                explanation.complete,
            )
        return explanation
    if kind == "magnets":
        board = magnets.parse(text)
        wording = story.Wording.read(text)
        sources = {
            f"domino {name} is a magnet or neutral": wording(
                "generic.magnet_domino",
                name=name,
                first=magnets.cell_name(first),
                second=magnets.cell_name(second),
            )
            for name, (first, second) in board.dominoes.items()
        }
        return generic_story.explain(text, start.clone(keep_log=True), fired, sources, kind)
    if kind == "akari":
        akari_puzzle = akari.parse(text)
        wording = story.Wording.read(text)
        sources = {
            f"cell {akari.cell_name(cell)} is lit": wording(
                "generic.akari_lighting", cell=akari.cell_name(cell)
            )
            for cell in akari_puzzle.open_cells
        }
        return generic_story.explain(text, start.clone(keep_log=True), fired, sources, kind)
    if kind == "battleships":
        battle = battleships.parse(text)
        wording = story.Wording.read(text)
        support = {
            (ship.name, True): wording(
                "generic.given_single_ship", cell=battleships.cell_name(ship.cells[0])
            )
            for ship in battleships.ships(battle)
            if len(ship.cells) == 1 and battle.segments[ship.cells[0][0]][ship.cells[0][1]] == "O"
        }
        sources = {"ships do not touch, even diagonally": wording("generic.ships_do_not_touch")}
        return generic_story.explain(
            text, start.clone(keep_log=True), fired, sources, kind, support_words=support
        )
    if kind == "binairo":
        binairo_puzzle = binairo.parse(text)
        wording = story.Wording.read(text)
        sources = {
            name: wording(f"generic.different_{axis}", first=first, second=second)
            for name, (axis, first, second) in binairo.story_difference_relations(
                binairo_puzzle
            ).items()
        }
        explanation = generic_story.explain(
            text,
            start.clone(keep_log=True),
            fired,
            source_words=sources,
            kind=kind,
            comparisons=binairo.story_comparisons(binairo_puzzle),
        )
        return generic_story.Explanation(
            (wording("generic.binairo_legend"), *explanation.paragraphs), explanation.complete
        )
    if kind in {"starbattle", "queens"}:
        layout = starbattle.parse(text)
        if layout.stars == 1:
            value_words = {
                (row, col): starbattle.cell_name((row, col))
                for row in range(layout.areas.size)
                for col in range(layout.areas.size)
            }
            return generic_story.explain(
                text, start.clone(keep_log=True), fired, kind=kind, value_words=value_words
            )
    return generic_story.explain(text, start.clone(keep_log=True), fired, kind=kind)


def worked_solution(
    kind: str, text: str, start: Model, fired: Sequence[tuple[str, Sequence[Step]]]
) -> generic_story.Explanation:
    """The worked solution shown beside unnumbered clues, as in the booklet and web player."""
    if kind == "murdoku":
        return murdoku_story.explain(text, start=start.clone(), fired=fired, numbered=False)
    return pattern_story(kind, text, start, fired)


def solving_steps(fired: Sequence[tuple[str, Sequence[Step]]], limit: int = 40) -> tuple[str, ...]:
    """One line per placement, in solving order, capped at `limit` lines."""
    lines = [
        f"{s.literal} ({s.reason}; rule {rule})"
        for rule, steps in fired
        for s in steps
        if s.asserted
    ]
    if len(lines) > limit:
        lines = [*lines[:limit], f"... and {len(lines) - limit} more placements."]
    return tuple(lines)


def brute_force(puzzle: Puzzle, text: str, *, expressions: bool = False) -> int:
    """Search for solutions without the engine. Exit code 0 means exactly one."""
    start = time.perf_counter()
    if puzzle.kind == "murdoku":
        board, rules, clues = load_expression_board(text)
        found = expression_brute.solutions(board, clues, limit=2, rules=rules)
    else:
        found = bruteforce.solutions(text, puzzle.kind, limit=2)
    elapsed = time.perf_counter() - start
    if not found:
        print(f"\nbrute force: no solution ({elapsed:.2f}s)")
        return 1
    try:
        for i, solution in enumerate(found, 1):
            title = "The unique solution" if len(found) == 1 else f"Solution {i}"
            print(puzzle.draw(title, model=_filled(puzzle.model, solution)))
    except Contradiction as exc:
        print(f"\nbrute force found a solution the engine's model rules out: {exc}")
        return 3
    if len(found) == 1:
        print(f"\nbrute force: unique solution ({elapsed:.2f}s)")
        return 0
    first, second = found
    differ = ", ".join(
        f"{var} ({first[var]} or {second[var]})" for var in first if first[var] != second[var]
    )
    print(f"\nbrute force: more than one solution ({elapsed:.2f}s); these two differ at {differ}")
    return 1


def make_image(
    kind: str,
    text: str,
    solution: dict[str, Any] | None = None,
    role_statuses: dict[tuple[str, str], bool | None] | None = None,
    *,
    interactive: bool = False,
    expressions: bool = False,
    for_web: bool = False,
) -> Any:
    """The picture (an `svg.Canvas`) of a puzzle of any family.

    `solution` is drawn in if given; `interactive` draws the variant for the
    online game instead: cells as elements with ids, no solution. Murdoku always
    uses the expression grammar; `expressions` is retained for compatibility.
    `for_web` leaves out what the web page shows as text beside the board, such
    as a room plan's clue list and its property key.
    """
    from . import picture

    if kind == "queens":
        kind = "starbattle"

    if kind == "rooms":
        puzzle = rooms.parse(text)
        return picture.rooms_picture(
            puzzle,
            None if interactive else solution,
            interactive=interactive,
            clue_lines=not for_web,
            legend=not for_web,
        )

    families: dict[str, tuple[Callable[[str], Any], Callable[..., Any]]] = {
        "suguru": (suguru.parse, picture.suguru_picture),
        "starbattle": (starbattle.parse, picture.starbattle_picture),
        "binairo": (binairo.parse, picture.binairo_picture),
        "tents": (tents.parse, picture.tents_picture),
        "minesweeper": (minesweeper.parse, picture.minesweeper_picture),
        "akari": (akari.parse, picture.akari_picture),
        "kakurasu": (kakurasu.parse, picture.kakurasu_picture),
        "map": (mapcolour.parse, picture.map_picture),
        "kakuro": (kakuro.parse, picture.kakuro_picture),
        "hidato": (hidato.parse, picture.hidato_picture),
        "thermometers": (thermometers.parse, picture.thermometers_picture),
        "bridges": (bridges.parse, picture.bridges_picture),
        "pattern": (pattern.parse, picture.pattern_picture),
        "undead": (undead.parse, picture.undead_picture),
        "magnets": (magnets.parse, picture.magnets_picture),
        "rectangles": (rectangles.parse, picture.rectangles_picture),
        "coloured-shikaku": (coloured_shikaku.parse, picture.coloured_shikaku_picture),
        "square-jam": (square_jam.parse, picture.square_jam_picture),
        "unique-marker": (unique_marker.parse, picture.unique_marker_picture),
        "dominosa": (dominosa.parse, picture.dominosa_picture),
        "mosaic": (mosaic.parse, picture.mosaic_picture),
        "hitori": (hitori.parse, picture.hitori_picture),
        "slitherlink": (slitherlink.parse, picture.slitherlink_picture),
        "towers": (towers.parse, picture.towers_picture),
        "battleships": (battleships.parse, picture.battleships_picture),
        "rooms": (rooms.parse, picture.rooms_picture),
        "sudoku": (sudoku.parse, picture.sudoku_picture),
        "calcudoku": (calcudoku.parse, picture.calcudoku_picture),
        "futoshiki": (futoshiki.parse, picture.futoshiki_picture),
    }
    if kind in families:
        parse, draw = families[kind]
        return draw(parse(text), solution, interactive=interactive)
    board, rules, statements = load_expression_board(text)
    count_scope = object_count_scope(board, [*rules, *statements])
    if solution is None and (unknown := picture.unknown_object_icons(board)):
        print(f"warning: no icon for {', '.join(unknown)}; using text labels", file=sys.stderr)
    return picture.murdoku_picture(
        board,
        solution,
        role_statuses=role_statuses,
        count_scope=count_scope,
        interactive=interactive,
        language=language_of(text),
        names=story.Wording.read(text).words,
    )


def write_picture(
    kind: str,
    text: str,
    path: Path,
    solution: dict[str, Any] | None = None,
    role_statuses: dict[tuple[str, str], bool | None] | None = None,
    *,
    interactive: bool = False,
    expressions: bool = False,
) -> bool:
    """Save the puzzle as SVG or PNG (by `path`'s extension), with `solution` if given."""
    try:
        image = make_image(
            kind, text, solution, role_statuses, interactive=interactive, expressions=expressions
        )
        image.save(path)
    except ImportError:
        extra = "svg" if path.suffix.lower() == ".svg" else "png"
        print(
            f"--{extra} needs the picture extras: uv sync --extra {extra}",
            file=sys.stderr,
        )
        return False
    print(f"wrote {path}")
    return True


def _murdoku_lint(
    board: murdoku.Board, statements: Sequence[Statement], model: Model, text: str = ""
) -> list[str]:
    findings: list[str] = []
    for name in picture.unknown_object_icons(board):
        findings.append(
            f"warning: missing icon for {name}; the picture will use a text label "
            "(add it to icons.CATALOGUE and vendor it with scripts/vendor_emoji.py)"
        )
    if board.backdrop and icons.object_icon(board.backdrop) is None:
        findings.append(
            f"warning: unknown backdrop icon {board.backdrop} "
            "(not in icons.CATALOGUE or not vendored; see scripts/vendor_emoji.py)"
        )
    for name in sorted({name for name, _ in board.decorations}):
        if icons.object_icon(name) is None:
            findings.append(f"warning: unknown decoration icon {name}")

    try:
        presentation = load_presentation(text)
    except ValueError as error:
        findings.append(f"warning: booklet text: {error}")
    else:
        for person, figure in presentation.figures.items():
            if figure.icon and icons.object_icon(figure.icon) is None:
                findings.append(
                    f"warning: unknown icon {figure.icon} for {person} in Figures "
                    "(not in icons.CATALOGUE or not vendored; see scripts/vendor_emoji.py)"
                )

    candidate_squares = {
        model.value_of(literal) for person in board.people for literal in model.options(person)
    }
    for region, name in board.region_names.items():
        free_cells = [square for square in board.free if board.region_of(square) == region]
        if not free_cells:
            findings.append(f"warning: area {name} is fully blocked; nobody can stand there")
        elif not set(free_cells) & candidate_squares:
            findings.append(f"warning: unreachable area {name}; no person candidate remains")

    if text and not statements:
        _, rules, clues = load_expression_board(text)
        statements = [*rules, *clues]
    role_references = murdoku_expr_lint.referenced_roles(board, statements)
    for role in board.roles:
        if (
            role.allowed_counts != frozenset(range(len(board.people) + 1))
            or role.different_regions
            or role.eligible_people is not None
        ):
            role_references.add(role.name)
    for role in board.roles:
        if role.eligible_people is not None and len(role.eligible_people) == 1:
            (only,) = role.eligible_people
            findings.append(
                f"warning: role {role.name} can only be held by {only}; "
                f"state it about {only} instead of making it a role"
            )
    for role_name in sorted(board.role_names - role_references):
        findings.append(f"warning: role {role_name} is declared but unused")
    return findings


def _filled(model: Model, solution: dict[str, Any]) -> Model:
    """A copy of `model` with every variable set as in `solution`, for drawing.

    Raises Contradiction if the model had already ruled that value out, which
    would mean the compiler and the brute force disagree about the puzzle.
    """
    twin = model.clone()
    for var, value in solution.items():
        domain = twin.constraints[twin.domain_of(var)].literals
        (lit,) = (lit for lit in domain if twin.value_of(lit) == value)
        twin.assign(lit, "brute_force", "found by search")
    return twin


def _booklet(
    files: list[Path], requested: Any, suffix: str, solve: bool = True, expressions: bool = False
) -> int:
    """One booklet (.docx or .pdf), puzzles first and then solutions, for the puzzle `files`
    of any family; without files, for every example Murdoku. `solve=False` writes the puzzle
    pages only and does not solve anything."""
    if requested is not _DOCX_DEFAULT:
        out = requested
    elif not files:
        out = Path(f"booklet{suffix}")
    elif len(files) == 1:
        out = files[0].with_suffix(suffix)
    else:
        out = files[0].parent / f"booklet{suffix}"
    if not files:
        files = _murdoku_examples()
        if not files:
            print("found no Murdoku puzzles under examples/", file=sys.stderr)
            return 2
    if suffix == ".docx":
        return _write_booklet(files, out, solve=solve, expressions=expressions)
    from . import pdf_convert

    with tempfile.TemporaryDirectory() as folder:
        docx = Path(folder) / f"{out.stem}.docx"
        status = _write_booklet(files, docx, announce=False, solve=solve, expressions=expressions)
        if status:
            return status
        try:
            program = pdf_convert.docx_to_pdf(docx, out)
        except pdf_convert.ConversionError as exc:
            print(f"could not make a PDF: {exc}", file=sys.stderr)
            return 2
    pages = "then their solutions" if solve else "without solutions"
    print(f"wrote {out} ({len(files)} puzzles, {pages}; via {program})")
    return 0


def _murdoku_examples() -> list[Path]:
    """Every Murdoku puzzle under examples/ (test puzzles live in tests/puzzles)."""
    folder = Path("examples") if Path("examples").is_dir() else _EXAMPLES
    return [
        file
        for file in sorted(folder.glob("**/*.txt"))
        if detect(file.read_text(encoding="utf-8")) == "murdoku"
    ]


def _write_booklet(
    files: list[Path],
    out: Path,
    announce: bool = True,
    solve: bool = True,
    expressions: bool = False,
) -> int:
    needed = ("docx", "fontTools", "resvg_py")
    if any(importlib.util.find_spec(module) is None for module in needed):
        print("the booklet needs python-docx and resvg: uv sync --extra docx", file=sys.stderr)
        return 2
    from . import docx_export

    entries = []
    texts = {file: file.read_text() for file in set(files)}
    try:
        listing = collection.arrange(
            {file: detect(text) for file, text in texts.items()},
            {file: display_family(text, detect(text)) for file, text in texts.items()},
        )
    except ValueError as exc:
        print(f"could not read a puzzle: {exc}", file=sys.stderr)
        return 2
    for listed in listing:
        file, kind, text = listed.path, listed.kind, texts[listed.path]
        told = kind == "murdoku"
        try:
            model = _expression_model(text) if told else load(text, kind).model
        except ValueError as exc:
            print(f"could not read {file.name}: {exc}", file=sys.stderr)
            return 2
        start = model.clone(keep_log=True) if kind != "murdoku" or told else None
        fired = _Fired()
        result = Solver(model).solve(on_step=fired.append_step) if solve else None
        placed = None
        roles = None
        if result is not None and result.solved:
            placed = dict(result.assignment)
            if kind == "murdoku":
                placed = {k: v for k, v in placed.items() if not isinstance(v, bool)}
                roles = murdoku.role_statuses(load_board_layout(text), model)
        elif result is not None:
            print(f"warning: {file.name} is not solved by the rules; solution page omitted")
        entry = docx_export.Entry(
            text,
            file,
            placed,
            roles,
            kind,
            number=listed.number if len(listing) > 1 else 0,
            section=listed.section if len(listing) > 1 else "",
            expressions=told,
        )
        if told and placed is not None:
            assert start is not None
            narrative = worked_solution(kind, text, start, fired.items)
            entry = dataclasses.replace(entry, steps=narrative.paragraphs)
        if kind != "murdoku":
            steps = solving_steps(fired.items)
            pattern_first = False
            if placed is not None:
                assert start is not None
                narrative = worked_solution(kind, text, start, fired.items)
                if narrative.complete:
                    steps = narrative.paragraphs
                    pattern_first = True
                else:
                    steps = (story.phrase(text, "generic.trace_fallback"), *steps)
            entry = dataclasses.replace(
                entry,
                puzzle_image=make_image(kind, text),
                solution_image=make_image(kind, text, placed) if placed is not None else None,
                steps=steps,
                pattern_first=pattern_first,
            )
        entries.append(entry)
    docx_export.write_booklet(entries, out)
    if announce:
        pages = "then their solutions" if solve else "without solutions"
        print(f"wrote {out} ({len(entries)} puzzles, {pages})")
    return 0


def _expression_model(text: str) -> Model:
    board, rules, clues = load_expression_board(text)
    return compile_statements_with_origins(board, clues, rules=rules).model


def _readme_images(files: Sequence[Path]) -> Path | None:
    """The `docs/images` folder above the examples, where the README cards live."""
    for file in files:
        for folder in file.resolve().parents:
            images = folder / "docs" / "images"
            if images.is_dir():
                return images
    return None


def _section_previews(listed: Sequence[collection.Listed], images: Path | None) -> dict[str, str]:
    """The card picture each section shows, as a file name under `docs/images`."""
    previews: dict[str, str] = {}
    if images is None:
        return previews
    for item in listed:
        name = collection.SECTION_PREVIEWS.get(item.section)
        if name and (images / name).is_file():
            previews.setdefault(item.section, name)
    return previews


def _export(files: list[Path], out: Path, *, expressions: bool = False) -> int:
    """Write a browser bundle and interactive board per puzzle, and `index.json`, to `out`."""
    if importlib.util.find_spec("fontTools") is None:
        print("--export needs the picture extras: uv sync --extra svg", file=sys.stderr)
        return 2
    files = sorted(set(files), key=lambda path: path.name.casefold())
    stems = [file.stem for file in files]
    if clashes := sorted({stem for stem in stems if stems.count(stem) > 1}):
        print(f"--export needs unique file names; repeated: {', '.join(clashes)}", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    index = []
    failed = []
    texts = {file: file.read_text(encoding="utf-8") for file in files}
    kinds = {}
    for file, text in texts.items():
        try:
            kinds[file] = detect(text)
        except ValueError as exc:
            print(f"could not export {file.name}: {exc}", file=sys.stderr)
            failed.append(file.name)
    family_names = {file: display_family(texts[file], kind) for file, kind in kinds.items()}
    listing = collection.arrange(kinds, family_names)
    images = _readme_images(files)
    previews = _section_previews(listing, images)
    sections: set[str] = set()
    described: set[str] = set()
    for listed in listing:
        file, kind, text = listed.path, listed.kind, texts[listed.path]
        preview = previews.get(listed.section) if listed.section not in sections else None
        try:
            told = kind == "murdoku"
            model = _expression_model(text) if told else load(text, kind).model
            fired = _Fired()
            result = Solver(model.clone()).solve(on_step=fired.append_step)
            if not result.solved:
                raise ValueError("not solved by the rules")
            picture = make_image(
                kind, text, interactive=True, expressions=told, for_web=True
            ).to_svg()
            fired_rules = [rule for rule, _ in fired.items]
            narrative = worked_solution(kind, text, model, fired.items)
            data = web.bundle(
                text,
                kind,
                file.stem,
                model,
                result.assignment,
                picture,
                report.grade(fired_rules),
                not report.beyond_deduction(fired_rules),
                number=listed.number,
                section=listed.section,
                expressions=told,
                steps=narrative.paragraphs,
                steps_complete=narrative.complete,
            )
        except ValueError as exc:
            print(f"could not export {file.name}: {exc}", file=sys.stderr)
            failed.append(file.name)
            continue
        (out / f"{file.stem}.svg").write_text(picture, encoding="utf-8")
        (out / f"{file.stem}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        if preview is not None and images is not None:
            (out / preview).write_bytes((images / preview).read_bytes())
            sections.add(listed.section)
        # The section's family rules go on its first entry, like its card picture.
        rules = None
        if listed.section not in described:
            described.add(listed.section)
            rules = web.section_rules(listed.section, data["family"]) or None
        index.append(web.index_entry(data, preview=preview, rules=rules))
    (out / "index.json").write_text(
        json.dumps(
            {"schema": web.SCHEMA, "license": web.LICENSE, "puzzles": index},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    print(f"wrote {len(index)} puzzles to {out}")
    return 1 if failed else 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Exact-cover puzzle solver")
    parser.add_argument(
        "puzzles",
        nargs="*",
        metavar="PUZZLE",
        help=(
            "puzzle file(s) or glob pattern(s); quote a pattern to let the program "
            "expand it; --docx and --pdf put them in one booklet (without puzzles: every "
            "Murdoku in examples/)"
        ),
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="narrate each deduction")
    parser.add_argument(
        "--step", "-s", action="store_true", help="redraw and pause after each deduction"
    )
    parser.add_argument(
        "--track-person",
        metavar="PERSON",
        help="Murdoku only: trace a person's live squares and region-overlap companions",
    )
    parser.add_argument("--type", choices=["auto", *KINDS], default="auto")
    parser.add_argument(
        "--expressions",
        action="store_true",
        help="compatibility flag; Murdoku always uses the expression grammar",
    )
    instead = parser.add_mutually_exclusive_group()
    instead.add_argument(
        "--show-model",
        action="store_true",
        help="explain the compiled model and the solving algorithm, then stop",
    )
    instead.add_argument(
        "--brute-force",
        action="store_true",
        help="search for every solution without the engine, to check uniqueness",
    )
    instead.add_argument(
        "--explain",
        action="store_true",
        help="explain the solution step by step, by the patterns a person would spot",
    )
    instead.add_argument(
        "--grade",
        action="store_true",
        help="print only the puzzle's grade: the hardest rule the solve needed",
    )
    instead.add_argument(
        "--lint",
        action="store_true",
        help="Murdoku only: check declarations, icons, reachable areas, and role usage",
    )
    instead.add_argument(
        "--require-forward",
        action="store_true",
        help="Murdoku only: lint and require a solve without what_if",
    )
    parser.add_argument(
        "--png",
        nargs="?",
        type=Path,
        const=_PNG_DEFAULT,
        metavar="FILE",
        help=(
            "write the puzzle as a picture to FILE (default: beside the puzzle), and once solved "
            "the solution to FILE with '-solution' before the extension (rasterised from the "
            "SVG picture; needs resvg: uv sync --extra png)"
        ),
    )
    parser.add_argument(
        "--svg",
        nargs="?",
        type=Path,
        const=_PNG_DEFAULT,
        metavar="FILE",
        help=(
            "write the puzzle as an SVG picture to FILE (default: beside the puzzle), and once "
            "solved the solution to FILE with '-solution' before the extension (needs "
            "fonttools: uv sync --extra svg)"
        ),
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help=(
            "with --svg: draw the puzzle as the interactive variant (every cell an element "
            "with an id such as r3c4, no solution, no crosses on blocked squares); no "
            "solution picture is written"
        ),
    )
    parser.add_argument(
        "--docx",
        nargs="?",
        type=Path,
        const=_DOCX_DEFAULT,
        metavar="FILE",
        help=(
            "write an editable Word booklet to FILE (default: beside the puzzle, or "
            "booklet.docx for a glob or no puzzle files): all puzzles (without puzzle "
            "files: every Murdoku in examples/), numbered and grouped by family and "
            "category folder, then all solutions (needs python-docx: "
            "uv sync --extra docx)"
        ),
    )
    parser.add_argument(
        "--pdf",
        nargs="?",
        type=Path,
        const=_DOCX_DEFAULT,
        metavar="FILE",
        help=(
            "write the --docx booklet as PDF instead, with the same puzzles and default "
            "name (booklet.pdf); converted with LibreOffice, or on macOS Microsoft Word "
            "or Pages (needs uv sync --extra docx)"
        ),
    )
    parser.add_argument(
        "--nosolution",
        action="store_true",
        help=(
            "show or write only the puzzle, without solving: omit solution pictures and "
            "booklet pages; cannot be combined with --export or solving options"
        ),
    )
    parser.add_argument(
        "--export",
        type=Path,
        metavar="DIR",
        help=(
            "write the puzzles for the web site to DIR: per puzzle a JSON bundle and the "
            "interactive SVG board, plus index.json (needs fonttools: uv sync --extra svg)"
        ),
    )
    args = parser.parse_args(argv)
    booklets = [(v, suffix) for v, suffix in ((args.docx, ".docx"), (args.pdf, ".pdf")) if v]
    if args.nosolution:
        conflicts = (
            ("--export", args.export is not None),
            ("--brute-force", args.brute_force),
            ("--explain", args.explain),
            ("--grade", args.grade),
            ("--require-forward", args.require_forward),
            ("--track-person", args.track_person is not None),
            ("--verbose", args.verbose),
            ("--step", args.step),
        )
        for option, enabled in conflicts:
            if enabled:
                parser.error(f"--nosolution cannot be combined with {option}")
    if not args.puzzles:
        if not booklets or args.export is not None:
            parser.error("give one or more puzzle files (only --docx and --pdf need none)")
        return max(
            _booklet([], value, suffix, solve=not args.nosolution, expressions=args.expressions)
            for value, suffix in booklets
        )
    paths = _expand_patterns(args.puzzles)
    if paths is None:
        return 2
    for option, value in (("--png", args.png), ("--svg", args.svg)):
        if value not in (None, _PNG_DEFAULT) and len(paths) > 1:
            parser.error(f"{option} FILE needs a single puzzle; use {option} alone for several")
    if args.interactive and args.svg is None:
        parser.error("--interactive needs --svg")
    if args.export is not None:
        return _export(paths, args.export, expressions=args.expressions)
    if booklets:
        return max(
            _booklet(paths, value, suffix, solve=not args.nosolution, expressions=args.expressions)
            for value, suffix in booklets
        )
    status = 0
    for path in paths:
        status = max(status, _solve_one(args, path, parser))
    return status


def _expand_patterns(patterns: Sequence[str]) -> list[Path] | None:
    """Existing paths as given; anything else is a glob spec. None if one matches nothing."""
    found: list[Path] = []
    for spec in patterns:
        matches = [spec] if Path(spec).exists() else sorted(glob.glob(spec, recursive=True))
        files = [Path(match) for match in matches if Path(match).is_file()]
        if not files:
            print(f"no such file: {spec}", file=sys.stderr)
            return None
        found.extend(files)
    return found


def _murdoku_count_progress(
    compilation: ExpressionCompilation, text: str
) -> tuple[tuple[str, tuple[int, ...]], ...]:
    """Pair count-bearing statements with their lowered COUNT constraints."""
    used_origins: set[int] = set()
    progress = []
    for statement, sentence in story.global_count_statements(text):
        origin_index = next(
            (
                index
                for index, origin in enumerate(compilation.origins)
                if index not in used_origins and origin.statement == statement
            ),
            None,
        )
        if origin_index is None:
            raise ValueError(f"count statement has no compiler origin: {sentence}")
        used_origins.add(origin_index)
        origin = compilation.origins[origin_index]
        constraint_ids = tuple(
            constraint_id
            for constraint_id, origins in compilation.constraint_origins.items()
            if origin in origins and compilation.model.constraints[constraint_id].kind is Kind.COUNT
        )
        progress.append((sentence, constraint_ids))
    return tuple(progress)


def _solve_one(args: argparse.Namespace, path: Path, parser: argparse.ArgumentParser) -> int:
    picture_paths = [
        path.with_suffix(suffix) if option is _PNG_DEFAULT else option
        for option, suffix in ((args.png, ".png"), (args.svg, ".svg"))
        if option is not None
    ]
    if not path.exists():
        print(f"no such file: {path}", file=sys.stderr)
        return 2
    text = path.read_text()
    kind = detect(text) if args.type == "auto" else args.type
    if args.expressions and kind != "murdoku":
        parser.error("--expressions is only available for Murdoku")
    use_expressions = kind == "murdoku"
    expression_compiled: ExpressionCompilation | None = None
    if use_expressions:
        try:
            expression_board, expression_rules, expression_clues = load_expression_board(text)
            expression_statements = [*expression_rules, *expression_clues]
            if args.lint or args.require_forward:
                murdoku_expression_words.ExpressionWords.read(expression_board, text)
                errors = murdoku_expr_lint.vacuous_errors(expression_board, expression_statements)
                if errors:
                    for error in errors:
                        print(f"lint error: {error}")
                    return 1
            if args.brute_force:
                count_progress: tuple[tuple[str, tuple[int, ...]], ...] = tuple(
                    (sentence, ()) for _, sentence in story.global_count_statements(text)
                )
                expression_puzzle = Puzzle(
                    "murdoku",
                    murdoku.compile_board(expression_board),
                    partial(murdoku.render, expression_board, count_progress=count_progress),
                )
                print(expression_puzzle.draw("Start"))
                return brute_force(expression_puzzle, text, expressions=True)
            compiled = compile_statements_with_origins(
                expression_board, expression_clues, rules=expression_rules
            )
        except (ValueError, NotImplementedError) as exc:
            prefix = "lint error in" if args.lint or args.require_forward else "could not read"
            print(f"{prefix} {path.name}: {exc}", file=sys.stderr)
            return 1 if args.lint or args.require_forward else 2
        if args.lint or args.require_forward:
            findings = _murdoku_lint(expression_board, expression_statements, compiled.model, text)
            findings.extend(
                f"warning: {warning}"
                for warning in murdoku_expr_lint.role_negation_warnings(
                    expression_board, expression_statements
                )
            )
            findings.extend(
                f"warning: {warning}"
                for warning in murdoku_expr_lint.size_budget_warnings(expression_board, compiled)
            )
            for finding in findings:
                print(finding)
            if not findings:
                print("lint: no issues found")
            if args.require_forward:
                forward_rules = tuple(rule for rule in DEFAULT_RULES if rule.name != "what_if")
                forward_result = Solver(compiled.model.clone(), forward_rules).solve()
                if not forward_result.solved:
                    detail = (
                        f": {forward_result.contradiction}" if forward_result.contradiction else ""
                    )
                    print(
                        f"lint error: puzzle does not solve using forward rules "
                        f"without what_if{detail}",
                        file=sys.stderr,
                    )
                    return 1
                print("require-forward: solved without what_if")
            return 0
        if args.grade:
            expression_fired: list[str] = []
            expression_result = Solver(compiled.model).solve(
                on_step=lambda rule, steps: expression_fired.append(rule)
            )
            print(report.grade(expression_fired) if expression_result.solved else "unsolved")
            return 0 if expression_result.solved else 1
        expression_compiled = compiled
        count_progress = _murdoku_count_progress(compiled, text)
        puzzle = Puzzle(
            kind,
            compiled.model,
            partial(
                murdoku.render,
                expression_board,
                count_progress=count_progress,
                count_scope=object_count_scope(expression_board, expression_statements),
            ),
        )
    else:
        if (args.lint or args.require_forward) and kind != "murdoku":
            parser.error("--lint and --require-forward are only available for Murdoku")
        try:
            puzzle = load(text, kind)
        except ValueError as exc:
            if args.lint or args.require_forward:
                print(f"lint error in {path.name}: {exc}", file=sys.stderr)
                return 1
            print(f"could not read {path.name}: {exc}", file=sys.stderr)
            return 2

    model = puzzle.model
    track_board: murdoku.Board | None = None
    if args.track_person:
        if kind != "murdoku":
            parser.error("--track-person is only available for Murdoku")
        if (
            args.show_model
            or args.brute_force
            or args.explain
            or args.grade
            or args.lint
            or args.require_forward
        ):
            parser.error("--track-person requires a normal solve")
        track_board = load_board_layout(text)
        if args.track_person not in track_board.people:
            parser.error(
                f"unknown person {args.track_person!r}; have {', '.join(track_board.people)}"
            )
    if args.grade:
        fired: list[str] = []
        result = Solver(model).solve(on_step=lambda rule, steps: fired.append(rule))
        print(report.grade(fired) if result.solved else "unsolved")
        return 0 if result.solved else 1
    print(
        f"{kind}: {model.num_literals} literals, {len(model.constraints)} constraints, "
        f"{len(model.relations)} relations"
    )
    print(puzzle.draw("Start"))
    if args.track_person:
        assert track_board is not None
        print(murdoku.track_person_status(track_board, model, args.track_person))
    if picture_paths:
        role_statuses = None
        if kind == "murdoku":
            role_board = track_board
            if role_board is None:
                role_board = load_board_layout(text)
            role_statuses = murdoku.role_statuses(role_board, model)
        for picture_path in picture_paths:
            interactive = args.interactive and picture_path.suffix.lower() == ".svg"
            if not write_picture(
                kind,
                text,
                picture_path,
                role_statuses=role_statuses,
                interactive=interactive,
                expressions=use_expressions,
            ):
                return 2

    if args.show_model:
        description = (
            murdoku_expression_report.describe(expression_compiled)
            if expression_compiled is not None
            else report.describe(model)
        )
        print(f"\n{description}")
        return 0
    if args.nosolution:
        return 0
    if args.brute_force:
        return brute_force(puzzle, text)
    if args.explain:
        explanation = pattern_story(kind, text, model)
        print(f"\n{explanation.markdown()}")
        return 0 if explanation.complete else 2

    used: list[str] = []

    def on_step(rule: str, steps: Sequence[Step]) -> None:
        used.append(rule)
        if not (args.verbose or args.step or args.track_person):
            return
        narrate(rule, steps)
        if expression_compiled is not None:
            labels = {
                origin.label
                for step in steps
                for origin in expression_compiled.origins_for_step(step)
            }
            if labels:
                print(f"  from {', '.join(sorted(labels))}")
        if args.track_person:
            assert track_board is not None
            print(murdoku.track_person_status(track_board, model, args.track_person))
        if args.step:
            print(puzzle.draw("After this step", steps))
            try:
                input("\n[enter] ")
            except EOFError:
                raise SystemExit(0) from None

    result = Solver(model).solve(on_step=on_step)

    if result.solved:
        print(puzzle.draw("Solved"))
        if picture_paths and not args.interactive:
            roles = None
            if kind == "murdoku":
                board = load_board_layout(text)
                roles = murdoku.role_statuses(board, model)
            for picture_path in picture_paths:
                solved = picture_path.with_stem(f"{picture_path.stem}-solution")
                write_picture(
                    kind, text, solved, result.assignment, roles, expressions=use_expressions
                )
    elif result.contradiction:
        print(puzzle.draw("Stuck"))
        print(f"\ncontradiction: {result.contradiction}")
    else:
        print(puzzle.draw("As far as the rules go"))
        undecided = [v for v in model.variables if v not in result.assignment]
        print(f"\n{len(undecided)} undecided: {', '.join(undecided)}")
        print(f"needs a rule beyond {'/'.join(rule.name for rule in DEFAULT_RULES)}.")

    print(f"\n{result.iterations} iterations, {len(model.log)} deductions logged")
    print(report.rules_used(used))
    return 0 if result.solved else 1


if __name__ == "__main__":
    sys.exit(main())
