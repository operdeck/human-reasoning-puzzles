"""Pictures of puzzles, drawn as SVG from the puzzle itself.

This is the one renderer: every family draws on an `svg.Canvas`, and PNG
(`--png`, README images) and the Word booklets are rasterised from that SVG.
Symbols come from the icon registry in `csp.icons`.

Every picture function takes the puzzle and an optional solution, and draws
one of three variants:

- blank: the puzzle only (no solution given),
- solution: the solved board, solved items in blue,
- interactive (`interactive=True`): the puzzle only, every cell a transparent
  element with an id such as `r3c4`.

Murdoku follows the style of the printed puzzles: region fills (darker where
an object stands), optional diagonal hatching, thick dark lines between
regions and thin white lines inside them, an icon per object, name tags for
people, and a legend. An object without an icon gets its name written in
the square.

Sudoku and Calcudoku share the look: thick lines around boxes or cages, thin
ones inside, givens in black and solved numbers in blue. Calcudoku cages get
pastel fills, no two touching cages alike, and their target in the corner.
"""

import math
import textwrap
from collections.abc import Callable, Collection, Hashable, Iterable, Mapping, Sequence
from contextlib import nullcontext
from dataclasses import dataclass
from typing import Any

from . import icons
from .akari import Puzzle as Akari
from .akari import cell_name as akari_cell
from .battleships import Puzzle as Battleships
from .binairo import ONE_COLOUR, ZERO_COLOUR
from .binairo import Puzzle as Binairo
from .binairo import cell_name as binairo_cell
from .bridges import Puzzle as Bridges
from .bridges import cell_name as bridges_cell
from .bridges import pair_name as bridges_pair
from .calcudoku import Puzzle as Calcudoku
from .calcudoku import cell_name as calcudoku_cell
from .coloured_shikaku import Puzzle as ColouredShikaku
from .coloured_shikaku import unpack as coloured_placement
from .dominosa import Puzzle as Dominosa
from .dominosa import cell_assignment as dominosa_halves
from .futoshiki import Puzzle as Futoshiki
from .futoshiki import cell_name as futoshiki_cell
from .hidato import Puzzle as Hidato
from .hidato import cell_assignment as hidato_numbers
from .hidato import parse_cell as hidato_cell
from .hitori import Puzzle as Hitori
from .hitori import cell_name as hitori_cell
from .kakurasu import Puzzle as Kakurasu
from .kakuro import Puzzle as Kakuro
from .kakuro import cell_name as kakuro_cell
from .magnets import Puzzle as Magnets
from .magnets import cell_name as magnets_cell
from .magnets import polarity as magnets_polarity
from .mapcolour import Puzzle as MapColour
from .minesweeper import Puzzle as Minesweeper
from .minesweeper import cell_name as minesweeper_cell
from .mosaic import Puzzle as Mosaic
from .mosaic import cell_name as mosaic_cell
from .murdoku import Board, Square, upper_first
from .pattern import Puzzle as Pattern
from .pattern import cell_name as pattern_cell
from .rectangles import Puzzle as Rectangles
from .rectangles import parse_cell as rectangle_cell
from .rectangles import parse_rect as rectangle_of
from .rooms import Puzzle as RoomsPuzzle
from .rooms import Room as RoomPlan
from .slitherlink import Puzzle as Slitherlink
from .slitherlink import cell_name as slitherlink_cell
from .slitherlink import point_name as slitherlink_point
from .square_jam import NONE as NO_SQUARE
from .square_jam import Puzzle as SquareJam
from .starbattle import Puzzle as StarBattle
from .starbattle import cell_assignment as starbattle_cell_assignment
from .starbattle import cell_name as starbattle_cell
from .sudoku import Puzzle as Sudoku
from .sudoku import box_size
from .sudoku import cell_name as sudoku_cell
from .suguru import Puzzle as Suguru
from .suguru import cell_name as suguru_cell
from .svg import MAP_COLOURS, Canvas, pastel
from .tents import Puzzle as Tents
from .thermometers import Puzzle as Thermometers
from .thermometers import cell_name as thermometers_cell
from .towers import Puzzle as Towers
from .towers import cell_name as towers_cell
from .undead import Puzzle as Undead
from .undead import cell_name as undead_cell
from .unique_marker import INACTIVE
from .unique_marker import Puzzle as UniqueMarker
from .unique_marker import unpack as tetromino_placement

INK = (26, 26, 26)
WHITE = (255, 255, 255)
DOOR_WOOD = (117, 75, 47)
SOLVED = (33, 90, 200)  # numbers the solver filled in
EXTRA = (214, 214, 214)  # extra houses, grey as NRC prints them
THIN = (190, 190, 190)
MARK_FILL = (246, 249, 229)
MARK_INK = (57, 89, 66)
MARK_ALONE = (120, 52, 138)  # cue: whoever stands here must be alone
MARK_NOT_ALONE = (191, 92, 23)  # cue: whoever stands here must not be alone
COUNT_SCOPE = (45, 110, 155)
WATER = (43, 116, 178)  # the ripple in a water cell
TONGUE = (232, 106, 126)  # the puppy's tongue, see icons.PUPPY
# Used for regions the puzzle file gives no colour.
PALETTE = ["#F3C8C0", "#FADFB5", "#CBE6B9", "#D8D2F0", "#C4DCF2", "#BEE5D6", "#F3EDA2",
           "#DCDCDC", "#E0A79C", "#A9D6F0"]  # fmt: skip

type RGB = tuple[int, int, int]
type Box = tuple[int, int, int, int]
type Cell = tuple[int, int]


def _mark_cue(condition: str | None, cell: int) -> tuple[RGB, tuple[float, float]]:
    """Colour and dash pattern for a mark's dashed cue on the board.

    Every marked square gets a dashed ring so it reads as special. The occupant
    rules differ in dash *style* as well as colour, so they stay distinguishable
    without relying on hue: "alone" is a short even dash, "not_alone" a long dash
    with a short gap. A plain mark (no occupant rule) takes the neutral special
    colour with a medium dash.
    """
    if condition == "alone":
        return MARK_ALONE, (max(2.0, cell / 26), max(2.0, cell / 26))
    if condition == "not_alone":
        return MARK_NOT_ALONE, (max(5.0, cell / 9), max(2.0, cell / 26))
    return COUNT_SCOPE, (max(3.0, cell / 15), max(2.0, cell / 22))


@dataclass(frozen=True)
class Mark:
    """A registry icon to draw in a cell, taking `scale` of the cell."""

    name: str
    scale: float = 0.72


type Value = str | int | Mark | None


def cell_id(row: int, col: int) -> str:
    """The id of a cell in the interactive variant, as in the solver: r1c1 is top left."""
    return f"r{row + 1}c{col + 1}"


def murdoku_picture(
    board: Board,
    placed: Mapping[str, Square] | None = None,
    *,
    role_statuses: Mapping[tuple[str, str], bool | None] | None = None,
    count_scope: Collection[Square] = (),
    cell: int = 120,
    coordinates: bool = True,
    legend: bool = True,
    labels: bool = True,
    show_roles: bool = True,
    show_marks: bool = True,
    show_attributes: bool = True,
    interactive: bool = False,
    language: str = "en",
    area_tags: bool = True,
    count_texts: Sequence[str] | None = None,
    count_lines: bool = False,
    names: Mapping[str, str] | None = None,
) -> Canvas:
    """The board, with `placed` people drawn on their squares if given.

    Without `legend` the picture is square, for documents with their own legend.
    With `labels` the board names each region in a small tag, and the legend
    then leaves out the region swatches.
    Without `show_roles` the legend leaves out the solver's role lines; without
    `show_marks` or `show_attributes` it leaves their keys out too, for a
    document that states them in the rules or in a list beside the board.
    Without `area_tags` it leaves out the area tags (for documents that state
    them). `names` gives the display names (`Words:`) for people's tags and the
    legend. `language` ("en" or "nl") sets the legend wording; `count_texts` gives
    the plain-language global counts (from `story`), else their clue syntax.
    By default the surrounding clues or rules state the counts. Set `count_lines`
    to include them in a standalone picture. An interactive picture has no
    legend: the player panel explains the symbols.
    """
    if interactive:
        legend = False
    margin = _murdoku_margin(board, cell, coordinates)
    # Solver assignments also hold role booleans; only squares are people.
    placed = {k: v for k, v in (placed or {}).items() if isinstance(v, Square)}
    if interactive:
        placed = {}
    side = board.size * cell
    key = (
        _Legend(
            board,
            cell,
            role_statuses or {},
            show_roles,
            language,
            regions=not labels,
            area_tags=area_tags,
            marks=show_marks,
            attributes=show_attributes,
            names=names,
            count_texts=count_texts,
            count_lines=count_lines,
        )
        if legend
        else None
    )
    # A backdrop widens the margin; the coordinates stay beside the board.
    reach = int(side * BACKDROP_REACH) if board.backdrop else 0
    height = side + 2 * margin + reach + (key.height if key else 0)
    headroom = _backdrop_headroom(board.backdrop, margin, side) if board.backdrop else 0
    compact_view_box = None
    if interactive:
        compact_margin = _murdoku_margin(board, cell, coordinates, backdrop=False)
        start = margin - compact_margin
        compact_side = side + 2 * compact_margin
        compact_view_box = (start, start, compact_side, compact_side)
    canvas = Canvas(side + 2 * margin, height, headroom=headroom, compact_view_box=compact_view_box)
    fills = _fills(board)

    def box(sq: Square) -> Box:
        x, y = margin + sq.col * cell, margin + sq.row * cell
        return x, y, x + cell, y + cell

    if board.backdrop:
        _backdrop(canvas, board.backdrop, margin, side)
    blocked = board.blocked
    # A count's dashed scope ring points at what it counts, but a square that is
    # already part of a mark carries that mark's own cue, so ring scope only the
    # unmarked squares it counts (avoids a second, misleading ring).
    marked = {square for mark in board.marks for square in mark.cells}
    count_scope = set(count_scope) - marked
    for r in range(board.size):
        for c in range(board.size):
            sq = Square(r, c)
            fill = fills[board.region_of(sq)]
            canvas.rectangle(box(sq), fill=_darker(fill) if sq in blocked else fill)
    _hatch(canvas, board, box, cell)
    _walls(
        canvas,
        board.size,
        margin,
        cell,
        lambda a, b: board.regions[a[0]][a[1]] == board.regions[b[0]][b[1]],
    )
    _draw_edge_item_doors(canvas, board, margin, cell)
    _scope_outline(canvas, board, count_scope, box, cell)

    occupied = set(placed.values())
    for obj in board.objects:
        name = obj.name
        piece = obj.squares
        x0, y0, _, _ = box(min(piece))
        _, _, x1, y1 = box(max(piece))
        base = name.rstrip("0123456789").rstrip("_").lower()
        # Seats (bench/bank) keep their shape: a vertical seat is turned, never stretched.
        seat = base in SEAT_NAMES
        stretch = len(piece) > 1 and not seat
        if base in WELL_NAMES:
            icons.draw(canvas, "well", (x0, y0, x1, y1), stretch=True)
        elif base in TILED_NAMES and (
            obj.kind == "blocking" or icons.OBJECT_ICONS[base] == "rails"
        ):
            for square in piece:
                icons.draw(canvas, icons.OBJECT_ICONS[base], box(square), stretch=True)
        elif obj.kind == "standable":
            long_vertical = y1 - y0 > x1 - x0
            # The drawings have their back at the top; a side turns the back to that wall.
            if obj.side is not None:
                rotate = BACK_TURN[obj.side]
            else:
                rotate = 90 if (base == "bed" or seat) and long_vertical else 0
            # Standable objects are drawn faint: figures stand on them.
            with canvas.group(opacity=STANDABLE_OPACITY):
                if seat:
                    # Keep the seat's proportions and fit it to the whole footprint.
                    _icon(
                        canvas, name, (x0, y0, x1, y1), cell, scale=0.9, rotate=rotate, fit_box=True
                    )
                elif occupied & set(piece) and not stretch:
                    y1 = y0 + int(cell * 0.62)  # leave room for the name tag below
                    _icon(canvas, name, (x0, y0, x1, y1), cell, scale=0.95, rotate=rotate)
                else:
                    _icon(canvas, name, (x0, y0, x1, y1), cell, stretch=stretch, rotate=rotate)
        else:
            icon = icons.object_icon(name)
            vertical = y1 - y0 > x1 - x0
            rotate = 90 if icon is not None and icon.name in TURNED_ICONS and vertical else 0
            _icon(canvas, name, (x0, y0, x1, y1), cell, stretch=stretch, rotate=rotate)
        if base in {"bridge", "brug", "tunnel"}:
            _draw_object_seams(canvas, board, piece, margin, cell, within=base != "tunnel")
    for item in board.edge_items:
        if item.kind == "window" and item.side is not None:
            _draw_wall_window(canvas, box(item.cells[0]), item.side, cell)
        elif item.kind == "window":
            _icon(canvas, item.name, box(item.cells[0]), cell, scale=0.42)
    for point in board.point_objects:
        row2, col2 = point.anchor
        x = margin + (col2 - 1) * cell // 2
        y = margin + (row2 - 1) * cell // 2
        radius = cell // 3
        area = (x - radius, y - radius, x + radius, y + radius)
        if icons.object_icon(point.name) is None:
            _badge(canvas, point.name, area, cell)
        else:
            _icon(canvas, point.name, area, cell)
    for name, (row2, col2) in board.decorations:
        x = margin + (col2 - 1) * cell // 2
        y = margin + (row2 - 1) * cell // 2
        radius = cell // 3
        _icon(canvas, name, (x - radius, y - radius, x + radius, y + radius), cell)
    # Every mark gets a dashed ring so its squares read as special; a mark with an
    # occupant rule ("must / must not be alone") uses a colour and dash style of
    # its own (the legend says which rule a named mark carries).
    for mark in board.marks:
        cue_colour, cue_dash = _mark_cue(mark.occupant_condition, cell)
        cue_width = max(2, cell // 40)
        inset = max(2, cell // 10)
        for square in mark.cells:
            x0, y0, x1, y1 = box(square)
            canvas.ellipse(
                (x0 + inset, y0 + inset, x1 - inset, y1 - inset),
                outline=cue_colour,
                width=cue_width,
                dash=cue_dash,
            )
    marks_by_cell: dict[Square, list[str]] = {}
    for mark in board.marks:
        for square in mark.cells:
            marks_by_cell.setdefault(square, []).append(mark.name)
    for square, mark_names in marks_by_cell.items():
        x0, y0, _, _ = box(square)
        pad = max(3, cell // 24)
        area = (x0 + pad, y0 + pad, x0 + pad + cell // 3, y0 + pad + cell // 4)
        canvas.rounded_rectangle(
            area,
            radius=max(2, cell // 30),
            fill=MARK_FILL,
            outline=MARK_INK,
            width=max(1, cell // 50),
        )
        initials = "/".join(name[:2].upper() for name in sorted(mark_names))
        _centred_text(canvas, initials, area, max(8, cell // 12), MARK_INK, max_width=cell // 3)
    if labels:
        _region_labels(canvas, board, box, cell, set(placed.values()))
    standable = board.squares_of(obj.name for obj in board.standable_objects)
    for person, sq in placed.items():
        shown = upper_first(_bare_name((names or {}).get(person, person)))
        _name_tag(canvas, shown, box(sq), cell, low=sq in standable)

    if coordinates:
        _coordinates(canvas, board.size, margin, cell, gap=cell // 4 if reach else None)
    if key:
        key.draw(canvas, margin, margin + side + reach + cell // 3)
    if interactive:
        _cells(canvas, board.size, margin, margin, cell)
    return canvas


STANDABLE_OPACITY = 0.55
# The count-scope ring points at what a clue counts; it is not a state of a square.
SCOPE_OPACITY = 0.7


def _region_components(squares: set[Square]) -> Iterable[set[Square]]:
    remaining = squares.copy()
    while remaining:
        seed = min(remaining)
        remaining.remove(seed)
        component = {seed}
        pending = [seed]
        while pending:
            sq = pending.pop()
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                neighbor = Square(sq.row + dr, sq.col + dc)
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    component.add(neighbor)
                    pending.append(neighbor)
        yield component


def _region_labels(
    canvas: Canvas,
    board: Board,
    box: Callable[[Square], Box],
    cell: int,
    occupied: set[Square] | None = None,
) -> None:
    """A small name tag in each connected part of a region.

    Squares with an object, a mark, a top-wall window, a point object near their top edge or
    a placed person are passed over when the region has another; a long name may run on
    into the next square of the same region.
    """
    occupied = occupied or set()
    taken = {sq for obj in board.objects for sq in obj.squares}
    taken |= {sq for mark in board.marks for sq in mark.cells}
    crowded = {
        Square(r, c)
        for point in board.point_objects
        for r in range(board.size)
        for c in range(board.size)
        if point.anchor[0] in (2 * r + 1, 2 * r + 2)
        and point.anchor[1] in range(2 * c + 1, 2 * c + 4)
    }
    crowded |= {
        item.cells[0] for item in board.edge_items if item.kind == "window" and item.side == "top"
    }
    fills = _fills(board)
    size = max(8, cell // 7)
    pad = max(2, cell // 24)
    for rid, name in board.region_names.items():
        squares = {
            Square(r, c)
            for r in range(board.size)
            for c in range(board.size)
            if board.region_of(Square(r, c)) == rid
        }
        text = upper_first(name.replace("_", " "))
        wide = canvas.textlength(text, size) > cell - 4 * pad
        for component in _region_components(squares):
            sq = min(
                component,
                key=lambda s: (s in taken or s in board.blocked, s in crowded, s in occupied, s),
            )
            x0, y0, x1, _ = box(sq)
            right = Square(sq.row, sq.col + 1)
            if wide and right in component and right not in taken and right not in board.blocked:
                x1 = box(right)[2]
            tag = (x0 + pad, y0 + pad, x1 - pad, y0 + pad + int(size * 1.5))
            with canvas.group(opacity=0.9, class_name="area-label"):
                canvas.rounded_rectangle(
                    tag,
                    radius=max(2, cell // 16),
                    fill=WHITE,
                    outline=_darker(fills[rid], 0.6),
                    width=max(1, cell // 60),
                )
            _centred_text(canvas, text, tag, size, INK, max_width=tag[2] - tag[0] - 2 * pad)


BACKDROP_REACH = 0.08  # how far a backdrop reaches past each board side, in board sides
BACKDROP_OPACITY = 0.85


def _backdrop(canvas: Canvas, name: str, margin: int, side: int) -> None:
    """Draw `name` (an icon name or `U+XXXX`) centred behind the board, reaching
    `BACKDROP_REACH` board sides past it, so the board seems to lie on it."""
    icon = icons.object_icon(name)
    if icon is None:
        return
    reach = int(side * BACKDROP_REACH)
    middle = margin + side // 2
    half = side // 2 + reach
    with canvas.group(opacity=BACKDROP_OPACITY, class_name="backdrop"):
        box = (middle - half, middle - half, middle + half, middle + half)
        icons.draw(canvas, icon, box, crop=True, stretch=True)


def _backdrop_headroom(name: str, margin: int, side: int) -> int:
    """Pixels a backdrop sticks out above the picture: a drawing with `bounds`
    (a cat with its ears) may reach past the part that lies behind the board."""
    icon = icons.object_icon(name)
    if icon is None or icon.bounds is None:
        return 0
    reach = int(side * BACKDROP_REACH)
    above = icon.bounds[1] - icon.view[1]
    scale = (side + 2 * reach) / (icon.bounds[3] - icon.bounds[1])
    return max(0, math.ceil(above * scale) - (margin - reach))


def _murdoku_margin(board: Board, cell: int, coordinates: bool, *, backdrop: bool = True) -> int:
    """Room around the board, widened so point objects on the outer edge are not clipped
    and a backdrop shows around the board.

    A point icon reaches `0.72 * cell / 3` (about 0.24 cell) past its anchor.
    Coordinate labels sit halfway into the top and left margins, so a point on
    those edges gets extra room to keep its icon off the labels.
    """
    if backdrop and board.backdrop:
        return int(board.size * cell * BACKDROP_REACH) + cell // 4
    outer = {1, 2 * board.size + 1}
    anchors = [point.anchor for point in board.point_objects]
    anchors += [anchor for _, anchor in board.decorations]
    if not coordinates:
        on_edge = any(set(anchor) & outer for anchor in anchors)
        return cell // 4 + cell // 20 if on_edge else cell // 6
    top_left = any(1 in anchor for anchor in anchors)
    return cell // 2 + cell // 4 if top_left else cell // 2


def _badge(canvas: Canvas, name: str, area: Box, cell: int) -> None:
    """A small labelled disc for a point object without a picture icon."""
    x0, y0, x1, y1 = area
    pad = (x1 - x0) // 10
    disc = (x0 + pad, y0 + pad, x1 - pad, y1 - pad)
    canvas.ellipse(disc, fill=(255, 255, 255), outline=INK, width=max(1, cell // 60))
    _centred_text(canvas, name[:3], disc, max(8, cell // 8), INK, max_width=x1 - x0 - 4 * pad)


# Objects drawn with the registry's own drawings because Noto Emoji has no suitable picture.
CARPET_NAMES = frozenset(name for name, icon in icons.OBJECT_ICONS.items() if icon == "carpet")
WELL_NAMES = frozenset(name for name, icon in icons.OBJECT_ICONS.items() if icon == "well")
# Objects drawn once per square, so a long stretch of them repeats rather than stretches.
TILED_NAMES = frozenset(
    name for name, icon in icons.OBJECT_ICONS.items() if icon in ("rails", "water")
)
BACK_TURN = {"top": 0, "left": 90, "bottom": 180, "right": 270}
# Wide blocking drawings that turn on a vertical footprint instead of squashing.
TURNED_ICONS = frozenset({"control_panel", "tunnel"})
SEAT_NAMES = frozenset({"bench", "bank", "bankje", "parkbank"}) | frozenset(
    name
    for name, icon in icons.OBJECT_ICONS.items()
    if icon in ("train_bench", "platform_bench", "museum_bench", "sauna_bench")
)


def unknown_object_icons(board: Board) -> list[str]:
    """Object types that render with a text fallback instead of a picture icon."""
    return sorted(
        {
            name
            for name in (
                {obj.name for obj in board.objects}
                | {item.name for item in board.edge_items if item.kind == "window"}
                | board.point_object_names
            )
            if icons.object_icon(name) is None
        }
    )


def sudoku_picture(
    puzzle: Sudoku,
    solution: Mapping[str, int] | None = None,
    *,
    cell: int = 100,
    interactive: bool = False,
) -> Canvas:
    """The grid with its givens, and the solved numbers in blue if given.

    Square boxes are shaded alternately; jigsaw boxes get a pastel each.
    Extra houses (NRC boxes, X-Sudoku diagonals) are grey. Kropki dots sit on
    the edge between their cells; thermometers are grey bulbs and stems.
    """
    n, grid, boxes = puzzle.size, puzzle.grid, puzzle.boxes
    fills = _group_fills({(r, c): boxes[r][c] for r in range(n) for c in range(n)})
    box = box_size(n)
    extra = {cell for cells in puzzle.extra_houses().values() for cell in cells}
    solution = None if interactive else solution

    def shade(r: int, c: int) -> RGB:
        if (r, c) in extra:
            return EXTRA
        if puzzle.jigsaw:
            return fills[boxes[r][c]]
        if extra:
            return WHITE
        return (238, 242, 250) if (r // box + c // box) % 2 else WHITE

    def number(r: int, c: int) -> tuple[Value, RGB]:
        if grid[r][c]:
            return grid[r][c], INK
        return (solution or {}).get(sudoku_cell(r, c)), SOLVED

    def overlay(canvas: Canvas) -> None:
        margin = cell // 2
        for index, link in enumerate(puzzle.links):
            if link.kind == "less":
                continue
            x = margin + (link.first[1] + link.second[1] + 1) * cell // 2
            y = margin + (link.first[0] + link.second[0] + 1) * cell // 2
            radius = max(6, cell // 13)
            dot = "dot_black" if link.kind == "black" else "dot_white"
            # One anchor per dot, so Auto-mark can colour it by the two digits beside it.
            with canvas.group(class_name="sign", clue=f"link-{index}" if interactive else None):
                icons.draw(
                    canvas,
                    dot,
                    (x - radius, y - radius, x + radius + 1, y + radius + 1),
                    tint=INK,
                )
        _thermometers(canvas, puzzle, cell)

    return _number_grid(
        n,
        cell,
        shade,
        number,
        lambda a, b: boxes[a[0]][a[1]] == boxes[b[0]][b[1]],
        overlay=overlay,
        underlay=(lambda canvas: _rules_underlay(canvas, puzzle, cell, interactive))
        if puzzle.rules
        else None,
        coordinates=not any(rule.kind == "skyscraper" for rule in puzzle.rules),
        interactive=interactive,
    )


def _rules_underlay(canvas: Canvas, puzzle: Sudoku, cell: int, interactive: bool) -> None:
    """Draw Even/Odd shapes, arrows, killer cages and the clues of sandwiches and skyscrapers."""
    margin, n = cell // 2, puzzle.size

    def middle(rc: Cell) -> tuple[float, float]:
        return margin + rc[1] * cell + cell / 2, margin + rc[0] * cell + cell / 2

    grey, ink = (206, 210, 222), (92, 76, 62)
    for index, rule in enumerate(puzzle.rules):
        clue = f"rule-{index}" if interactive else None
        if rule.kind == "parity":
            x, y = middle(rule.cells[0])
            half = cell * 0.34
            box = (x - half, y - half, x + half, y + half)
            with canvas.group(clue=clue) if clue else nullcontext():
                if rule.clue:
                    canvas.ellipse(box, fill=grey)
                else:
                    canvas.rounded_rectangle(box, cell * 0.06, fill=grey)
                if interactive:
                    canvas.line(
                        (x - half, y + half + 3, x + half, y + half + 3),
                        "none",
                        2,
                        class_name="clue-underline",
                    )
        elif rule.kind == "arrow":
            points = [middle(rc) for rc in rule.cells]
            bx, by = points[0]
            with canvas.group(clue=clue) if clue else nullcontext():
                canvas.ellipse(
                    (bx - cell * 0.4, by - cell * 0.4, bx + cell * 0.4, by + cell * 0.4),
                    outline=(130, 134, 150),
                    width=max(2, cell // 30),
                )
                if interactive:
                    canvas.line(
                        (bx - cell * 0.23, by + cell * 0.42, bx + cell * 0.23, by + cell * 0.42),
                        "none",
                        2,
                        class_name="clue-underline",
                    )
            canvas.line(points, (130, 134, 150), max(2, cell // 22), joint="curve")
            (px, py), (qx, qy) = points[-2], points[-1]
            length = max(1.0, math.hypot(qx - px, qy - py))
            ux, uy = (qx - px) / length, (qy - py) / length
            tip = (qx + ux * cell * 0.12, qy + uy * cell * 0.12)
            base = cell * 0.13
            canvas.polygon(
                [
                    tip,
                    (qx - ux * base - uy * base, qy - uy * base + ux * base),
                    (qx - ux * base + uy * base, qy - uy * base - ux * base),
                ],
                fill=(130, 134, 150),
            )
        elif rule.kind == "killer":
            inside = set(rule.cells)
            inset = cell * 0.08
            colour = (86, 92, 150)
            for r, c in rule.cells:
                x0, y0 = margin + c * cell, margin + r * cell
                for dr, dc, seg in (
                    (-1, 0, (x0 + inset, y0 + inset, x0 + cell - inset, y0 + inset)),
                    (1, 0, (x0 + inset, y0 + cell - inset, x0 + cell - inset, y0 + cell - inset)),
                    (0, -1, (x0 + inset, y0 + inset, x0 + inset, y0 + cell - inset)),
                    (0, 1, (x0 + cell - inset, y0 + inset, x0 + cell - inset, y0 + cell - inset)),
                ):
                    if (r + dr, c + dc) not in inside:
                        canvas.line(seg, colour, max(2, cell // 40))
            r, c = min(rule.cells)
            canvas.text(
                (margin + c * cell + inset * 1.6, margin + r * cell + inset * 1.4),
                str(rule.clue),
                colour,
                int(cell * 0.24),
                anchor="la",
                halo=WHITE,
            )
    size = int(cell * 0.3)
    for index, rule in enumerate(puzzle.rules):
        if rule.kind == "sandwich":
            (r0, c0), (r1, c1) = rule.cells[0], rule.cells[-1]
            if r0 == r1:
                x, y = margin + n * cell + margin / 2, middle((r0, 0))[1]
            else:
                x, y = middle((0, c0))[0], margin + n * cell + margin / 2
            canvas.text(
                (x, y),
                str(rule.clue),
                ink,
                size,
                anchor="mm",
                clue=f"rule-{index}" if interactive else None,
            )
        elif rule.kind == "skyscraper":
            (r0, c0), (r1, c1) = rule.cells[0], rule.cells[-1]
            if c0 == c1:
                x = middle((0, c0))[0]
                y = margin / 2 if r0 < r1 else margin + n * cell + margin / 2
            else:
                y = middle((r0, 0))[1]
                x = margin / 2 if c0 < c1 else margin + n * cell + margin / 2
            canvas.text(
                (x, y),
                str(rule.clue),
                ink,
                size,
                anchor="mm",
                clue=f"rule-{index}" if interactive else None,
            )


def _thermometers(canvas: Canvas, puzzle: Sudoku, cell: int) -> None:
    """Draw each thermometer as a translucent grey bulb and stem."""
    links = [link for link in puzzle.links if link.kind == "less"]
    if not links:
        return
    margin = cell // 2
    grey = (120, 120, 120)
    width = max(6, cell // 7)

    def centre(square: tuple[int, int]) -> tuple[int, int]:
        return margin + square[1] * cell + cell // 2, margin + square[0] * cell + cell // 2

    with canvas.group(opacity=105 / 255):
        for link in links:
            canvas.line((centre(link.first), centre(link.second)), fill=grey, width=width)
        seconds = {link.second for link in links}
        for first in sorted({link.first for link in links} - seconds):
            x, y = centre(first)
            radius = cell // 4
            canvas.ellipse((x - radius, y - radius, x + radius, y + radius), fill=grey)


def calcudoku_picture(
    puzzle: Calcudoku,
    solution: Mapping[str, int] | None = None,
    *,
    cell: int = 100,
    interactive: bool = False,
) -> Canvas:
    """The cages with their targets (with printed signs), and the solved numbers if given."""
    fills = _cage_fills(puzzle)
    cage_at = puzzle.cage_at
    solution = None if interactive else solution

    def number(r: int, c: int) -> tuple[Value, RGB]:
        return (solution or {}).get(calcudoku_cell((r, c))), SOLVED

    def overlay(canvas: Canvas) -> None:
        margin = cell // 2
        for cage in puzzle.cages:
            r, c = min(cage.cells)
            corner = (margin + c * cell + cell // 10, margin + r * cell + cell // 14)
            canvas.text(corner, cage.display_label, INK, cell // 5, anchor="la")

    return _number_grid(
        puzzle.size,
        cell,
        lambda r, c: fills[cage_at[r, c]],
        number,
        lambda a, b: cage_at[a] is cage_at[b],
        overlay=overlay,
        interactive=interactive,
    )


def futoshiki_picture(
    puzzle: Futoshiki,
    solution: Mapping[str, int] | None = None,
    *,
    cell: int = 100,
    interactive: bool = False,
) -> Canvas:
    """The grid with its givens and signs, and the solved numbers in blue if given.

    Each sign is a chevron on the edge between its two cells, its point
    towards the smaller number.
    """
    grid = puzzle.grid
    solution = None if interactive else solution

    def number(r: int, c: int) -> tuple[Value, RGB]:
        if grid[r][c]:
            return grid[r][c], INK
        return (solution or {}).get(futoshiki_cell((r, c))), SOLVED

    def overlay(canvas: Canvas) -> None:
        margin, arm = cell // 2, cell // 9
        # The 'less' icon points left; turn it towards the smaller cell.
        turn = {(-1, 0): 0, (0, 1): 90, (1, 0): 180, (0, -1): 270}
        for index, sign in enumerate(puzzle.signs):
            (r0, c0), (r1, c1) = sign.smaller, sign.larger
            mx = margin + (c0 + c1 + 1) * cell / 2
            my = margin + (r0 + r1 + 1) * cell / 2
            pad = arm + cell // 25
            # One anchor per sign, so the player can colour a sign whose digits break it.
            with canvas.group(class_name="sign", clue=f"sign-{index}" if interactive else None):
                canvas.rectangle((mx - pad, my - pad, mx + pad, my + pad), fill=WHITE)
                area = (mx - pad + 0.5, my - pad + 0.5, mx + pad + 0.5, my + pad + 0.5)
                icons.draw(canvas, "less", area, tint=INK, rotate=turn[c0 - c1, r0 - r1])

    return _number_grid(
        puzzle.size,
        cell,
        lambda r, c: WHITE,
        number,
        lambda a, b: True,
        overlay=overlay,
        interactive=interactive,
    )


def suguru_picture(
    puzzle: Suguru,
    solution: Mapping[str, int] | None = None,
    *,
    cell: int = 100,
    interactive: bool = False,
) -> Canvas:
    """Draw Suguru regions and values, with solved values in blue."""
    region_at = {
        (r, c): puzzle.areas.cells[r][c] for r in range(puzzle.size) for c in range(puzzle.size)
    }
    fills = _group_fills(region_at)
    solution = None if interactive else solution

    def number(row: int, col: int) -> tuple[Value, RGB]:
        given = puzzle.givens[row][col]
        if given:
            return given, INK
        return (solution or {}).get(suguru_cell((row, col))), SOLVED

    return _number_grid(
        puzzle.size,
        cell,
        lambda row, col: fills[region_at[row, col]],
        number,
        lambda first, second: region_at[first] == region_at[second],
        interactive=interactive,
    )


def starbattle_picture(
    puzzle: StarBattle,
    solution: Mapping[str, Any] | None = None,
    *,
    cell: int = 100,
    interactive: bool = False,
) -> Canvas:
    """Draw Star Battle regions, given stars in ink and solved stars in blue."""
    region_at = {
        (r, c): puzzle.areas.cells[r][c] for r in range(puzzle.size) for c in range(puzzle.size)
    }
    fills = _group_fills(region_at)
    if puzzle.stars == 1 and puzzle.size <= len(PALETTE):
        fills = {region: _rgb(PALETTE[index]) for index, region in enumerate(puzzle.areas.names)}
    solution = (
        None if interactive or solution is None else starbattle_cell_assignment(puzzle, solution)
    )
    piece = Mark(puzzle.icon, 0.62)

    def mark(row: int, col: int) -> tuple[Value, RGB]:
        if puzzle.givens[row][col] == 1:
            return piece, INK
        if solution is not None and solution.get(starbattle_cell((row, col))):
            return piece, SOLVED
        return None, INK

    return _number_grid(
        puzzle.size,
        cell,
        lambda row, col: fills[region_at[row, col]],
        mark,
        lambda first, second: region_at[first] == region_at[second],
        interactive=interactive,
    )


def _wave(canvas: Canvas, x: float, y: float, cell: float) -> None:
    """Draw a small decorative ripple centred on (x, y)."""
    half, height = cell * 0.17, cell * 0.035
    points = [
        (x - half + 2 * half * i / 16, y + height * math.sin(3 * math.pi * i / 16))
        for i in range(17)
    ]
    canvas.line(points, "#a9cdd0", max(1.0, cell * 0.024), joint="curve")


def bridges_picture(
    puzzle: Bridges,
    solution: Mapping[str, Any] | None = None,
    *,
    cell: int = 64,
    interactive: bool = False,
    steps: Iterable[Any] = (),
) -> Canvas:
    """Draw numbered islands on rippled water and separate timber bridge decks."""
    margin = cell // 2
    width, height = (puzzle.width + 1) * cell, (puzzle.height + 1) * cell
    canvas = Canvas(
        width,
        height,
        background="#ffffff",
        compact_view_box=(margin // 2, margin // 2, width - margin, height - margin),
    )
    canvas.rounded_rectangle(
        (margin / 2, margin / 2, width - margin / 2 - 1, height - margin / 2 - 1),
        cell * 0.22,
        fill="#edf5f5",
        outline="#c8dcdd",
        width=1.5,
    )
    for row in range(puzzle.height):
        for col in range(puzzle.width):
            x, y = margin + (col + 0.5) * cell, margin + (row + 0.5) * cell
            if (row, col) not in puzzle.islands:
                dx = ((row * 37 + col * 17) % 7 - 3) / 3 * cell * 0.1
                dy = ((row * 11 + col * 29) % 5 - 2) / 2 * cell * 0.08
                _wave(canvas, x + dx, y + dy, cell)
    changed = {step.var for step in steps}
    if solution is not None and not interactive:
        for pair in puzzle.pairs:
            name = bridges_pair(pair)
            count = solution.get(name, 0)
            first, second = pair
            points = tuple(
                (margin + (col + 0.5) * cell, margin + (row + 0.5) * cell)
                for row, col in (first, second)
            )
            icons.bridge(
                canvas,
                points[0],
                points[1],
                count,
                scale=cell,
                tint="#d18a35" if name in changed else "#526b70",
            )
    with canvas.above():
        for (row, col), number in puzzle.islands.items():
            x, y = margin + (col + 0.5) * cell, margin + (row + 0.5) * cell
            large = max(puzzle.height, puzzle.width) >= 11
            radius = cell * (0.33 if large else 0.275)
            canvas.ellipse(
                (x - radius, y - radius + 2, x + radius, y + radius + 2),
                fill="#c5d8d7",
            )
            with (
                canvas.group(class_name="island-status", clue=f"island-{bridges_cell((row, col))}")
                if interactive
                else nullcontext()
            ):
                canvas.ellipse(
                    (x - radius, y - radius, x + radius, y + radius),
                    fill="#fffdf5",
                    outline="#516f72",
                    width=max(1.5, cell * 0.026),
                )
            canvas.text(
                (x, y), str(number), "#263f44", cell * (0.42 if large else 0.32), anchor="mm"
            )
            if interactive:
                canvas.cell(
                    bridges_cell((row, col)),
                    (
                        margin + col * cell,
                        margin + row * cell,
                        margin + (col + 1) * cell,
                        margin + (row + 1) * cell,
                    ),
                )
    return canvas


def binairo_picture(
    puzzle: Binairo,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 100,
    interactive: bool = False,
) -> Canvas:
    """Draw ones as filled squares and zeros as outlined squares.

    Givens keep the family's teal and orange; numbers the solver filled in are blue.
    Tango signs (equal and different) sit in a badge on the edge between their cells.
    """
    solution = None if interactive else solution

    def mark(one: bool) -> Mark:
        return Mark("square_black" if one else "square_white", 0.94)

    def value(row: int, col: int) -> tuple[Value, RGB]:
        given = puzzle.givens[row][col]
        if given >= 0:
            return mark(given == 1), ONE_COLOUR if given == 1 else ZERO_COLOUR
        chosen = (solution or {}).get(binairo_cell((row, col)))
        return (mark(chosen), SOLVED) if chosen is not None else (None, INK)

    def overlay(canvas: Canvas) -> None:
        margin = cell // 2
        radius = max(10, cell // 7)
        if interactive:
            for axis in ("row", "column"):
                for index in range(puzzle.size):
                    start = margin + index * cell + cell * 0.15
                    end = start + cell * 0.7
                    edge = margin - cell * 0.1
                    with canvas.group(clue=f"{axis}-{index}"):
                        canvas.line(
                            (edge, start, edge, end) if axis == "row" else (start, edge, end, edge),
                            "none",
                            2,
                            class_name="clue-underline",
                        )
        for index, sign in enumerate(puzzle.signs):
            first_row, first_col = sign.first
            second_row, second_col = sign.second
            if first_row == second_row:
                x = margin + max(first_col, second_col) * cell
                y = margin + first_row * cell + cell // 2
            else:
                x = margin + first_col * cell + cell // 2
                y = margin + max(first_row, second_row) * cell
            with canvas.group(class_name="sign", clue=f"sign-{index}" if interactive else None):
                canvas.ellipse(
                    (x - radius, y - radius, x + radius, y + radius),
                    fill=WHITE,
                    outline=INK,
                    width=max(2, cell // 35),
                )
                inner = radius * 0.7
                name = "equal" if sign.kind == "equal" else "different"
                area = (x + 0.5 - inner, y + 0.5 - inner, x + 0.5 + inner, y + 0.5 + inner)
                icons.draw(canvas, name, area, tint=INK)

    return _number_grid(
        puzzle.size,
        cell,
        lambda row, col: WHITE,
        value,
        lambda first, second: True,
        overlay=overlay,
        interactive=interactive,
    )


def tents_picture(
    puzzle: Tents,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 78,
    interactive: bool = False,
) -> Canvas:
    """Draw trees, tent placements and their row/column counts."""
    fixed: dict[Cell, tuple[Value, RGB]] = {tree: (Mark("tree"), INK) for tree in puzzle.trees}
    return _line_count_picture(
        puzzle.size,
        puzzle.row_counts,
        puzzle.column_counts,
        None if interactive else solution,
        cell=cell,
        fixed=fixed,
        solved_mark=Mark("tent"),
        interactive=interactive,
    )


def minesweeper_picture(
    puzzle: Minesweeper,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 78,
    interactive: bool = False,
) -> Canvas:
    """Draw clue numbers in ink and the mines of the solved board."""
    solution = None if interactive else solution

    def value(row: int, col: int) -> tuple[Value, RGB]:
        clue = puzzle.clues[row][col]
        if clue is not None:
            return clue, INK
        if (solution or {}).get(minesweeper_cell((row, col)), False):
            return Mark("mine"), SOLVED
        return None, INK

    return _number_grid(
        puzzle.size,
        cell,
        lambda row, col: WHITE,
        value,
        lambda first, second: True,
        interactive=interactive,
    )


def akari_picture(
    puzzle: Akari,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 78,
    interactive: bool = False,
) -> Canvas:
    """Draw Akari walls (grey, with their numbers) and solved bulbs."""
    solution = None if interactive else solution

    def shade(row: int, col: int) -> RGB:
        return (218, 218, 218) if puzzle.board[row][col] != "." else WHITE

    def value(row: int, col: int) -> tuple[Value, RGB]:
        marker = puzzle.board[row][col]
        if marker != ".":
            return (marker if marker.isdigit() else None), INK
        if (solution or {}).get(akari_cell((row, col)), False):
            return Mark("bulb"), SOLVED
        return None, INK

    return _number_grid(
        puzzle.size, cell, shade, value, lambda first, second: True, interactive=interactive
    )


def kakurasu_picture(
    puzzle: Kakurasu,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 78,
    interactive: bool = False,
) -> Canvas:
    """Draw selected Kakurasu cells and weighted row/column totals."""
    fixed: dict[Cell, tuple[Value, RGB]] = {
        (row, col): (Mark("filled", 0.9), INK)
        for row in range(puzzle.size)
        for col in range(puzzle.size)
        if puzzle.givens[row][col] == 1
    }
    return _line_count_picture(
        puzzle.size,
        puzzle.row_sums,
        puzzle.column_sums,
        None if interactive else solution,
        cell=cell,
        fixed=fixed,
        solved_mark=Mark("filled", 0.9),
        interactive=interactive,
    )


def mosaic_picture(
    puzzle: Mosaic,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 64,
    interactive: bool = False,
) -> Canvas:
    """Numbered cells on a white grid; the solution blackens its cells.

    Numbers are drawn on the canvas's top layer with a white halo, so they stay readable
    on the black tiles a player (or the solution) puts under them.
    """
    solution = None if interactive else solution
    tile = (38, 42, 56)

    def shade(r: int, c: int) -> RGB:
        return tile if (solution or {}).get(mosaic_cell((r, c))) else WHITE

    def overlay(canvas: Canvas) -> None:
        margin = cell // 2
        with canvas.above():
            for r, c in puzzle.numbered:
                canvas.text(
                    (margin + c * cell + cell / 2, margin + r * cell + cell * 0.56),
                    str(puzzle.clues[r][c]),
                    INK if shade(r, c) == WHITE else WHITE,
                    int(cell * 0.5),
                    anchor="mm",
                    halo=WHITE if shade(r, c) == WHITE or interactive else tile,
                    clue=mosaic_cell((r, c)) if interactive else None,
                )

    return _number_grid(
        puzzle.size,
        cell,
        shade,
        lambda r, c: (None, INK),
        lambda a, b: True,
        overlay=overlay,
        interactive=interactive,
    )


def hitori_picture(
    puzzle: Hitori,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 64,
    interactive: bool = False,
) -> Canvas:
    """Numbers on a grid; the solution shades cells while every number stays readable.

    Numbers are drawn on the canvas's top layer with a halo, so a player can shade
    under them and still read the grid.
    """
    solution = None if interactive else solution
    tile = (38, 42, 56)

    def shaded(r: int, c: int) -> bool:
        return bool((solution or {}).get(hitori_cell((r, c))))

    def shade(r: int, c: int) -> RGB:
        return tile if shaded(r, c) else WHITE

    def overlay(canvas: Canvas) -> None:
        margin = cell // 2
        with canvas.above():
            for r in range(puzzle.size):
                for c in range(puzzle.size):
                    dark = shaded(r, c)
                    canvas.text(
                        (margin + c * cell + cell / 2, margin + r * cell + cell * 0.56),
                        str(puzzle.numbers[r][c]),
                        WHITE if dark else INK,
                        int(cell * 0.45),
                        anchor="mm",
                        halo=WHITE if not dark or interactive else tile,
                    )

    return _number_grid(
        puzzle.size,
        cell,
        shade,
        lambda r, c: (None, INK),
        lambda a, b: True,
        overlay=overlay,
        interactive=interactive,
    )


def slitherlink_picture(
    puzzle: Slitherlink,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 64,
    interactive: bool = False,
) -> Canvas:
    """Clue numbers on a light lattice; the solution draws the loop in thick ink."""
    solution = None if interactive else solution
    margin = cell // 2
    side = puzzle.size * cell
    canvas = Canvas(side + 2 * margin, side + 2 * margin)

    def point(coordinates: tuple[int, int]) -> tuple[float, float]:
        row, col = coordinates
        return margin + col * cell, margin + row * cell

    for row in range(puzzle.size):
        for col in range(puzzle.size):
            x, y = margin + col * cell, margin + row * cell
            canvas.rectangle((x, y, x + cell, y + cell), fill=WHITE)
    if interactive:
        _cells(canvas, puzzle.size, margin, margin, cell)
        for point_at in puzzle.points():
            px, py = point(point_at)
            canvas.node(slitherlink_point(point_at), (px - 6, py - 6, px + 6, py + 6))
    thin = max(1, cell // 32)
    for step in range(puzzle.size + 1):
        x = margin + step * cell
        canvas.line((x, margin, x, margin + side), fill=THIN, width=thin)
        canvas.line((margin, x, margin + side, x), fill=THIN, width=thin)
    thick = max(4, int(cell * 0.12))
    if solution:
        for name, first, second in puzzle.edges():
            if solution.get(name):
                canvas.line((*point(first), *point(second)), fill=INK, width=thick, joint="curve")
        for point_at in puzzle.points():
            if any(solution.get(edge) for edge in puzzle.point_edges(point_at)):
                px, py = point(point_at)
                radius = thick / 2
                canvas.ellipse((px - radius, py - radius, px + radius, py + radius), fill=INK)
    with canvas.above():
        for row, col in puzzle.cells():
            value = puzzle.clue((row, col))
            if value is None:
                continue
            canvas.text(
                (margin + col * cell + cell / 2, margin + row * cell + cell * 0.62),
                str(value),
                INK,
                int(cell * 0.42),
                anchor="mm",
                halo=WHITE,
                clue=slitherlink_cell((row, col)) if interactive else None,
            )
    return canvas


def _rect_canvas(
    rows: int, cols: int, cell: int, margin: int | None = None, below: int = 0
) -> tuple[Canvas, int]:
    """A white canvas with a thin-lined `rows` x `cols` grid inside a thick border.

    Returns the canvas and its margin; cell (r, c) starts at (margin + c * cell, margin + r * cell).
    `below` adds room under the board, for a legend.
    """
    margin = cell // 2 if margin is None else margin
    canvas = Canvas(cols * cell + 2 * margin, rows * cell + 2 * margin + below)
    thin, thick = max(2, cell // 40), max(5, cell // 22) | 1
    for r in range(1, rows):
        y = margin + r * cell
        canvas.line((margin, y, margin + cols * cell, y), fill=THIN, width=thin)
    for c in range(1, cols):
        x = margin + c * cell
        canvas.line((x, margin, x, margin + rows * cell), fill=THIN, width=thin)
    canvas.rectangle(
        (margin, margin, margin + cols * cell, margin + rows * cell), outline=INK, width=thick
    )
    return canvas, margin


def _rect_cells(canvas: Canvas, rows: int, cols: int, margin: int, cell: int) -> None:
    for r in range(rows):
        for c in range(cols):
            x, y = margin + c * cell, margin + r * cell
            canvas.cell(cell_id(r, c), (x, y, x + cell, y + cell))


def dominosa_picture(
    puzzle: Dominosa,
    solution: Mapping[str, str] | None = None,
    *,
    cell: int = 70,
    interactive: bool = False,
) -> Canvas:
    """The numbers; the solution lays an ivory domino over each pair, joined across the edge."""
    solution = None if interactive else solution
    canvas, margin = _rect_canvas(puzzle.rows, puzzle.cols, cell)
    halves = dominosa_halves(solution) if solution else {}
    for name, half in halves.items():
        r, c = int(name[1 : name.index("c")]) - 1, int(name[name.index("c") + 1 :]) - 1
        x, y = margin + c * cell, margin + r * cell
        icons.draw(canvas, f"domino_{half}", (x, y, x + cell, y + cell))
    with canvas.above():
        for r in range(puzzle.rows):
            for c in range(puzzle.cols):
                x, y = margin + c * cell, margin + r * cell
                _domino_pips(canvas, (x, y, x + cell, y + cell), puzzle.numbers[r][c])
    if interactive:
        _rect_cells(canvas, puzzle.rows, puzzle.cols, margin, cell)
    return canvas


# Where the pips of a domino sit, on a 3x3 lattice: each entry is (column, row), both 0..2.
# The patterns are the familiar ones, 0 being a blank half.
DOMINO_PIPS: dict[int, tuple[tuple[int, int], ...]] = {
    0: (),
    1: ((1, 1),),
    2: ((0, 0), (2, 2)),
    3: ((0, 0), (1, 1), (2, 2)),
    4: ((0, 0), (2, 0), (0, 2), (2, 2)),
    5: ((0, 0), (2, 0), (1, 1), (0, 2), (2, 2)),
    6: ((0, 0), (0, 1), (0, 2), (2, 0), (2, 1), (2, 2)),
}


def _domino_pips(canvas: Canvas, box: Box, value: int) -> None:
    """Draw a number as domino pips: dots on a 3x3 lattice, `0` left blank."""
    pattern = DOMINO_PIPS.get(value)
    if pattern is None:  # a stone has no face for more than six; keep the digit readable
        x0, y0, x1, y1 = box
        canvas.text(
            ((x0 + x1) / 2, y0 + (y1 - y0) * 0.56),
            str(value),
            INK,
            int((x1 - x0) * 0.5),
            anchor="mm",
            halo=(246, 239, 217),
        )
        return
    x0, y0, x1, y1 = box
    size = min(x1 - x0, y1 - y0)
    radius = size * 0.085
    inset = size * 0.25
    step = (size - 2 * inset) / 2
    for column, row in pattern:
        cx = x0 + inset + column * step
        cy = y0 + inset + row * step
        canvas.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=INK)


POLE_ICONS = {"+": "magnet_plus", "-": "magnet_minus", "0": "magnet_neutral"}


def magnets_picture(
    puzzle: Magnets,
    solution: Mapping[str, str] | None = None,
    *,
    cell: int = 76,
    interactive: bool = False,
) -> Canvas:
    """Dominoes outlined on the board, the plus counts above and left, minus counts below and right.

    Each count sits under a small plus or minus tile; given poles and the solution use the
    same tiles.
    """
    n = puzzle.size
    solution = None if interactive else solution
    margin = int(cell * 0.9)
    side = n * cell
    canvas = Canvas(side + 2 * margin, side + 2 * margin)
    for r in range(n):
        for c in range(n):
            x, y = margin + c * cell, margin + r * cell
            canvas.rectangle((x, y, x + cell, y + cell), fill=(247, 244, 236))
    _walls(canvas, n, margin, cell, lambda a, b: puzzle.ids[a[0]][a[1]] == puzzle.ids[b[0]][b[1]])
    for r in range(n):
        for c in range(n):
            given = puzzle.givens[r][c]
            pole = given if given != "." else (solution or {}).get(magnets_cell((r, c)))
            if pole:
                x, y = margin + c * cell, margin + r * cell
                inset = cell * 0.14
                icons.draw(
                    canvas,
                    POLE_ICONS[pole],
                    (x + inset, y + inset, x + cell - inset, y + cell - inset),
                )
    badge = cell * 0.3
    for clue, index, count in puzzle.clue_lines:
        sign = magnets_polarity(clue)
        if clue in ("PlusTop", "MinusBottom"):
            cx = margin + index * cell + cell / 2
            cy = margin / 2 if clue == "PlusTop" else margin + side + margin / 2
        else:
            cy = margin + index * cell + cell / 2
            cx = margin / 2 if clue == "PlusLeft" else margin + side + margin / 2
        icons.draw(
            canvas,
            POLE_ICONS[sign],
            (cx - badge / 2, cy - cell * 0.38, cx + badge / 2, cy - cell * 0.38 + badge),
        )
        canvas.text(
            (cx, cy + cell * 0.16),
            str(count),
            INK,
            int(cell * 0.38),
            anchor="mm",
            clue=f"{clue}-{index}" if interactive else None,
        )
    if interactive:
        _cells(canvas, n, margin, margin, cell)
    return canvas


def undead_picture(
    puzzle: Undead,
    solution: Mapping[str, str] | None = None,
    *,
    cell: int = 78,
    interactive: bool = False,
) -> Canvas:
    """Mirrors on the grid, the border sight counts, and the three monster totals below.

    Solved cells show their monster; the totals sit under the board beside each monster's
    icon, so the player knows who is who.
    """
    solution = None if interactive else solution
    margin = int(cell * 0.7)
    strip = int(cell * 0.9)
    canvas, margin = _rect_canvas(puzzle.rows, puzzle.cols, cell, margin, below=strip)
    for r in range(puzzle.rows):
        for c in range(puzzle.cols):
            x, y = margin + c * cell, margin + r * cell
            mirror = puzzle.grid[r][c]
            if mirror != ".":
                icon = "mirror_slash" if mirror == "/" else "mirror_backslash"
                icons.draw(canvas, icon, (x + 2, y + 2, x + cell - 2, y + cell - 2))
            elif monster := (solution or {}).get(undead_cell((r, c))):
                inset = cell * 0.1
                icons.draw(
                    canvas,
                    MONSTER_ICONS[monster],
                    (x + inset, y + inset, x + cell - inset, y + cell - inset),
                )
    size = int(cell * 0.34)
    for side, values in puzzle.clues.items():
        for index, count in enumerate(values):
            if count < 0:
                continue
            if side in ("Top", "Bottom"):
                cx = margin + index * cell + cell / 2
                cy = margin / 2 if side == "Top" else margin + puzzle.rows * cell + margin / 2
            else:
                cy = margin + index * cell + cell / 2
                cx = margin / 2 if side == "Left" else margin + puzzle.cols * cell + margin / 2
            canvas.text(
                (cx, cy),
                str(count),
                INK,
                size,
                anchor="mm",
                clue=f"{side}-{index}" if interactive else None,
            )
    width = puzzle.cols * cell
    top = margin * 2 + puzzle.rows * cell + strip * 0.05
    slot = width / 3
    for i, monster in enumerate(MONSTER_ICONS):
        middle = margin + i * slot + slot / 2
        icons.draw(
            canvas,
            MONSTER_ICONS[monster],
            (middle - cell * 0.55, top, middle - cell * 0.05, top + cell * 0.5),
        )
        canvas.text(
            (middle + cell * 0.1, top + cell * 0.27),
            f"x {puzzle.totals[monster]}",
            INK,
            int(cell * 0.38),
            anchor="lm",
            clue=f"total-{monster}" if interactive else None,
        )
    if interactive:
        _rect_cells(canvas, puzzle.rows, puzzle.cols, margin, cell)
    return canvas


MONSTER_ICONS = {"G": "ghost", "V": "vampire", "Z": "zombie"}


def hidato_picture(
    puzzle: Hidato,
    solution: Mapping[str, str] | None = None,
    *,
    cell: int = 64,
    interactive: bool = False,
) -> Canvas:
    """The numbered grid; the solution adds its numbers in blue and a pale line along the path.

    Blocked cells are dark. The line joins each number to the next, so diagonal steps of a
    Hidato show as slants.
    """
    solution = None if interactive else solution
    canvas, margin = _rect_canvas(puzzle.rows, puzzle.cols, cell)
    where = {hidato_cell(name): n for name, n in hidato_numbers(solution or {}).items()}
    for r in range(puzzle.rows):
        for c in range(puzzle.cols):
            if puzzle.grid[r][c] < 0:
                x, y = margin + c * cell, margin + r * cell
                canvas.rectangle((x, y, x + cell - 1, y + cell - 1), fill=(58, 62, 74))

    def middle(rc: Cell) -> tuple[float, float]:
        return margin + rc[1] * cell + cell / 2, margin + rc[0] * cell + cell / 2

    path = sorted((n, rc) for rc, n in where.items())
    if len(path) > 1:
        canvas.line([middle(rc) for _, rc in path], (196, 214, 244), cell * 0.16, joint="curve")
    for r in range(puzzle.rows):
        for c in range(puzzle.cols):
            given = puzzle.grid[r][c]
            number = given if given > 0 else where.get((r, c))
            if number:
                x, y = margin + c * cell, margin + r * cell
                _value(canvas, number, INK if given > 0 else SOLVED, x, y, cell, int(cell * 0.42))
    if interactive:
        _rect_cells(canvas, puzzle.rows, puzzle.cols, margin, cell)  # blocked cells too
    return canvas


def kakuro_picture(
    puzzle: Kakuro,
    solution: Mapping[str, int] | None = None,
    *,
    cell: int = 64,
    interactive: bool = False,
) -> Canvas:
    """Dark clue cells split by a diagonal (down sum bottom-left, across sum top-right) and
    white cells for the digits; solved digits are blue."""
    solution = None if interactive else solution
    canvas, margin = _rect_canvas(puzzle.rows, puzzle.cols, cell)
    dark, rim = (52, 58, 72), (200, 204, 214)
    for r in range(puzzle.rows):
        for c in range(puzzle.cols):
            kind = puzzle.grid[r][c]
            x, y = margin + c * cell, margin + r * cell
            if kind == ".":
                digit = (solution or {}).get(kakuro_cell((r, c)))
                _value(canvas, digit, SOLVED, x, y, cell, int(cell * 0.5))
                continue
            canvas.rectangle((x, y, x + cell - 1, y + cell - 1), fill=dark)
            if kind != "C":
                continue
            down, across = puzzle.clues[r, c]
            canvas.line((x, y, x + cell, y + cell), fill=rim, width=max(2, cell // 30))
            small = int(cell * 0.3)
            if across:
                canvas.text(
                    (x + cell * 0.93, y + cell * 0.08),
                    str(across),
                    WHITE,
                    small,
                    anchor="ra",
                    clue=f"{kakuro_cell((r, c))}-across" if interactive else None,
                )
            if down:
                canvas.text(
                    (x + cell * 0.07, y + cell * 0.92),
                    str(down),
                    WHITE,
                    small,
                    anchor="ld",
                    clue=f"{kakuro_cell((r, c))}-down" if interactive else None,
                )
    if interactive:
        _rect_cells(canvas, puzzle.rows, puzzle.cols, margin, cell)  # clue cells are blocked
    return canvas


MERCURY = (214, 54, 62)
GLASS = (206, 214, 224)


def thermometers_picture(
    puzzle: Thermometers,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 70,
    interactive: bool = False,
) -> Canvas:
    """Glass thermometers on a grid, with the filled counts above and to the left.

    Each tube runs through its cell centres from a round bulb; the solution (and any given
    filled cell) shows red mercury from the bulb up to the last filled cell.
    """
    n = puzzle.size
    solution = None if interactive else solution
    margin = int(cell * 0.7)
    canvas = Canvas(margin + n * cell + cell // 4, margin + n * cell + cell // 4)
    left = top = margin
    thin, thick = max(2, cell // 40), max(5, cell // 22) | 1
    for i in range(n + 1):
        canvas.line((left, top + i * cell, left + n * cell, top + i * cell), fill=THIN, width=thin)
        canvas.line((left + i * cell, top, left + i * cell, top + n * cell), fill=THIN, width=thin)
    canvas.rectangle((left, top, left + n * cell, top + n * cell), outline=INK, width=thick)

    def middle(rc: Cell) -> tuple[float, float]:
        return left + rc[1] * cell + cell / 2, top + rc[0] * cell + cell / 2

    def disc(rc: Cell, radius: float, colour: RGB) -> None:
        x, y = middle(rc)
        canvas.ellipse((x - radius, y - radius, x + radius, y + radius), fill=colour)

    for path in puzzle.paths:
        points = [middle(rc) for rc in path]
        canvas.line(points, GLASS, cell * 0.36, joint="curve")
        disc(path[-1], cell * 0.18, GLASS)
        disc(path[0], cell * 0.34, GLASS)
        level = 0
        for rc in path:
            given = puzzle.givens[rc[0]][rc[1]]
            on = bool(given) if given >= 0 else bool((solution or {}).get(thermometers_cell(rc)))
            if not on:
                break
            level += 1
        if level:
            filled = points[:level] if level > 1 else [points[0], points[0]]
            canvas.line(filled, MERCURY, cell * 0.2, joint="curve")
            disc(path[level - 1], cell * 0.1, MERCURY)
            disc(path[0], cell * 0.24, MERCURY)
        else:
            disc(path[0], cell * 0.24, (236, 240, 245))
    size = int(cell * 0.4)
    for i, count in enumerate(puzzle.rows):
        canvas.text(
            (margin * 0.5, top + i * cell + cell / 2),
            str(count),
            INK,
            size,
            anchor="mm",
            clue=f"row-{i}" if interactive else None,
        )
    for i, count in enumerate(puzzle.columns):
        canvas.text(
            (left + i * cell + cell / 2, margin * 0.5),
            str(count),
            INK,
            size,
            anchor="mm",
            clue=f"column-{i}" if interactive else None,
        )
    if interactive:
        _cells(canvas, n, left, top, cell)
    return canvas


def map_picture(
    puzzle: MapColour,
    solution: Mapping[str, str] | None = None,
    *,
    cell: int = 60,
    interactive: bool = False,
) -> Canvas:
    """A map: regions outlined, pre-coloured regions filled, the solution colouring the rest.

    A small dot marks the first cell of each pre-coloured region, so givens are told from
    the solver's colours. Region ids are written small in the corner of each region.
    """
    solution = None if interactive else solution
    canvas, margin = _rect_canvas(puzzle.rows, puzzle.cols, cell, cell // 3)
    for region in puzzle.regions:
        colour = puzzle.givens.get(region) or (solution or {}).get(region)
        for r, c in puzzle.cells_of(region):
            x, y = margin + c * cell, margin + r * cell
            canvas.rectangle(
                (x, y, x + cell - 1, y + cell - 1),
                fill=MAP_COLOURS[colour] if colour else (246, 244, 238),
            )
    thick = max(4, cell // 12) | 1
    for r in range(puzzle.rows):
        for c in range(puzzle.cols):
            x, y = margin + c * cell, margin + r * cell
            if c + 1 < puzzle.cols and puzzle.grid[r][c] != puzzle.grid[r][c + 1]:
                canvas.line((x + cell, y, x + cell, y + cell), fill=INK, width=thick)
            if r + 1 < puzzle.rows and puzzle.grid[r][c] != puzzle.grid[r + 1][c]:
                canvas.line((x, y + cell, x + cell, y + cell), fill=INK, width=thick)
    for region in puzzle.regions:
        first = min(puzzle.cells_of(region))
        x, y = margin + first[1] * cell, margin + first[0] * cell
        canvas.text((x + cell * 0.12, y + cell * 0.1), region, INK, int(cell * 0.3), anchor="la")
        if region in puzzle.givens:
            icons.draw(
                canvas,
                "dot_black",
                (x + cell * 0.62, y + cell * 0.1, x + cell * 0.9, y + cell * 0.38),
                tint=INK,
            )
    if interactive:
        _rect_cells(canvas, puzzle.rows, puzzle.cols, margin, cell)
    return canvas


def pattern_picture(
    puzzle: Pattern,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 44,
    interactive: bool = False,
) -> Canvas:
    """The grid, with each row's runs to its left and each column's above it.

    The outside border is heavier than the cell lines; filled cells are blue squares in the
    solution.
    """
    solution = None if interactive else solution
    step = int(cell * 0.5)  # room for one run number
    left = max(len(clue) for clue in puzzle.row_clues) * step + cell // 3
    top = max(len(clue) for clue in puzzle.column_clues) * step + cell // 3
    pad = cell // 4
    canvas = Canvas(left + puzzle.cols * cell + pad, top + puzzle.rows * cell + pad)
    thin, thick = max(1, cell // 30), max(3, cell // 14) | 1
    for r in range(puzzle.rows):
        for c in range(puzzle.cols):
            x, y = left + c * cell, top + r * cell
            if (r + c) % 2 == 0:
                canvas.rectangle((x, y, x + cell - 1, y + cell - 1), fill=(244, 246, 250))
    for (r, c), filled in _filled(solution, puzzle).items():
        if filled:
            x, y = left + c * cell, top + r * cell
            inset = max(2, cell // 12)
            canvas.rounded_rectangle(
                (x + inset, y + inset, x + cell - inset - 1, y + cell - inset - 1),
                cell // 8,
                fill=SOLVED,
            )
    for r in range(puzzle.rows + 1):
        y = top + r * cell
        heavy = r in (0, puzzle.rows)
        canvas.line(
            (left, y, left + puzzle.cols * cell, y),
            fill=INK if heavy else THIN,
            width=thick if heavy else thin,
        )
    for c in range(puzzle.cols + 1):
        x = left + c * cell
        heavy = c in (0, puzzle.cols)
        canvas.line(
            (x, top, x, top + puzzle.rows * cell),
            fill=INK if heavy else THIN,
            width=thick if heavy else thin,
        )
    size = int(cell * 0.42)
    for r, clue in enumerate(puzzle.row_clues):
        with canvas.group(clue=f"row-{r}") if interactive else nullcontext():
            label_x, label_y = left - cell // 5, top + r * cell + cell / 2
            for i, value in enumerate(reversed(clue or (0,))):
                canvas.text((label_x - i * step, label_y), str(value), INK, size, anchor="rm")
            if interactive:
                leftmost = label_x - max(0, len(clue) - 1) * step
                width = canvas.textlength(str(clue[0] if clue else 0), size)
                underline = label_y + cell * 0.23
                canvas.line(
                    (leftmost - width, underline, label_x, underline),
                    "none",
                    2,
                    class_name="clue-underline",
                )
    for c, clue in enumerate(puzzle.column_clues):
        with canvas.group(clue=f"column-{c}") if interactive else nullcontext():
            center_x, baseline = left + c * cell + cell / 2, top - cell // 5
            for i, value in enumerate(reversed(clue or (0,))):
                canvas.text((center_x, baseline - i * step), str(value), INK, size, anchor="ms")
            if interactive:
                half_width = canvas.textlength(str(clue[-1] if clue else 0), size) / 2
                canvas.line(
                    (center_x - half_width, baseline + 3, center_x + half_width, baseline + 3),
                    "none",
                    2,
                    class_name="clue-underline",
                )
    if interactive:
        for r in range(puzzle.rows):
            for c in range(puzzle.cols):
                x, y = left + c * cell, top + r * cell
                canvas.cell(cell_id(r, c), (x, y, x + cell, y + cell))
    return canvas


def _filled(solution: Mapping[str, bool] | None, puzzle: Pattern) -> dict[Cell, bool]:
    return {
        (r, c): bool((solution or {}).get(pattern_cell((r, c))))
        for r in range(puzzle.rows)
        for c in range(puzzle.cols)
    }


def rectangles_picture(
    puzzle: Rectangles,
    solution: Mapping[str, str] | None = None,
    *,
    cell: int = 64,
    interactive: bool = False,
) -> Canvas:
    """The numbers; the solution tints each rectangle in its own colour with a darker outline."""
    solution = None if interactive else solution
    canvas, margin = _rect_canvas(puzzle.rows, puzzle.cols, cell)
    order = {(r, c): i for i, (r, c) in enumerate(puzzle.numbered)}
    inset = max(2, cell // 16)
    for owner, value in (solution or {}).items():
        top, left, bottom, right = rectangle_of(value)
        tint = pastel(order[rectangle_cell(owner)])
        box = (
            margin + left * cell + inset,
            margin + top * cell + inset,
            margin + (right + 1) * cell - inset - 1,
            margin + (bottom + 1) * cell - inset - 1,
        )
        canvas.rounded_rectangle(box, cell // 7, fill=tint, outline=_darker(tint, 0.55), width=3)
    with canvas.above():
        for (r, c), _ in order.items():
            canvas.text(
                (margin + c * cell + cell / 2, margin + r * cell + cell * 0.56),
                str(puzzle.clues[r][c]),
                INK,
                int(cell * 0.5),
                anchor="mm",
                halo=WHITE,
            )
    if interactive:
        _rect_cells(canvas, puzzle.rows, puzzle.cols, margin, cell)
    return canvas


def coloured_shikaku_picture(
    puzzle: ColouredShikaku,
    solution: Mapping[str, str] | None = None,
    *,
    cell: int = 64,
    interactive: bool = False,
) -> Canvas:
    canvas, margin = _rect_canvas(puzzle.rows, puzzle.cols, cell)
    if not interactive:
        for value in (solution or {}).values():
            (top, left, bottom, right), colour = coloured_placement(value)
            tint = MAP_COLOURS[colour]
            canvas.rounded_rectangle(
                (
                    margin + left * cell + 2,
                    margin + top * cell + 2,
                    margin + (right + 1) * cell - 2,
                    margin + (bottom + 1) * cell - 2,
                ),
                cell // 9,
                fill=tint,
                outline=_darker(tint, 0.55),
                width=2,
            )
    if interactive or solution is None:
        for (r, c), colour in puzzle.givens.items():
            x, y = margin + c * cell, margin + r * cell
            canvas.rectangle((x + 3, y + 3, x + cell - 3, y + cell - 3), fill=MAP_COLOURS[colour])
    with canvas.above():
        for r, c in puzzle.givens:
            x, y = margin + c * cell, margin + r * cell
            icons.draw(canvas, "dot_black", (x + 6, y + 6, x + 13, y + 13))
        for (r, c), marker in puzzle.markers.items():
            canvas.text(
                (margin + c * cell + cell / 2, margin + r * cell + cell * 0.53),
                marker.label(),
                INK,
                cell * 0.41,
                anchor="mm",
                halo=WHITE,
                clue=f"marker-{cell_id(r, c)}" if interactive and marker.area is not None else None,
            )
    if interactive:
        _rect_cells(canvas, puzzle.rows, puzzle.cols, margin, cell)
    return canvas


def square_jam_picture(
    puzzle: SquareJam,
    solution: Mapping[str, str] | None = None,
    *,
    cell: int = 64,
    interactive: bool = False,
) -> Canvas:
    """Letters and dotted colour givens; the solution draws each coloured square as a tile."""
    canvas, margin = _rect_canvas(puzzle.rows, puzzle.cols, cell)
    if not interactive:
        for value in (solution or {}).values():
            if value == NO_SQUARE:
                continue
            (top, left, bottom, right), colour = coloured_placement(value)
            tint = MAP_COLOURS[colour]
            canvas.rounded_rectangle(
                (
                    margin + left * cell + 2,
                    margin + top * cell + 2,
                    margin + (right + 1) * cell - 2,
                    margin + (bottom + 1) * cell - 2,
                ),
                cell // 9,
                fill=tint,
                outline=_darker(tint, 0.55),
                width=2,
            )
    if interactive or solution is None:
        for (r, c), colour in puzzle.givens.items():
            x, y = margin + c * cell, margin + r * cell
            canvas.rectangle((x + 3, y + 3, x + cell - 3, y + cell - 3), fill=MAP_COLOURS[colour])
    with canvas.above():
        for r, c in puzzle.givens:
            x, y = margin + c * cell, margin + r * cell
            icons.draw(canvas, "dot_black", (x + 6, y + 6, x + 13, y + 13))
        for (r, c), letter in puzzle.letters.items():
            canvas.text(
                (margin + c * cell + cell / 2, margin + r * cell + cell * 0.53),
                letter,
                INK,
                cell * 0.41,
                anchor="mm",
                halo=WHITE,
            )
    if interactive:
        _rect_cells(canvas, puzzle.rows, puzzle.cols, margin, cell)
    return canvas


def unique_marker_picture(
    puzzle: UniqueMarker,
    solution: Mapping[str, str] | None = None,
    *,
    cell: int = 64,
    interactive: bool = False,
) -> Canvas:
    """Draw colour patches below the original cell and edge clues."""
    canvas, margin = _rect_canvas(puzzle.rows, puzzle.cols, cell)
    if solution is not None and not interactive:
        for value in solution.values():
            if value != INACTIVE:
                piece, colour = tetromino_placement(value)
                for r, c in sorted(piece):
                    left, top = margin + c * cell, margin + r * cell
                    canvas.rectangle(
                        (left + 1, top + 1, left + cell - 1, top + cell - 1),
                        fill=MAP_COLOURS[colour],
                    )
    with canvas.above():
        for position, clue in puzzle.markers.items():
            x = margin + cell * (sum(c for _, c in position) / len(position) + 0.5)
            y = margin + cell * (sum(r for r, _ in position) / len(position) + 0.5)
            radius = cell * 0.21
            known = clue in MAP_COLOURS
            icons.draw(
                canvas, "dot_black", (x - radius, y - radius, x + radius, y + radius), tint=INK
            )
            inner = radius - 2
            icons.draw(
                canvas,
                "dot_black",
                (x - inner, y - inner, x + inner, y + inner),
                tint=MAP_COLOURS[clue] if known else WHITE,
            )
            if not known and clue != "?":
                canvas.text((x, y + cell * 0.02), clue, INK, cell * 0.26, anchor="mm")
    if interactive:
        _rect_cells(canvas, puzzle.rows, puzzle.cols, margin, cell)
    return canvas


def towers_picture(
    puzzle: Towers,
    solution: Mapping[str, int] | None = None,
    *,
    cell: int = 84,
    interactive: bool = False,
) -> Canvas:
    """The grid with its givens, and each edge clue as a castle tower over its count.

    The clue counts the towers visible from that edge; solved heights are blue.
    """
    n = puzzle.size
    solution = None if interactive else solution
    margin = int(cell * 0.9)
    side = n * cell
    canvas = Canvas(side + 2 * margin, side + 2 * margin)
    for r in range(n):
        for c in range(n):
            x, y = margin + c * cell, margin + r * cell
            canvas.rectangle((x, y, x + cell, y + cell), fill=(250, 247, 240))
    _walls(canvas, n, margin, cell, lambda a, b: True, thin_colour=THIN)
    for r in range(n):
        for c in range(n):
            given = puzzle.grid[r][c]
            value = given or (solution or {}).get(towers_cell((r, c)))
            x, y = margin + c * cell, margin + r * cell
            _value(canvas, value, INK if given else SOLVED, x, y, cell, int(cell * 0.5))
    badge = cell * 0.32
    for clue in puzzle.lines:
        if clue.side in ("Top", "Bottom"):
            cx = margin + clue.index * cell + cell / 2
            cy = margin / 2 if clue.side == "Top" else margin + side + margin / 2
        else:
            cy = margin + clue.index * cell + cell / 2
            cx = margin / 2 if clue.side == "Left" else margin + side + margin / 2
        icons.draw(
            canvas,
            "tower",
            (cx - badge / 2, cy - cell * 0.38, cx + badge / 2, cy - cell * 0.38 + badge),
            tint=(110, 90, 70),
        )
        canvas.text(
            (cx, cy + cell * 0.16),
            str(clue.count),
            INK,
            int(cell * 0.38),
            anchor="mm",
            clue=f"{clue.side}-{clue.index}" if interactive else None,
        )
    if interactive:
        _cells(canvas, n, margin, margin, cell)
    return canvas


def battleships_picture(
    puzzle: Battleships,
    solution: Mapping[str, bool] | None = None,
    *,
    cell: int = 78,
    interactive: bool = False,
) -> Canvas:
    """Draw line totals, shaped ship givens and the fleet, when present."""
    shapes = {
        "O": "ship_single",
        "N": "ship_north",
        "S": "ship_south",
        "W": "ship_west",
        "E": "ship_east",
        "M": "ship_middle",
    }
    fixed: dict[Cell, tuple[Value, RGB]] = {
        (row, col): (
            (
                "?"
                if puzzle.fleet and puzzle.segments[row][col] == "1"
                else Mark(shapes.get(puzzle.segments[row][col], "filled"), 0.9)
            )
            if puzzle.givens[row][col]
            else Mark("water"),
            INK if puzzle.givens[row][col] else WATER,
        )
        for row in range(puzzle.size)
        for col in range(puzzle.size)
        if puzzle.givens[row][col] >= 0
    }
    if solution is not None and not interactive and puzzle.fleet:
        cells = {
            (r, c)
            for r in range(puzzle.size)
            for c in range(puzzle.size)
            if solution.get(f"r{r + 1}c{c + 1}")
        }
        for r, c in cells:
            if (r, c) in fixed:
                continue
            neighbors = {(nr - r, nc - c) for nr, nc in cells if abs(nr - r) + abs(nc - c) == 1}
            shape = "ship_single" if not neighbors else "ship_middle"
            if len(neighbors) == 1:
                shape = {
                    (1, 0): "ship_north",
                    (-1, 0): "ship_south",
                    (0, 1): "ship_west",
                    (0, -1): "ship_east",
                }[next(iter(neighbors))]
            fixed[(r, c)] = Mark(shape, 0.9), SOLVED
    return _line_count_picture(
        puzzle.size,
        puzzle.row_counts,
        puzzle.column_counts,
        None if interactive else solution,
        cell=cell,
        fixed=fixed,
        solved_mark=Mark("filled", 0.9),
        interactive=interactive,
        fleet=puzzle.fleet,
    )


def rooms_picture(
    puzzle: RoomsPuzzle,
    solution: Mapping[str, str] | None = None,
    *,
    cell: int = 88,
    interactive: bool = False,
    clue_lines: bool = True,
    legend: bool = True,
    properties: bool = True,
) -> Canvas:
    """The plan as a floor plan: each room with its properties, and the clues underneath.

    Every room is filled with its colour and labelled with its capacity, with an
    icon for each property a clue can name (a window, a radio). A key under the
    plan says what each icon means, and the solution writes the people in their
    rooms. Two neighbouring rooms are always drawn apart, so rooms that share a
    colour still read as separate. `clue_lines=False` leaves the numbered clues
    out, for a booklet that prints them as text; `legend=False` leaves the key out;
    `properties=False` leaves the icons out as well, for a hand-out where finding
    the mirror or the pepernoten is part of the game.
    """
    solution = None if interactive else solution
    margin = max(12, cell // 4)
    small = max(9, cell // 6)
    line_height = max(15, cell // 4)
    icon_size = max(11, int(cell * 0.26))
    board_width = puzzle.width * cell
    tag_icons = {tag: icons.object_icon(tag) for tag in puzzle.tags}
    key_entries = (
        [(tag, tag_icons[tag], puzzle.phrase(tag)) for tag in puzzle.tags] if properties else []
    )
    rule_rows = [
        line
        for rule in puzzle.rule_lines
        for line in textwrap.wrap(
            f"{'Regel' if puzzle.language == 'nl' else 'Rule'}: {rule}",
            width=max(24, int(board_width / (small * 0.47))),
        )
    ]

    rule_rows = [
        line
        for rule in puzzle.rule_lines
        for line in textwrap.wrap(
            f"{'Regel' if puzzle.language == 'nl' else 'Rule'}: {rule}",
            width=max(24, int(board_width / (small * 0.47))),
        )
    ]
    clue_rows = [
        line
        for number, sentence in enumerate(puzzle.clue_lines, 1)
        for line in textwrap.wrap(
            f"{number}. {sentence}", width=max(24, int(board_width / (small * 0.47)))
        )
    ]
    age_rows = [
        line
        for sentence in puzzle.age_lines
        for line in textwrap.wrap(sentence, width=max(24, int(board_width / (small * 0.47))))
    ]
    height = (
        margin * 2
        + puzzle.height * cell
        + (len(key_entries) * line_height if legend else 0)
        + (len(rule_rows) * line_height if rule_rows else 0)
        + (len(age_rows) * line_height if clue_lines else 0)
        + ((len(clue_rows) + 1) * line_height if clue_lines else int(line_height * 0.3))
    )
    canvas = Canvas(board_width + 2 * margin, height)
    thick = max(5, cell // 20) | 1

    def wall(row: int, col: int, dr: int, dc: int) -> bool:
        """Whether an edge of this cell faces paper, the plan's edge or another room."""
        row2, col2 = row + dr, col + dc
        if not (0 <= row2 < puzzle.height and 0 <= col2 < puzzle.width):
            return True
        here, there = puzzle.plan[row][col], puzzle.plan[row2][col2]
        return here != there and (here != "." or there != ".")

    for row in range(puzzle.height):
        for col in range(puzzle.width):
            key = puzzle.plan[row][col]
            x, y = margin + col * cell, margin + row * cell
            if key == ".":
                continue
            fill = _hex_colour(puzzle.room(key).colour)
            canvas.rectangle((x, y, x + cell - 1, y + cell - 1), fill=fill)
    for row in range(puzzle.height):
        for col in range(puzzle.width):
            if puzzle.plan[row][col] == ".":
                continue  # paper, not part of the plan
            x, y = margin + col * cell, margin + row * cell
            if wall(row, col, 0, 1):
                canvas.line((x + cell, y, x + cell, y + cell), fill=INK, width=thick)
            if wall(row, col, 1, 0):
                canvas.line((x, y + cell, x + cell, y + cell), fill=INK, width=thick)
            if wall(row, col, 0, -1):
                canvas.line((x, y, x, y + cell), fill=INK, width=thick)
            if wall(row, col, -1, 0):
                canvas.line((x, y, x + cell, y), fill=INK, width=thick)
    for room in puzzle.rooms:
        top, left = min(room.cells)
        rows = [row for row, _ in room.cells]
        cols = [col for _, col in room.cells]
        x, y = margin + left * cell, margin + top * cell
        span = (max(cols) - min(cols) + 1) * cell
        depth = (max(rows) - min(rows) + 1) * cell
        here = [tag for tag in puzzle.tags if room.key in puzzle.tags[tag]] if properties else []
        with canvas.group(clip=[(x, y, x + span - 1, y + depth - 1)]):
            cursor, _size = _room_caption(canvas, room, x, y, span, small)
            if here:
                _room_properties(canvas, here, x, y, span, depth, icon_size)
            people = [
                person
                for person in puzzle.people
                if solution and solution.get(person) == room.label
            ]
            if people:
                names = ", ".join(people)
                font = _fit(canvas, names, max(9, cell // 8), span * 0.86)
                lowest = y + depth - cell * 0.04 - _icon_height(len(here), span, depth, icon_size)
                canvas.text(
                    (x + span / 2, min(lowest - font, max(cursor + font, (cursor + lowest) / 2))),
                    names,
                    SOLVED,
                    font,
                    "mm",
                )
    cursor_y = margin + puzzle.height * cell + line_height * 0.2
    for tag, icon, phrase in key_entries if legend else ():
        box = (8, cursor_y, 8 + icon_size * 0.85, cursor_y + icon_size * 0.85)
        _draw_property(canvas, tag, icon, box)
        canvas.text((8 + icon_size * 1.05, cursor_y + icon_size * 0.42), phrase, INK, small, "lm")
        cursor_y += line_height
    for line in rule_rows:
        canvas.text((8, cursor_y), line, INK, small, anchor="lt")
        cursor_y += line_height
    if clue_lines:
        cursor_y += line_height * 0.4
    for line in age_rows if clue_lines else ():
        canvas.text((8, cursor_y), line, INK, small, anchor="lt")
        cursor_y += line_height
    if age_rows and clue_lines:
        cursor_y += line_height * 0.2
    for line in clue_rows if clue_lines else ():
        canvas.text((8, cursor_y), line, INK, small, anchor="lt")
        cursor_y += line_height
    if interactive:
        _rect_cells(canvas, puzzle.height, puzzle.width, margin, cell)
    return canvas


def _room_caption(
    canvas: Canvas, room: RoomPlan, x: float, y: float, span: float, size: int
) -> tuple[float, int]:
    """Write a room's name, wrapped to fit, then its capacity; return the next free y."""
    font = size
    while True:
        lines = textwrap.wrap(room.title, width=max(4, int(span / (font * 0.55))))[:2]
        if font <= 7 or all(canvas.textlength(line, font) <= span * 0.84 for line in lines):
            break
        font -= 1
    cursor = y + max(2.0, span * 0.045)
    inset = x + max(2.0, span * 0.075)
    for line in lines[:2]:
        canvas.text((inset, cursor), line, INK, font, "la")
        cursor += font * 1.15
    capacity = max(7, int(font * 0.8))
    canvas.text((inset, cursor), f"max {room.capacity}", INK, capacity, "la")
    return cursor + capacity * 1.2, font


def _layout_properties(
    count: int, span: float, depth: float, icon_size: int
) -> tuple[float, int, int, float]:
    """Side, columns, rows and gap for a room's icons, keeping them off the caption.

    The icons may use at most about two fifths of a room's height, so a small room
    with many properties gets smaller icons rather than a wall of them.
    """
    if not count:
        return 0.0, 1, 0, 0.0
    budget = max(icon_size, depth * 0.45)
    available = span * 0.9  # the room's own margin on both sides
    side = float(icon_size)
    while side > 8:
        gap = side * 0.14
        columns = max(1, int((available + gap) // (side + gap)))
        if -(-count // columns) * (side + gap) <= budget:
            return side, columns, -(-count // columns), gap
        side -= 1
    gap = side * 0.14
    columns = max(1, int((available + gap) // (side + gap)))
    return side, columns, -(-count // columns), gap


def _room_properties(
    canvas: Canvas,
    properties: list[str],
    x: float,
    y: float,
    span: float,
    depth: float,
    icon_size: int,
) -> None:
    """The room's property icons along its bottom edge, in as many rows as they need."""
    side, columns, rows, gap = _layout_properties(len(properties), span, depth, icon_size)
    bottom = y + depth - max(2.0, span * 0.05)
    for index, tag in enumerate(properties):
        row, column = divmod(index, columns)
        left = x + max(2.0, span * 0.075) + column * (side + gap)
        top = bottom - (rows - row) * (side + gap) + gap / 2
        _draw_property(canvas, tag, icons.object_icon(tag), (left, top, left + side, top + side))


def _icon_height(count: int, span: float, depth: float, icon_size: int) -> float:
    """How much of a room's height its property icons take."""
    side, _columns, rows, gap = _layout_properties(count, span, depth, icon_size)
    return rows * (side + gap)


def _draw_property(
    canvas: Canvas, tag: str, icon: icons.Icon | None, box: tuple[float, float, float, float]
) -> None:
    """A room property's icon, or a lettered badge when the catalogue has none."""
    if icon is not None and icons.draw(canvas, icon, box, crop=True):
        return
    x0, y0, x1, y1 = box
    canvas.rectangle(box, outline=INK, width=2, radius=(x1 - x0) * 0.2)
    canvas.text(((x0 + x1) / 2, (y0 + y1) / 2), tag[:1].upper(), INK, (y1 - y0) * 0.7, "mm")


def _hex_colour(value: str) -> tuple[int, int, int]:
    """`#RRGGBB` as an RGB triple."""
    digits = value.lstrip("#")
    return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))


def _fit(canvas: Canvas, text: str, size: int, width: float) -> int:
    """The largest font size at most `size` that keeps `text` inside `width`."""
    chosen = max(8, size)
    while chosen > 8 and canvas.textlength(text, chosen) > width:
        chosen -= 1
    return chosen


def _line_count_picture(
    n: int,
    row_counts: Sequence[int],
    column_counts: Sequence[int],
    solution: Mapping[str, bool] | None,
    *,
    cell: int,
    fixed: Mapping[Cell, tuple[Value, RGB]] | None = None,
    solved_mark: Value = None,
    interactive: bool = False,
    fleet: Sequence[int] = (),
) -> Canvas:
    margin = cell // 2
    left = margin + cell // 2
    top = margin + cell // 2
    side = n * cell
    canvas = Canvas(left + side + cell // 4, top + side + cell // 4 + (cell if fleet else 0))
    _walls(canvas, n, left, cell, lambda first, second: False)
    size = max(10, cell // 4)
    for row, target in enumerate(row_counts):
        y = top + row * cell + cell // 2
        canvas.text(
            (left - cell // 4, y),
            str(target),
            INK,
            size,
            anchor="rm",
            clue=f"row-{row}" if interactive else None,
        )
    for col, target in enumerate(column_counts):
        x = left + col * cell + cell // 2
        canvas.text(
            (x, top - cell // 4),
            str(target),
            INK,
            size,
            anchor="mm",
            clue=f"column-{col}" if interactive else None,
        )
    for (row, col), (mark, colour) in (fixed or {}).items():
        _value(canvas, mark, colour, left + col * cell, top + row * cell, cell, max(12, cell // 2))
    for key, occupied in (solution or {}).items():
        if occupied:
            row_text, col_text = key[1:].split("c")
            row, col = int(row_text) - 1, int(col_text) - 1
            if (row, col) in (fixed or {}):
                continue
            x, y = left + col * cell, top + row * cell
            _value(canvas, solved_mark, SOLVED, x, y, cell, max(12, cell // 2))
    if interactive:
        _cells(canvas, n, left, top, cell)
    if fleet:
        mini = min(cell // 3, side // (sum(fleet) + len(fleet)))
        x, y = left, top + side + cell // 4
        for length in fleet:
            for index in range(length):
                icon = (
                    "ship_single"
                    if length == 1
                    else (
                        "ship_west"
                        if index == 0
                        else "ship_east"
                        if index == length - 1
                        else "ship_middle"
                    )
                )
                icons.draw(canvas, icon, (x, y, x + mini, y + mini), tint=INK)
                x += mini
            x += mini
    return canvas


def _value(canvas: Canvas, value: Value, colour: RGB, x: int, y: int, cell: int, size: int) -> None:
    """Draw a number, text or registry icon in the middle of the cell at (x, y)."""
    if value is None:
        return
    if isinstance(value, Mark):
        side = cell * value.scale
        cx, cy = x + cell / 2 + 0.5, y + cell / 2 + 0.5
        icons.draw(canvas, value.name, (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2),
                   tint=colour)  # fmt: skip
    else:
        canvas.text((x + cell / 2, y + cell * 0.56), str(value), colour, size, anchor="mm")


def _number_grid(
    n: int,
    cell: int,
    shade: Callable[[int, int], RGB],
    number: Callable[[int, int], tuple[Value, RGB]],
    together: Callable[[Cell, Cell], bool],
    *,
    overlay: Callable[[Canvas], None] | None = None,
    underlay: Callable[[Canvas], None] | None = None,
    coordinates: bool = True,
    interactive: bool = False,
) -> Canvas:
    """A square grid of numbers or icons: shaded cells, walls between groups, coordinates.

    `underlay` draws shapes behind the numbers (parity shapes, cages, arrows) and `overlay`
    extras over them (signs, dots, cage targets). `coordinates` turns the row and column
    numbers off where the margin holds clues instead.
    """
    margin = cell // 2
    side = n * cell
    canvas = Canvas(side + 2 * margin, side + 2 * margin)
    for r in range(n):
        for c in range(n):
            x, y = margin + c * cell, margin + r * cell
            canvas.rectangle((x, y, x + cell, y + cell), fill=shade(r, c))
    _walls(canvas, n, margin, cell, together, thin_colour=THIN)
    if underlay:
        underlay(canvas)
    for r in range(n):
        for c in range(n):
            value, colour = number(r, c)
            x, y = margin + c * cell, margin + r * cell
            _value(canvas, value, colour, x, y, cell, int(cell * 0.5))
    if overlay:
        overlay(canvas)
    if coordinates:
        _coordinates(canvas, n, margin, cell)
    if interactive:
        _cells(canvas, n, margin, margin, cell)
    return canvas


def _cells(canvas: Canvas, n: int, left: int, top: int, cell: int) -> None:
    for r in range(n):
        for c in range(n):
            x, y = left + c * cell, top + r * cell
            canvas.cell(cell_id(r, c), (x, y, x + cell, y + cell))


def _cage_fills(puzzle: Calcudoku) -> dict[object, RGB]:
    """A pastel per cage, never the same as a cage it touches."""
    return _group_fills(dict(puzzle.cage_at))


def _group_fills(group_at: Mapping[Cell, Hashable]) -> dict[Any, RGB]:
    """A pastel per group of cells, never the same as a group it touches."""
    colours = [_rgb(p) for p in PALETTE]
    fills: dict[Any, RGB] = {}
    for _, group in sorted(group_at.items()):
        if group in fills:
            continue
        touching = {
            fills.get(group_at[nb])
            for (gr, gc), g in group_at.items()
            if g == group
            for nb in ((gr, gc + 1), (gr + 1, gc), (gr, gc - 1), (gr - 1, gc))
            if nb in group_at and group_at[nb] != group
        }
        fills[group] = next((x for x in colours if x not in touching), colours[0])
    return fills


# --- regions --------------------------------------------------------------


def _fills(board: Board) -> dict[str, RGB]:
    out = {}
    for i, rid in enumerate(board.region_names):
        colour = board.colours.get(rid) or PALETTE[i % len(PALETTE)]
        out[rid] = _rgb(colour)
    return out


def _rgb(hex_colour: str) -> RGB:
    value = hex_colour.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


# Blocked squares (nobody can stand there) are this much darker than their region.
BLOCKED_SHADE = 0.75


def _darker(colour: RGB, factor: float = BLOCKED_SHADE) -> RGB:
    r, g, b = colour
    return round(r * factor), round(g * factor), round(b * factor)


def _scope_groups(board: Board, squares: Iterable[Square]) -> list[set[Square]]:
    """The scope squares grouped per object, in reading order.

    Two objects that lie side by side are two rings, not one: the ring means
    "this object", so it must not span neighbours. Scoped cells outside object
    footprints, such as cells touching an edge or point item, group by
    orthogonal neighbours instead.
    """
    scope = set(squares)
    groups: list[set[Square]] = []
    for obj in board.objects:
        piece = set(obj.squares) & scope
        if piece:
            groups.append(piece)
            scope -= piece
    while scope:
        group = {scope.pop()}
        todo = list(group)
        while todo:
            square = todo.pop()
            for near in (
                Square(square.row - 1, square.col),
                Square(square.row + 1, square.col),
                Square(square.row, square.col - 1),
                Square(square.row, square.col + 1),
            ):
                if near in scope:
                    scope.remove(near)
                    group.add(near)
                    todo.append(near)
        groups.append(group)
    return sorted(groups, key=min)


def _scope_outline(
    canvas: Canvas, board: Board, squares: Iterable[Square], box: Callable[[Square], Box], cell: int
) -> None:
    """Subtle dashed rings around object-related count scopes.

    One ellipse around the whole footprint when the object fills its bounding
    rectangle, a circle per square otherwise, so no square outside the scope is
    ever enclosed. Neighbouring objects get a ring each, kept inside their
    cells, and a picture without global counts gets no ring and no empty group.
    """
    width = max(1, cell // 60)
    inset = max(2, cell // 12)
    dash = (max(2.0, cell / 20), max(3.0, cell / 14))

    def ring(area: Box) -> None:
        x0, y0, x1, y1 = area
        canvas.ellipse(
            (x0 + inset, y0 + inset, x1 - inset, y1 - inset),
            outline=COUNT_SCOPE,
            width=width,
            dash=dash,
        )

    for group in _scope_groups(board, squares):
        rows = [square.row for square in group]
        cols = [square.col for square in group]
        filled = (max(rows) - min(rows) + 1) * (max(cols) - min(cols) + 1) == len(group)
        areas = [box(square) for square in sorted(group)]
        if filled:
            x0, y0, _, _ = box(Square(min(rows), min(cols)))
            _, _, x1, y1 = box(Square(max(rows), max(cols)))
            areas = [(x0, y0, x1, y1)]
        with canvas.group(opacity=SCOPE_OPACITY):
            for area in areas:
                ring(area)


def _hatch(canvas: Canvas, board: Board, box: Callable[[Square], Box], cell: int) -> None:
    """Thin diagonal lines over hatched regions, as on the printed boards.

    Stripes follow one global pattern (constant x + y), so they run on
    unbroken from square to square.
    """
    squares = [
        Square(r, c)
        for r in range(board.size)
        for c in range(board.size)
        if board.region_of(Square(r, c)) in board.hatched
    ]
    if not squares:
        return
    step = max(6, cell // 7)
    width = max(2, cell // 30)
    boxes = [box(sq) for sq in squares]
    top, bottom = min(b[1] for b in boxes), max(b[3] for b in boxes)
    low, high = min(b[0] + b[1] for b in boxes), max(b[2] + b[3] for b in boxes)
    with canvas.group(opacity=60 / 255, clip=boxes):
        for k in range(low // step * step, high + step, step):
            # The line x + y = k.
            canvas.line([(k - top, top), (k - bottom, bottom)], fill=(60, 60, 60), width=width)


def _walls(
    canvas: Canvas,
    n: int,
    margin: int,
    cell: int,
    together: Callable[[Cell, Cell], bool],
    thin_colour: RGB = WHITE,
) -> None:
    """Thin lines between cells that are `together`, thick walls elsewhere."""
    thin = max(2, cell // 40)
    thick = max(5, cell // 22) | 1  # odd, so both directions centre alike
    walls: list[tuple[int, int, int, int]] = []
    for r in range(n):
        for c in range(n):
            x, y = margin + c * cell, margin + r * cell
            if c + 1 < n:
                line = (x + cell, y, x + cell, y + cell)
                same = together((r, c), (r, c + 1))
                (canvas.line(line, fill=thin_colour, width=thin) if same else walls.append(line))
            if r + 1 < n:
                line = (x, y + cell, x + cell, y + cell)
                same = together((r, c), (r + 1, c))
                (canvas.line(line, fill=thin_colour, width=thin) if same else walls.append(line))
    side = n * cell
    low, high = margin, margin + side
    horizontal_ends = {p for x0, y0, x1, y1 in walls if y0 == y1 for p in ((x0, y0), (x1, y1))}
    vertical_ends = {p for x0, y0, x1, y1 in walls if x0 == x1 for p in ((x0, y0), (x1, y1))}
    for x0, y0, x1, y1 in walls:
        # Extend an end by half the width only where a crossing wall meets it, so
        # corners close squarely and no wall pokes into a cell.
        across = vertical_ends if y0 == y1 else horizontal_ends
        grow = [thick // 2 if end in across else 0 for end in ((x0, y0), (x1, y1))]
        if y0 == y1:
            x0, x1 = max(low, x0 - grow[0]), min(high, x1 + grow[1])
        else:
            y0, y1 = max(low, y0 - grow[0]), min(high, y1 + grow[1])
        canvas.line((x0, y0, x1, y1), fill=INK, width=thick)
    canvas.rectangle((low, low, high, high), outline=INK, width=thick)


def _draw_object_seams(
    canvas: Canvas,
    board: Board,
    footprint: Sequence[Square],
    margin: int,
    cell: int,
    *,
    within: bool,
) -> None:
    """Keep area boundaries and bridge-square divisions visible over an object."""
    cells = set(footprint)
    for square in footprint:
        for neighbor in (Square(square.row + 1, square.col), Square(square.row, square.col + 1)):
            if neighbor not in cells:
                continue
            same = board.region_of(square) == board.region_of(neighbor)
            if same and not within:
                continue
            if neighbor.row == square.row:
                x = margin + neighbor.col * cell
                y = margin + square.row * cell
                line = (x, y, x, y + cell)
            else:
                x = margin + square.col * cell
                y = margin + neighbor.row * cell
                line = (x, y, x + cell, y)
            colour = WHITE if same else INK
            width = max(2, cell // 40) if same else max(5, cell // 22) | 1
            canvas.line(line, fill=colour, width=width)


def _draw_edge_item_doors(canvas: Canvas, board: Board, margin: int, cell: int) -> None:
    """Mark each simple door on the shared edge between its two cells."""
    width = max(4, cell // 10)
    for item in board.edge_items:
        if item.kind != "door":
            continue
        first, second = item.cells
        if first.row == second.row:
            x = margin + max(first.col, second.col) * cell
            y = margin + first.row * cell + cell // 2
            canvas.line((x, y - cell // 4, x, y + cell // 4), fill=DOOR_WOOD, width=width)
        else:
            x = margin + first.col * cell + cell // 2
            y = margin + max(first.row, second.row) * cell
            canvas.line((x - cell // 4, y, x + cell // 4, y), fill=DOOR_WOOD, width=width)


def _draw_wall_window(canvas: Canvas, area: Box, side: str, cell: int) -> None:
    """A shallow window pane as wide as the cell, set against its `side` wall."""
    x0, y0, x1, y1 = area
    depth, inset = max(4, cell // 7), cell // 10
    pane = {
        "top": (x0 + inset, y0, x1 - inset, y0 + depth),
        "bottom": (x0 + inset, y1 - depth, x1 - inset, y1),
        "left": (x0, y0 + inset, x0 + depth, y1 - inset),
        "right": (x1 - depth, y0 + inset, x1, y1 - inset),
    }[side]
    frame = (73, 88, 106)
    canvas.rectangle(pane, fill=(208, 228, 242), outline=frame, width=max(2, cell // 40))
    px0, py0, px1, py1 = pane
    if side in ("top", "bottom"):
        for k in (1, 2):
            x = px0 + (px1 - px0) * k / 3
            canvas.line((x, py0, x, py1), fill=frame, width=max(1, cell // 60))
    else:
        for k in (1, 2):
            y = py0 + (py1 - py0) * k / 3
            canvas.line((px0, y, px1, y), fill=frame, width=max(1, cell // 60))


def murdoku_key_symbols(board: Board, name: str, size: int = 64) -> list[str]:
    """The actual door, window or point-object drawings for one board key entry."""
    edges = [item for item in board.edge_items if item.name == name]
    if edges and edges[0].kind == "door":
        canvas = Canvas(size, size, background="none")
        canvas.line(
            (size // 8, size // 2, size * 7 // 8, size // 2),
            fill=DOOR_WOOD,
            width=max(4, size // 10),
        )
        return [canvas.to_svg()]
    if edges:
        drawings = []
        if any(item.side is not None for item in edges):
            canvas = Canvas(size, size, background="none")
            _draw_wall_window(canvas, (0, size * 3 // 8, size - 1, size * 5 // 8), "top", size)
            drawings.append(canvas.to_svg())
        if any(item.side is None for item in edges):
            if (icon := icons.object_icon(name)) and (drawing := icons.to_svg(icon, size)):
                drawings.append(drawing)
            else:
                canvas = Canvas(size, size, background="none")
                _icon(canvas, name, (0, 0, size - 1, size - 1), size, scale=0.9)
                drawings.append(canvas.to_svg())
        return drawings
    if name not in board.point_object_names:
        raise ValueError(f"{name!r} is not a door, window or point object")
    if (icon := icons.object_icon(name)) and (drawing := icons.to_svg(icon, size)):
        return [drawing]
    canvas = Canvas(size, size, background="none")
    _badge(canvas, name, (0, 0, size - 1, size - 1), size)
    return [canvas.to_svg()]


# --- things on the board --------------------------------------------------


def _icon(
    canvas: Canvas,
    name: str,
    area: Box,
    cell: int,
    scale: float = 0.72,
    stretch: bool = False,
    rotate: float = 0,
    fit_box: bool = False,
) -> None:
    """Draw `name`'s icon centred in `area`; `stretch` fills the area instead.

    `fit_box` keeps the aspect ratio but fits the icon to the whole area, so a
    long seat spanning two squares is drawn long rather than one square big.
    Registry drawings without a picture (carpet, well) always fill the area.
    `rotate` turns the icon counter-clockwise by that many degrees.
    """
    x0, y0, x1, y1 = area
    icon = icons.object_icon(name)
    if icon is None:
        _centred_text(canvas, name[:6], area, cell // 5, INK)
        return
    turn = rotate
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if icon.emoji is None:
        icons.draw(canvas, icon, area, stretch=True, rotate=turn)
    elif stretch:
        pad = cell // 10
        icons.draw(
            canvas, icon, (x0 + pad, y0 + pad, x1 - pad, y1 - pad), stretch=True, rotate=turn
        )
    elif fit_box:
        w, h = (x1 - x0) * scale, (y1 - y0) * scale
        icons.draw(canvas, icon, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), crop=True,
                   rotate=turn)  # fmt: skip
    else:
        side = min(x1 - x0, y1 - y0) * scale
        half = side / 2
        icons.draw(canvas, icon, (cx - half, cy - half, cx + half, cy + half), rotate=turn)


def _name_tag(canvas: Canvas, person: str, area: Box, cell: int, low: bool = False) -> None:
    x0, y0, x1, _ = area
    pad = cell // 10
    top = y0 + int(cell * 0.6) if low else y0 + cell // 3
    tag = (x0 + pad, top, x1 - pad, top + cell // 3)
    canvas.rounded_rectangle(
        tag, radius=cell // 8, fill=WHITE, outline=INK, width=max(2, cell // 40)
    )
    shown = person.replace("_", " ")
    _centred_text(canvas, shown, tag, cell // 5, INK, max_width=cell - 3 * pad)


def _centred_text(
    canvas: Canvas,
    text: str,
    area: Box,
    size: int,
    colour: RGB,
    max_width: int | None = None,
) -> None:
    x0, y0, x1, y1 = area
    while max_width and size > 8 and canvas.textlength(text, size) > max_width:
        size -= 1
    canvas.text(((x0 + x1) / 2, (y0 + y1) / 2), text, colour, size, anchor="mm")


def _coordinates(canvas: Canvas, n: int, margin: int, cell: int, gap: float | None = None) -> None:
    """Row and column numbers `gap` pixels (default half the margin) left of and
    above the board; a smaller gap, over a backdrop, gets darker numbers with a
    white halo so they read on any picture."""
    size = cell // 5
    grey = (120, 120, 120) if gap is None else (60, 40, 30)
    halo = None if gap is None else (255, 255, 255)
    gap = margin / 2 if gap is None else gap
    for i in range(n):
        middle = margin + i * cell + cell / 2
        canvas.text((middle, margin - gap), str(i + 1), grey, size, anchor="mm", halo=halo)
        canvas.text((margin - gap, middle), str(i + 1), grey, size, anchor="mm", halo=halo)


# --- legend ---------------------------------------------------------------

_ARTICLES = ("the ", "a ", "an ", "de ", "het ", "een ")


def _bare_name(name: str) -> str:
    """`de deur` -> `deur`, for comparing an alias with its kind word."""
    folded = name.casefold()
    for article in _ARTICLES:
        if folded.startswith(article):
            return name[len(article) :]
    return name


LEGEND_WORDS = {
    "en": {"door": "Door", "window": "Window", "point": "Point", "cells": "cells",
           "alone": "alone in area", "not_alone": "shares area with someone", "global": "Global",
           "maybe": "maybe", "apart": "at most one of these per area", "one": "a {name}",
           "one_person": "one person", "people": "{count} people"},
    "nl": {"door": "Deur", "window": "Raam", "point": "Punt", "cells": "vakjes",
           "alone": "alleen in het gebied", "not_alone": "deelt het gebied met iemand",
           "global": "Telling",
           "maybe": "misschien",
           "apart": "niet meer dan 1 hiervan per gebied", "one": "een {name}",
           "one_person": "één persoon", "people": "{count} personen"},
}  # fmt: skip


class _Legend:
    """Under the board, two per row: region swatches (unless the board names its regions),
    then doors, windows and point objects; then marks, roles, attributes, area tags and counts."""

    def __init__(
        self,
        board: Board,
        cell: int,
        role_statuses: Mapping[tuple[str, str], bool | None] | None = None,
        show_roles: bool = True,
        language: str = "en",
        regions: bool = True,
        area_tags: bool = True,
        marks: bool = True,
        attributes: bool = True,
        names: Mapping[str, str] | None = None,
        count_texts: Sequence[str] | None = None,
        count_lines: bool = False,
    ) -> None:
        self.words = LEGEND_WORDS.get(language, LEGEND_WORDS["en"])
        self.board = board
        self.cell = cell
        self.role_statuses = role_statuses or {}
        self.names = names or {}
        self.swatch = cell // 3
        self.line = int(self.swatch * 1.6)
        self.region_items = list(board.region_names.items()) if regions else []
        self.rows = (len(self.region_items) + 1) // 2
        self.item_names = sorted(board.edge_item_names | board.point_object_names)
        self.item_columns = 2
        if self.item_names:
            # A long "Door: archway" must not run into the next column.
            item_size = int(self.swatch * 0.8)
            half = board.size * cell // 2
            available = half - self.swatch - self.swatch // 2 - 8
            labels = [self._item_label(self._item_kind(name), name) for name in self.item_names]
            if any(len(label) * item_size * 0.55 > available for label in labels):
                self.item_columns = 1
        self.item_rows = (len(self.item_names) + self.item_columns - 1) // self.item_columns
        self.mark_names = sorted(board.mark_names) if marks else []
        self.role_names = sorted(board.role_names) if show_roles else []
        self.attribute_names = (
            [
                name
                for name, holders in sorted(board.attributes.items())
                if not any(
                    role.name == name
                    and role.name in self.role_names
                    and role.eligible_people == holders
                    and role.allowed_counts == {len(holders)}
                    for role in board.roles
                )
            ]
            if attributes
            else []
        )
        self.tag_lines = [
            f"{tag.replace('_', ' ').capitalize()}: "
            + ", ".join(
                upper_first(board.region_names[rid].replace("_", " "))
                for rid in board.region_names
                if rid in board.region_ids(members)
            )
            for tag, members in (board.area_tags.items() if area_tags else ())
        ]
        self.count_size = max(10, cell // 10)
        self.count_line = int(self.count_size * 1.6)
        max_chars = max(18, int(board.size * cell / (self.count_size * 0.55)))
        texts = count_texts or ()
        numbers = range(1, len(texts) + 1)
        self.global_count_lines = [
            lines
            for number, text in (zip(numbers, texts, strict=True) if count_lines else ())
            for lines in [
                textwrap.wrap(
                    f"{self.words['global']} {number}: " + text,
                    width=max_chars,
                )
            ]
        ]
        self.count_rows = sum(max(1, len(lines)) for lines in self.global_count_lines)
        self.height = (
            (
                self.rows
                + self.item_rows
                + len(self.mark_names)
                + len(self.role_names)
                + len(self.attribute_names)
                + len(self.tag_lines)
            )
            * self.line
            + self.count_rows * self.count_line
            + cell // 6
        )

    def _item_kind(self, name: str) -> str:
        """'door', 'window' or 'point' for a key entry."""
        if name in self.board.edge_item_names:
            return "door" if self.board.edge_item_kind(name) == "door" else "window"
        return "point"

    def _item_label(self, kind: str, name: str) -> str:
        """'Door: gate', or just 'Door' when the item is simply called that."""
        word = self.words[kind]
        shown = self.names.get(name, name.replace("_", " "))
        return (
            word if _bare_name(shown).casefold() in (word.casefold(), kind) else f"{word}: {shown}"
        )

    def draw(self, canvas: Canvas, x: int, y: int) -> None:
        fills = _fills(self.board)
        size = int(self.swatch * 0.8)
        column = self.board.size * self.cell // 2

        def label(top: int, text: str, font_size: int = size, left: int = x) -> None:
            middle = (left + self.swatch + self.swatch // 2, top + self.swatch / 2)
            canvas.text(middle, text, INK, font_size, anchor="lm")

        for i, (rid, name) in enumerate(self.region_items):
            left = x + (i % 2) * column
            top = y + (i // 2) * self.line
            square = (left, top, left + self.swatch, top + self.swatch)
            canvas.rectangle(square, fill=fills[rid], outline=INK, width=2)
            if rid in self.board.hatched:
                for k in range(0, 2 * self.swatch, max(5, self.swatch // 4)):
                    canvas.line(
                        [(left + max(0, k - self.swatch), top + min(k, self.swatch)),
                         (left + min(k, self.swatch), top + max(0, k - self.swatch))],
                        fill=(110, 110, 110), width=1,
                    )  # fmt: skip
            middle = (left + self.swatch + self.swatch // 2, top + self.swatch / 2)
            canvas.text(middle, name.replace("_", " ").capitalize(), INK, size, anchor="lm")
        for i, name in enumerate(self.item_names):
            item_column = self.board.size * self.cell // self.item_columns
            left = x + (i % self.item_columns) * item_column
            top = y + (self.rows + i // self.item_columns) * self.line
            area = (left, top, left + self.swatch, top + self.swatch)
            kind = self._item_kind(name)
            if kind == "door":
                canvas.line(
                    (left, top + self.swatch // 2, left + self.swatch, top + self.swatch // 2),
                    fill=DOOR_WOOD,
                    width=max(4, self.swatch // 5),
                )
            else:
                _icon(canvas, name, area, self.cell, scale=0.8)
            label(top, self._item_label(kind, name), left=left)
        for i, name in enumerate(self.mark_names):
            top = y + (self.rows + self.item_rows + i) * self.line
            area = (x, top, x + self.swatch, top + self.swatch)
            canvas.rounded_rectangle(
                area,
                radius=max(2, self.swatch // 8),
                fill=MARK_FILL,
                outline=MARK_INK,
                width=2,
            )
            _centred_text(
                canvas,
                name[:2].upper(),
                area,
                max(8, self.cell // 6),
                MARK_INK,
                max_width=self.swatch - 4,
            )
            mark = next(item for item in self.board.marks if item.name == name)
            condition = mark.occupant_condition or ""
            cue = _mark_cue(mark.occupant_condition, self.swatch)
            if cue is not None:
                cue_colour, cue_dash = cue
                pad = max(1, self.swatch // 12)
                canvas.ellipse(
                    (area[0] + pad, area[1] + pad, area[2] - pad, area[3] - pad),
                    outline=cue_colour,
                    width=max(1, self.swatch // 16),
                    dash=cue_dash,
                )
            label(
                top,
                f"{name}: {self.words[condition]}"
                if condition
                else f"{name} {self.words['cells']}",
            )
        role_offset = self.rows + self.item_rows + len(self.mark_names)
        for i, name in enumerate(self.role_names):
            top = y + (role_offset + i) * self.line
            area = (x, top, x + self.swatch, top + self.swatch)
            canvas.rectangle(area, fill=MARK_FILL, outline=MARK_INK, width=2)
            _centred_text(canvas, name[:2].upper(), area, max(8, self.swatch // 2), MARK_INK)
            label(top, self._role_line(name), max(8, self.swatch // 2))
        tag_offset = role_offset + len(self.role_names)
        attribute_offset = tag_offset
        for i, name in enumerate(self.attribute_names):
            top = y + (attribute_offset + i) * self.line
            area = (x, top, x + self.swatch, top + self.swatch)
            if icons.object_icon(name) is not None:
                # Without a picture the swatch stays empty: the label names the trait.
                _icon(canvas, name, area, self.cell, scale=0.8)
            holders = ", ".join(sorted(self.board.attributes[name]))
            label(top, f"{name.replace('_', ' ').capitalize()}: {holders}")
        tag_offset = attribute_offset + len(self.attribute_names)
        for i, line in enumerate(self.tag_lines):
            top = y + (tag_offset + i) * self.line
            canvas.text((x, top + self.swatch / 2), line, INK, size, anchor="lm")
        top = y + (tag_offset + len(self.tag_lines)) * self.line
        for lines in self.global_count_lines:
            for line in lines or [""]:
                middle = (x, top + self.count_line / 2)
                canvas.text(middle, line, COUNT_SCOPE, self.count_size, anchor="lm")
                top += self.count_line

    def _role_line(self, name: str) -> str:
        """Who holds the role, who may, and whether holders are in different areas."""
        role = next(item for item in self.board.roles if item.name == name)
        status = {person: self.role_statuses.get((person, name)) for person in self.board.people}
        if role.eligible_people is not None:
            status = {p: (k if p in role.eligible_people else False) for p, k in status.items()}
        present = [person for person, known in status.items() if known is True]
        unknown = [person for person, known in status.items() if known is None]
        if role.allowed_counts == {len(present) + len(unknown)}:
            # Every candidate must hold the role: it is a fixed category.
            present = [person for person in status if status[person] is not False]
            unknown = []
        parts = [", ".join(present)] if present else []
        group = next(
            (attr for attr, holders in self.board.attributes.items() if holders == set(unknown)),
            None,
        )
        if not present and group is not None and len(unknown) > 1:
            # Say who may hold it by their shared attribute rather than naming every suspect.
            parts.append(self.words["one"].format(name=group.replace("_", " ")))
        elif (
            not present
            and group is None
            and role.eligible_people is None
            and set(unknown) == set(self.board.people)
            and len(role.allowed_counts) == 1
        ):
            # Every person is a candidate: give the count, not a list of everyone.
            count = next(iter(role.allowed_counts))
            parts.append(
                self.words["one_person"] if count == 1 else self.words["people"].format(count=count)
            )
        elif unknown:
            maybe = ", ".join(unknown)
            parts.append(f"{self.words['maybe']} {maybe}" if present else maybe)
        line = f"{name.replace('_', ' ').capitalize()}: {'; '.join(parts) or '-'}"
        return f"{line} ({self.words['apart']})" if role.different_regions else line
