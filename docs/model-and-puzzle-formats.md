# Model and Puzzle File Formats

This guide describes the solver's generic model, the rule ladder, and the file
formats accepted by each puzzle family. Browse the
[visual puzzle index](https://operdeck.github.io/human-reasoning-puzzles/);
Murdoku clues have their own [clue grammar](murdoku-grammar.md).

## Generic model

The engine in [`src/csp/core.py`](../src/csp/core.py) knows only literals, constraints, relations, connectivity graphs, and generic deduction rules. A puzzle module parses its family format and compiles it to these primitives. No puzzle-family logic belongs in `core.py`.

- **Literal:** a named variable takes a value, such as `r3c4=7`, `a=r1c1`, or `r2c3=True`.
- **Variable:** a domain represented by an `EXACTLY_ONE` constraint. The solver reports the selected value when known.
- **`EXACTLY_ONE`:** exactly one listed literal is true.
- **`AT_MOST_ONE`:** zero or one listed literal is true. It never forces one to be true.
- **`COUNT`:** the number of true literals belongs to `allowed_counts`; a reifier is true exactly when the count is allowed.
- **Relation:** a predicate over the values of two or more named variables. Relations are checked by generalized arc consistency.
- **Connectivity graph:** `Model.connect` registers a named, immutable graph over existing presence literals. All present nodes must belong to one connected component. Nodes may be fixed present; an unconditional adjacency is usable only when both endpoints are present. A true conditional edge requires both endpoints. Empty and singleton selections are connected; nonemptiness is a separate count constraint. Graph constraints are always active, not reified.

The distinction between `EXACTLY_ONE` and `AT_MOST_ONE` is essential: sparse boards leave cells empty. The solver records every deduction with its rule and supporting constraints or relations; proof replay and narration use that record without adding family knowledge to the engine.

## Deduction rules

The solver applies these rules cheapest-first and restarts at the first rule that changes the model:

| Rule | Meaning |
|---|---|
| `single` | Force the last option in an `EXACTLY_ONE` constraint, or the only literal forced by a `COUNT` with one feasible total. |
| `count` | Propagate allowed count totals, including bounds, gaps, parity, reified counts, whole variables confined to the counted literals, and shared capacity between disjoint scopes of one family. |
| `reach` | Reject disconnected required nodes and remove optional graph elements that cannot reach them. |
| `cut` | Force a node or edge that is the only remaining connection between required parts of a graph. |
| `relations` | Generalized arc consistency: remove a value if no combination of the other variables' values supports it. |
| `subsumption` | Use the remaining capacity of an outer constraint when an inner constraint requires another true literal. |
| `cover2`, `cover3` | Combine disjoint inner constraints whose guaranteed demand fills an outer constraint's remaining capacity. |
| `chains` | Follow strong/weak links from counts and two-variable relations; a contradiction or paired weak links can eliminate a value. |
| `wing` | A three-option pivot and two two-option helpers force their shared value into one of them, so any option linked "not both true" to all three is false (Sudoku's XYZ-Wing). |
| `closure` | Reject a graph-related choice when bounded local propagation shows it would disconnect required parts. |
| `what_if` | On a model copy, assume a value and run only the cheap rules, including `reach` and `cut`; a contradiction proves the assumption false. Trials never nest. |

`--grade` reports the hardest rule used, or `unsolved` if the ladder stalls.
`what_if` is the last rung; the `deductive` field says whether this solver
finished without it. See [grading and auditing](puzzle-collection.md) for the
commands and the [web index](https://operdeck.github.io/human-reasoning-puzzles/)
for player-facing ratings.

## Family mappings

| Family | Variables | Generic constraints and relations |
|---|---|---|
| Sudoku | Cell | One digit per cell; each digit exactly once per row, column, box, and extra house. Optional variants add generic relations or at-most-one peer pairs. |
| Calcudoku | Cell | Sudoku rows/columns plus one arithmetic relation per cage. |
| Futoshiki | Cell | Latin-square rows/columns plus one order relation per sign. |
| Murdoku | Person | One square per person; at most one person per square, row, and column; clue predicates are relations/counts. |
| Tectonic / Suguru | Cell | Domain 1 through the size of its region; each value exactly once per region; equal values at most once in every eight-neighbor pair. |
| Queens / Star Battle | Region for one star; cell for multiple stars | One star: one cell per region, row, and column, with at most one queen per 2×2 window. Multiple stars: Boolean star/empty cells, exact counts per row, column, and region, and at most one star per 2×2 window. One star uses the Queens name and queen piece. |
| Rooms | Person | Clues in the shared expression language; one room per person; one `COUNT` per room capacity; a count per "in an area", "how many people" or "alone" clue; a relation for sharing a room, beside and direction. |
| Binairo / Tango | Cell | Boolean cell; half of each value per row/column; no three equal in a window; all rows and columns differ. Tango adds equal/different relations. |
| Tents and Trees | Cell | Boolean tent/empty; row/column counts; exactly one orthogonal tent neighbor per tree; tents do not touch, including diagonally. |
| Minesweeper-style | Cell | Boolean mine/safe; each numbered cell counts mines in its eight-neighbor set; optional total mine count. |
| Light Up / Akari | Cell | Boolean bulb/empty; visibility counts, numbered-wall counts, and at-most-one bulb per line of sight. |
| Kakurasu | Cell | Boolean filled/empty; weighted row and column sums encoded as generic relations over the line cells. |
| Battleships | Cell, hidden ship positions | Occupied-cell row/column counts, a fleet count per length, water-or-one-straight-ship coverage, and no touching between ships (including diagonals). |
| Towers | Cell | Latin-square rows/columns plus one relation per edge clue over its line in view order (`visible(heights) == clue`). |
| Mosaic | Cell | Boolean black/white; one `COUNT` per numbered cell over its 3×3 window, the cell itself included. |
| Dominosa | Domino type | One variable per domino, whose values are the edges with matching numbers; exactly one edge per type and exactly one covering literal per cell. |
| Rectangles | Numbered cell | One variable per number, whose values are the rectangles of that area containing it and no other number; exactly one covering literal per cell. |
| Magnets | Cell | Three values (`+`, `-`, `0`); a legal-pair relation per domino, `COUNT` per line and pole, `AT_MOST_ONE` for touching equal poles of different dominoes. |
| Undead | Empty cell | Three values (ghost, vampire, zombie); a `COUNT` per monster kind and one relation per border clue over the cells of its mirrored sight line. |
| Pattern | Cell | Boolean filled/empty; one relation per row and column comparing its runs to the clue. |
| Map | Region | Four colours per region; `AT_MOST_ONE` per border and colour. |
| Thermometers | Cell | Boolean filled/empty; a filled-prefix relation per thermometer and a `COUNT` per row and column. |
| Bridges | Neighbouring island pair | Multiplicity 0, 1 or 2; hidden reified bridge units feed island `COUNT` totals, first units cannot cross, and a connectivity graph joins all islands. |
| Hitori | Cell | Boolean shaded/open; a `COUNT` per repeated number in a line, `AT_MOST_ONE` per adjacent pair, and one graph over the open cells. |
| Slitherlink | Lattice edge | Boolean per grid edge; a `COUNT` per numbered cell and per lattice point, a reified "point on the line" literal, and one graph over the drawn edges. |
| Kakuro | White cell | Digits 1 to 9; one relation per run: distinct digits that add up to the clue. |
| Hidato / Numbrix | Number | One variable per number, whose values are the open cells; exactly one cell per number and one number per cell; consecutive numbers are a two-variable adjacency relation (corners count for Hidato only). |
| Killer, Arrow, Even/Odd, Sandwich and Skyscraper Sudoku | Cell | Sudoku exact cover plus one relation per variant rule over its cells (`sudoku.Rule`): a cage's distinct sum, an arrow's sum, a digit's parity, the digits between the 1 and the top digit, or how many digits are seen from an edge. |

The new-family formats below use `COUNT`, `AT_MOST_ONE`, `EXACTLY_ONE`, generic relations, and connectivity graphs. Binairo/Tango row and column uniqueness uses bounded-arity auxiliary relations; performance on larger boards is part of the example and benchmark checks. Kakurasu's weighted equations use generic relations rather than a weighted core constraint.

## Bridges / Hashiwokakero

```text
Family: bridges
Size: 3 5
Islands:
2 . . . 2
. . . . .
2 . . . 2
```

`Size: N` denotes a square; `Size: HEIGHT WIDTH` a rectangle. `Family:` is
`bridges` or the alias `hashiwokakero`, the puzzle's other name. Each grid token
is `.` (water) or an island number from 1 to 8. At least two islands are needed.
Optional `Title:`, `Language:` and `Intro:` follow the shared presentation format.

Join islands with straight horizontal or vertical bridges to the nearest island
in that direction. There are zero, one or two bridges per pair; double bridges
count twice towards both island numbers. Bridges cannot cross or pass through
an intermediate island, and **all islands must form one connected network**.

Loops are allowed, as in the classic puzzle (Nikoli, Krazydad,
puzzle-bridges.com): the answer may be any connected graph, not only a tree. An
earlier version of this engine also forbade loops, which made `bridges_4_9x9`
and `bridges_5_13x13` ambiguous under the rules players are shown; both boards
were replaced when that extra rule was dropped. Uniqueness is checked over all
connected networks, so a published board never has a second looping answer.

Visible solver variables name pairs, such as `r1c1-r1c5`, and hold 0, 1 or 2.
Two hidden Boolean indicators per pair mean at least one and at least two;
their true counts sum to the multiplicity without needing weighted primitives.
An explicit exclusion states that the second requires the first; a count
forbids a second bridge when either endpoint is numbered one.
The first indicator controls the connectivity edge and the crossing exclusions.
The independent search validates island totals, crossings and connectivity, with
no bound on the number of used pairs, so a looped answer counts.

## Hitori

```text
Family: hitori
Size: 5
Grid:
1 2 3 4 5
5 4 3 2 1
...
```

Shade some cells so that every row and column shows each number at most once among
its unshaded cells, two shaded cells never share an edge, and the unshaded cells
stay one orthogonally connected region. `Size:` is the square's side (4 to 12);
`Grid:` has one line of numbers per row.

Each cell is one Boolean (`shaded`), defined by `EXACTLY_ONE`. A number that
repeats `k` times in a line gets one `COUNT` over its shaded cells allowing
`k-1` to `k` shadings, which is "at most one stays unshaded"; adjacent cells get
an `AT_MOST_ONE` that forbids a second shading without ever forcing one; and the
unshaded cells form one graph constraint over all cells, with node presence doing
the work, so a shading that would split the board is refused. No new core
primitive is involved.

The family ships five original examples of increasing difficulty:
`hitori_1_5x5` (`cover2`), `hitori_2_6x6` (`cover2`), `hitori_3_8x8`
(`cover2`), `hitori_4_7x7` (`chains`) and `hitori_5_7x7` (`what_if`).

## Slitherlink

```text
Family: slitherlink
Size: 5
Grid:
. 3 . . 2
2 . . 3 .
...
```

Draw one closed loop along the grid lines. Every number says how many of its
cell's four sides are on the loop. Each lattice point is either off the line or
has exactly two line ends, and all drawn edges form that one loop. `Size:` is the
square's side (3 to 12); `Grid:` has one clue line per row, `.` for no number.

The board is the lattice between the cells, so the variables are the
`2n(n + 1)` grid edges, named `h1c1` (a horizontal edge starting at the point in
row 1, column 1) and `v1c1` (vertical). Every edge is one Boolean. A numbered cell
gets one `COUNT` over its four edges; every lattice point gets one `COUNT` over
its incident edges allowing `{0, 2}`. A hidden reified "this point is on the
line" literal per point (`COUNT` allowed `{1, 2}`) feeds one graph over the
points with the edges as links, so degree 0 or 2 plus one connected used
subgraph is exactly a single closed curve. No new core primitive is involved.

The family ships five original examples: `slitherlink_1_5x5` (`count`),
`slitherlink_2_6x6` (`subsumption`), `slitherlink_3_8x8` (`cover3`),
`slitherlink_4_7x7` (`closure`) and `slitherlink_5_7x7` (`what_if`).

For the web player an edge loop exports the generic `links` block with one-bit
segments (`values: ["0", "1"]`) and a pre-rendered line for the drawn state, so
the player needs no family knowledge: tap an edge to toggle it, or use the
"Line"/"Erase" tools.

## Sudoku and variants

Plain Sudoku accepts a 4×4 or 9×9 grid; `.` and `0` are blanks, and visual `|`/`-` separators are ignored. A sectioned puzzle puts the grid under `Givens:` and may add `Boxes:` and `Extra:`:

```text
Givens:
. . . .
. . . .
. . . .
. . . .
Boxes:       # optional jigsaw region ID per cell
 a a b b
 a c b b
 c c d d
 c c d d
Extra:       # optional extra-house IDs per cell; '.' means none
 x . . y
 . x y .
 . y x .
 y . . x
```

A jigsaw requires N boxes of N cells. Each extra house has N cells. `Extra:` expresses X-Sudoku diagonals, NRC boxes, and other overlapping houses.

The booklet (`--docx`/`--pdf`) and web rules panel describe every active Sudoku
variant from the parsed puzzle, in its `Language:` (`en` by default, or `nl`).
This includes nonstandard boxes, extra houses, anti-knight/anti-king rules,
Kropki dots, consecutive-pair bars, and thermometers. Missing Kropki dots impose
no restriction: only drawn dots constrain pairs. Name all active variants in the
example's file name and `Title:` so players can identify the rules before playing.

`--explain` uses Sudoku's pattern narrative when it can explain the complete
solve; otherwise it falls back to the generic worked solution. `--verbose`
shows the technical trace.

Optional relation/peer sections are:

```text
Kropki:
white r1c1 r1c2
black r1c2 r2c2
Consecutive:
r2c1 r2c2
Thermometers:
r1c1 r2c1 r2c2
AntiKnight:
AntiKing:
```

- White Kropki dots require a difference of one; black dots require one value to be twice the other. Consecutive pairs require a difference of one.
- Thermometer paths list cells from bulb to tip. Consecutive cells in the path are orthogonal neighbors, and values strictly increase along the path.
- `AntiKnight:` and `AntiKing:` are enabled by section presence. Equal digits are forbidden for cells a knight move apart or a king move apart, respectively; overlaps with existing houses do not create duplicate constraints.

## Region-grid formats

Queens and Star Battle share one region-grid family and format; Suguru/Tectonic uses the same basic region-grid shape:

```text
Family: starbattle
Size: 4
Stars: 1
Regions:
a: amber
b: blue
c: coral
d: green
Grid:
a a a b
a b b b
c c c c
d d d d
```

`Grid:` contains one declared region ID per cell. The family validates its own region count and size requirements. Examples in `examples/` are the executable specifications.

### Queens and Star Battle

`Family: starbattle` is the canonical family and requires `Stars:` to state how many pieces go in each row, column, and region. With `Stars: 1`, the puzzle is presented as **Queens**, with a queen icon and the rule text "Place one queen in every row, column and region; queens may not touch, not even diagonally." With `Stars: 2` or more it is presented as **Star Battle**, with a star icon. Pieces may not touch, including diagonally; unlike a chess queen, nothing reaches further than one step.

`Family: queens` remains a compatibility alias for `Family: starbattle` with one star. Old Queens givens written as `region rNcN` are accepted; new files use the `Stars:` count and matrix `Givens:` (`?` unknown, `.` empty, `*` a piece). There must be N connected regions on an N×N board, each large enough to hold its star count. Region colours are shared by both displays.

Published and freshly generated one-star Queens boards have at least two
cells per region: a one-cell region gives away its queen. `puzzle-lab fresh
starbattle --stars 1` and the compatibility command `fresh queens` use the
same generator; required size, tier and output options are listed by
`puzzle-lab fresh --help`.

### Tectonic / Suguru

`Family:` is `suguru` or the alias `tectonic`. Add an optional N×N `Givens:` section of `.` or values. A cell's domain is 1 through the size of its region; each value appears once in that region, and equal values may not occupy cells that touch by side or corner.

## Rooms

A rooms puzzle has no grid of squares: people choose rooms on a small plan. Several people may share a room, a room may stay empty, and a room never holds more than its capacity. A room covers one or more `Plan:` cells, so two rooms can be compared by direction:

```text
Family: rooms
Language: en
Plan:
a a b
c d e
Rooms:
a: 2 #D9EAD3 living room
b: 1 #FADFB5 hall
c: 2 #C4DCF2 kitchen
d: 1 #F4CBC3 study
e: 1 #E8D5F2 bathroom
Tags:
window: a c e
clock: a d
People:
Ada
Ben
Cleo
Dirk
Ages:
Ada: 60
Ben: 26
Cleo: 28
Dirk: 34
Clues:
count (people in area:b) = 0
not (Dirk in area:window)
Ben in area:clock
Ada in area of Cleo
count (people in area:a) = 1
Ada dir:north Cleo
exactly 1 of (Ada in area:e; Ben in area:e)
sum (ages in area:a) < sum (ages of (Ada, Ben))
sum (ages in area:c) > sum (ages of (Ben, Cleo))
```

`Rooms:` gives each room's capacity, colour and label; `Tags:` groups rooms so one clue can name the group, and the picture draws a property's icon in every room that has it, with a key under the plan naming each one. `Words:` renames a room or group in the sentences the solver writes, and a clue line may end in `| wording`. An entry for a group may give a second form after `|` for counts, which speak for the whole group at once: with `radio: a room with a radio | the rooms with a radio`, a person is "in a room with a radio" while a count says "The rooms with a radio hold three people together", never "a room holds three" when no single room can.

Clues are written in the shared expression language that Murdoku uses
([the grammar](murdoku-grammar.md)): `rooms` resolves the names and accepts only
the forms in this table. Two idioms replace the old Rooms keywords: "alone" is a
count over the room of a person, "together" is membership in the room of a
person, and a set of allowed totals is an `or` of equal counts. Unsupported
operators (`on`, `touches`, `is`, other `dir:` modes, quantifiers, `and`, `!=`)
and unknown people, rooms or tags are errors that name the line and column, and
an old form such as `X alone` is refused with the canonical replacement.

| Clause | Meaning |
|---|---|
| `X in area:A` / `not (X in area:A)` | X stands in one of A's rooms, or in none of them |
| `count (people in area:A) <op> n` | how many people A holds (`=`, `<`, `>`, `<=`, `>=`); for a group this counts every room of it together |
| `count (people in area of X) = 1` / `count (people in area of X) > 1` | X shares its room with nobody, or with at least one other |
| `X in area of Y` / `not (X in area of Y)` | X and Y do or do not share a room |
| `X beside Y` / `not (X beside Y)` | X and Y share a room or stand in rooms touching along a side, never merely a corner |
| `exactly n of (clause; clause; …)` | how many of these room clauses hold |
| `X dir:north/south/east/west Y` | X's room touches Y's in that direction; the top of the plan is north, and `dir:up`, `dir:down`, `dir:left` and `dir:right` are the same sides |
| `count (people in area:A) = n or count (people in area:A) = m` | A holds one of these totals |
| `sum (ages in area:A) <op> n` | the ages of the people in A add up to `n` (an empty A sums to 0) |
| `max (age in area:A) <op> n` | how the oldest person in A compares to `n`; an empty A satisfies `<` and `<=` |
| `sum (ages in area:A) <op> sum (ages of (X, Y[, Z]))` | the area's total compared with the sum of two or three named people; the house puzzles use this form, never `=` |

`Ages:` gives each person's age for the age clauses; when a puzzle uses an age
clause, every person needs an age. The house puzzles compare an area's total with
the sum of two or three people rather than a bare number, and avoid `=`. The plan
picture prints the declared ages above the clues, and the puzzle's `Intro:` can
repeat them for the hand-out.

The variable values are room labels, so `--step` and the worked solution read as rooms.

For the web player a room puzzle exports a generic `assign` block: `items` are
people, `targets` are rooms with their capacity, plan box and cells, colour,
properties and one slot per capacity unit, and the solution maps people to room
keys. The player does not know the room rules; it keeps the assignment, shows
capacity feedback and compares it with the solved assignment.

## Binary grids

Binairo/Takuzu and Tango use an even board size from 4 through 16. `Givens:` is an N×N grid of `.`, `0`, and `1`. Each row and column has equal numbers of 0 and 1, contains no run of three equal values, and is distinct from every other row/column. Tango adds neighboring-cell signs:

```text
Family: tango
Size: 4
Givens:
. . . .
. . . .
. . . .
. . . .
Equal:
r1c1 r1c2
Different:
r2c2 r3c2
```

Sign cell pairs must be orthogonal neighbors. The unique-line encoding uses existing generic relations; larger examples benchmark its cost.

## Count and placement grids

### Tents and Trees

`Trees:` is an N×N grid of `.` and `T`. `RowCounts:` and `ColumnCounts:` each contain N non-negative counts, whose totals must equal the tree count. Every tree has exactly one orthogonally adjacent tent; tents are not on trees and may not touch each other, including diagonally. A tent is eligible only if it is orthogonally adjacent to exactly one tree, making tree pairing one-to-one.

### Minesweeper-style

`Clues:` is an N×N grid; `.` is a hidden cell and `0`–`8` is a safe numbered cell. The number counts mines in all in-bounds neighbors, including diagonals. Optional `TotalMines:` gives the total mine count.

### Light Up / Akari

`Family:` is `akari` or the alias `lightup`. `Grid:` uses `.` for floor, `W` for an unnumbered wall, and `0`–`4` for a numbered wall. Bulbs light every floor cell along its row/column until a wall; bulbs cannot see one another. Numbered walls count orthogonally adjacent bulbs.

### Kakurasu

`RowSums:` and `ColumnSums:` each contain N weighted totals. A filled cell in column c contributes c to its row sum; a filled cell in row r contributes r to its column sum. Optional `Givens:` uses `.`, `0`, and `1`. The current compiler expresses weighted line equations as generic relations; it does not add weighted propagation to `core.py`. For original boards, use `puzzle-lab fresh kakurasu --size 8 --tier medium --seed 226 --output /tmp/kakurasu.txt`. Reject puzzles where each row and column sum independently fixes its line: those need no interaction between clues.

### Battleships

`RowCounts:` and `ColumnCounts:` each contain N occupied-cell counts. `Fleet:`
lists one length per ship, including repeats (for example `3 2 2 1 1 1` on
6x6). The fleet's total must match both line totals. Ships are straight,
horizontal or vertical, and different ships may not touch, even diagonally.
The compiler uses hidden Boolean ship positions, generic fleet counts,
water-or-one-ship coverage, and at-most-one constraints for each ship's water
border; no family-specific deduction is added to the engine.

Optional `Givens:` is an NxN grid: `.` unknown, `0` water, `1` unspecified
occupied segment, `O` a single-cell ship, `N`/`S`/`E`/`W` the end pointing
towards water in that compass direction, and `M` an interior segment with
ship cells on two opposite sides. An unspecified `1` is drawn as a question mark,
so it cannot be confused with a middle segment. Shaped givens require a fleet. Puzzle and
solution images show the fleet below the board and use rounded ship ends.
English/Dutch rules for both web and DOCX/PDF are derived from the parsed fleet.
`--explain` tells the solution by the puzzle rules that drive each step. Brute force checks connected components independently of the compiler.

Files without `Fleet:` remain supported as explicitly counts-only puzzles,
using only `.`, `0`, `1`; no ship shapes or no-touching rules are implied.
The gallery uses full-fleet puzzles. Its tests reject full staircase totals,
require a unique nontrivial solution, and check that fleet rules affect the answer.

### Towers (Skyscrapers)

`Family:` is `towers` or the alias `skyscrapers`. `Size:` is 3 to 7. `Top:`, `Bottom:`, `Left:` and `Right:` each hold N numbers, one per column (top, bottom) or row (left, right), `.` for no clue: how many towers are visible looking along that line, where a taller tower hides every shorter one behind it. Optional `Givens:` is an N×N grid of heights and `.`. The relation of a clue lists its cells in the order the viewer sees them. Relations are checked by enumerating combinations of a line's options, which is cheap up to 6×6 and slow at 7×7, so the gallery stays at 6×6 or smaller.

```text
Family: towers
Size: 4
Top:
1 2 4 2
Bottom:
4 2 1 2
Left:
1 2 3 .
Right:
2 3 1 2
```

### Mosaic

`Size:` is 3 to 15 and `Clues:` is an N×N grid of digits 0–9 and `.`. A number counts the black cells in the 3×3 window around it, including its own cell; the numbered cell itself may be black or white. Boards are square.

### Dominosa

`Numbers:` is a grid of N+1 rows and N+2 columns of numbers 0..N, N from 1 to 6 (no `Size:`). Cover the grid with dominoes so every pair {0-0, 0-1, …, N-N} is used exactly once. Only the numbers are given; the compiler builds one variable per domino type. Pictures print each number as that many pips on a 3×3 lattice, the way a domino stone does, so a 0 is a blank half; the pips sit above the solution's ivory stones, so a solved board looks like real dominoes. In the web player each cell is marked as the left, right, top or bottom half of its domino.

### Rectangles (Shikaku)

`Family:` is `rectangles` or `shikaku`. `Clues:` is a rectangular grid (2 to 16 on a side) of numbers and `.`. The numbers must add up to the number of cells. Each rectangle holds exactly one number, equal to its area. In the web player each number has its own coloured tile, and a cell is painted with the tile of the rectangle that contains it.

### Coloured Shikaku

`Family: coloured-shikaku` uses a `Clues:` grid (2 to 16 cells on a side). A
`.` is not a marker, a positive number marks a rectangle of that area, and a
`?` marks a rectangle of any area. Add `:A` through `:Z` to a marker to give it
a letter, as in `4:A` or `?:A`. Every cell belongs to exactly one rectangle and
every rectangle contains exactly one marker. The four available colours are
`red`, `yellow`, `green` and `blue`. Optional `Givens:` lines such as `r2c3 red`
fix the colour of the rectangle that covers that cell, even if it is not a
marker. Side-adjacent rectangles differ in colour; matching letters on this
board have the same colour. Different letters may also have the same colour.

The engine chooses a rectangle and colour together for each marker, with exact
cover per cell. The web player paints cells with four colours: a
side-connected patch of one colour is one rectangle, even if that colour is
used elsewhere on the board. Cross-puzzle letter constraints are not part of
this format. See an [example board](images/coloured-shikaku_3_4x4.png) and its
[solution](images/coloured-shikaku_3_4x4-solution.png).

### Square Jam

`Family: square-jam` uses a `Grid:` (2 to 16 cells on a side) of `.` and
capital letters `A` to `Z`. Cover the grid with squares of any size, each in
one of `red`, `yellow`, `green` or `blue`. No four squares may meet at one
corner, squares that share a side differ in colour, and cells with the same
letter lie in squares of the same colour (different letters may still share a
colour). Optional `Givens:` lines such as `r3c3 yellow` fix the colour of the
square over that cell.

Each cell is a variable whose value is `none` or the coloured square whose
top-left corner it is; an `EXACTLY_ONE` per cell covers it once. At every inner
grid point a `COUNT` requires at least one chosen square to hold two of the four
cells around it, which is exactly "no four squares meet there". Side and letter
rules are `AT_MOST_ONE` sets over the squares on either side. A 2 × 2 or 3 × 3
board admits only one whole-board square, so useful boards start at 4 × 4. See an
[example board](images/square-jam_3_6x6.png) and its
[solution](images/square-jam_3_6x6-solution.png).

### Unique Marker

Use `Family: unique-marker` and `Size: ROWSxCOLS` before the `Markers:` block.
Each side has 2 to 16 cells, and the total must be divisible by four. A marker
line is a position and a clue, for example `r2c3 blue`, `r1c1-r1c2 A`, or
`r3c4 ?`. Positions are distinct; either endpoint order is valid on an edge,
but its two cells must be side-adjacent. Clues are `red`, `yellow`, `green`,
`blue`, `A` to `Z`, or `?` for no clue.

Divide the board into tetrominoes (four side-connected cells each), so every
cell is in exactly one piece and each piece contains exactly one active marker.
A marker in a cell is always active; a marker on the border between two cells
counts only if both cells are in the same piece, and is ignored on a border
between pieces. The answer is the tiling together with the colouring. A fixed
colour marker gives its piece that colour; active markers with matching letters
share a colour; different letters are not linked; a question mark gives no
colour. Pieces sharing a side have different colours, so each piece is one
connected patch of one colour. In the web player, each side-connected patch of
one colour is a piece.

The model gives each marker a variable for its coloured tetromino placement.
An edge marker also has an `inactive` option. Only placements with exactly one
active marker are admitted. Exact cover fills every cell once; at-most-one
constraints forbid same-colour neighbours and mismatched active letters. Letter
constraints compare every pair because any one edge marker can be inactive.
See the [example board](images/unique-marker_6_6x6.png) and
[solution](images/unique-marker_6_6x6-solution.png).

### Magnets

`Size:` is even, 4 to 10. `Dominoes:` is an N×N grid of ids, each appearing exactly twice in two touching cells (the board is pre-divided into dominoes). `PlusTop:` and `PlusLeft:` give the number of `+` cells in each column and row, `MinusBottom:` and `MinusRight:` the number of `-` cells, `.` for no clue. A domino is a magnet (one `+`, one `-`) or neutral (two `0`), and touching cells of different dominoes never share a pole. Optional `Givens:` uses `+`, `-`, `0` and `.`.

### Undead

`Grid:` is a rectangular grid (2 to 8 on a side) of `.` (a monster), `/` and `\` (mirrors). `Counts:` gives the number of ghosts, vampires and zombies, which must add up to the number of `.` cells. `Top:`, `Bottom:`, `Left:` and `Right:` give, for each border cell, how many monsters are seen looking into the grid along that row or column, the line bending at every mirror. Zombies are always seen, vampires only before the line meets a mirror and ghosts only after it has. A line that crosses a cell twice counts it each time. The visibility rule is `undead.seen`, called by both the compiler and the brute force, which walk the mirrors separately.

### Pattern (nonogram)

`Family:` is `pattern` or the aliases `nonogram` and `picross`. `Rows:` has one line per row and `Columns:` one per column, each a list of run lengths (`0` for an empty line). The board may be rectangular, up to 15 on a side, because the run relation costs time exponential in the line length.

### Map (four colouring)

`Regions:` is a rectangular grid of region ids (2 to 12 on a side); each id forms one connected area, and regions touch where cells share a side (corners do not count). `Givens:` lines have the form `<region> <colour>` with the colours `red`, `yellow`, `green` and `blue`. Colours are labelled, so a unique answer needs enough givens to fix the colour symmetry. The module is `mapcolour`, so it never shadows the builtin `map`.

### Thermometers

`Size:` is 3 to 10. `Thermometers:` has one line per thermometer, a path of touching cells with its bulb first (`r1c1 r2c1 r3c1`); together they cover every cell exactly once. `Rows:` and `Columns:` give how many cells of each line are filled. Mercury rises from the bulb without gaps, so a thermometer's filled cells are a prefix of its path. Optional `Givens:` uses `.`, `0` and `1`. Not to be confused with the thermometers of Sudoku (see below), which only order digits.

### Kakuro

`Grid:` is a rectangle of tokens: `.` is a white cell, `X` a black cell without clues, and `down\across` a clue cell with either number left out (`16\`, `\7`, `4\6`). A clue covers the run of white cells below it (down) or to its right (across), up to the next non-white cell. Runs are 2 to 5 cells, every white cell must lie in a run, and a run holds distinct digits that add up to its sum. Runs are relations over their cells, so long runs are slow; the gallery stays at four cells or fewer per run.

### Hidato and Numbrix

`Family:` is `hidato` (neighbours touch along a side or at a corner) or `numbrix` (along a side only). `Grid:` is a rectangle of `.` (open), `X` (blocked, because a leading `#` would read as a comment) and given numbers. The open cells are numbered 1 to K so that every number touches the next; the compiler's variables are the numbers, and the web player offers the numbers 1 to K as its palette.

### Killer, Arrow, Even/Odd, Sandwich and Skyscraper Sudoku

These are Sudoku files (`Givens:`, optionally `Boxes:` for a 6×6 jigsaw) with one more family name and the variant's sections; they have their own sections in the web index and booklet but share the Sudoku parser, compiler and brute force. Each section becomes `sudoku.Rule`s, written once and read by compiler, brute force and pictures.

| `Family:` | Sections | Rule |
|---|---|---|
| `killer` | `Killer:` lines `13: r1c1 r1c2 r2c1` | A cage of 2 to 4 cells holds different digits adding up to the number. |
| `arrow` | `Arrows:` lines `r1c1 r1c2 r2c3` | The first cell (the circle) equals the sum of the 2 or 3 cells that follow, a path of touching cells. |
| `evenodd` | `Parity:` grid of `e`, `o`, `.` | The digit in a marked cell is even or odd. |
| `sandwich` | `SandwichRows:`, `SandwichColumns:` | The digits between the 1 and the highest digit of the line add up to the clue. |
| `skyscrapersudoku` | `SkyscraperTop:`, `SkyscraperBottom:`, `SkyscraperLeft:`, `SkyscraperRight:` | The clue counts the digits seen from that edge, a taller digit hiding every shorter one behind it. |

`.` means no clue in the clue lines. Sandwich and Skyscraper lines are relations over a whole row or column, which is only practical up to 6×6, so larger grids with those sections are rejected. The others also work on 9×9.

## Murdoku

Murdoku uses named sections: `Size:`, `Regions:`, `Grid:`, and `People:` are required. Optional sections include `Rules:`, numbered `Clues:`, `AreaTags:`, `Objects:`, `EdgeItems:`, `PointObjects:`, `Marks:`, `Roles:`, `RoleEligibility:`, `Attributes:`, `Pronouns:`, `Hatched:`, `Backdrop:`, and `Words:`. `Backdrop:` names one icon (a catalogue name or `U+XXXX`) drawn large and faint behind the board, reaching a little past it; it is decoration only and never changes the puzzle. Original backdrops such as `lapjeskat` (a tortoiseshell cat), `ramen_bowl` and `tamagotchi` stick out above the board (ears, steam, a key ring); the picture grows to make room. On a booklet page too full for it the backdrop is left out. `Decorations:` lines such as `bat: r0.5c3.5 r6.5c1` draw small icons at point-object anchors (half steps, also on the board edge); unlike `PointObjects:` they are pictures only: no clue can name them and the legend and object lists leave them out. See [`tests/puzzles/murdoku_composition.txt`](../tests/puzzles/murdoku_composition.txt) for a neutral composition and [Murdoku clue grammar](murdoku-grammar.md) for the clues and rules.

Every object footprint must be declared `blocking` or `standable`; its name/icon never determines occupancy. Doors list two side-sharing cells in different areas. Windows list one inside cell. Point objects sit on a grid point given as a half-step anchor such as `fountain: r2.5c2.5`: whole numbers are cell centres and `.5` values grid lines, with `0.5` and `N+0.5` the outer edges. An interior vertex touches four cells, a vertex on the outer edge or the middle of an inner cell side two, and a board corner or the middle of an outer cell side one. A cell centre or a point off the board is an error. See [`examples/demo/murdoku_2_point_objects.txt`](../examples/demo/murdoku_2_point_objects.txt). Marks overlap freely and do not occupy cells. Roles overlap unless explicitly constrained. Attributes are fixed person facts.

`Key:` names the clues a puzzle is built around, by expression rather than by number (`clue: Ben dir:cols Ada = 4`, or `rule: ...` for a board rule); every entry must match exactly one clue or rule. `csp.clue_search thin` never drops a keyed clue, `suggest`/`ease --needs` keep one necessary, and `tests/test_key_clues.py` checks that removing any declared key costs the puzzle its unique solution or its deduction. [`csp.clue_search.without_keys`](../src/csp/clue_search.py) gives tooling the puzzle without its `Key:` block.

Disconnected parts of the same region each receive a name tag on the board,
but remain one logical area for clues and rules.

### Clue language

Murdoku clues and rules use the typed expression language. The complete
grammar, wording rules and diagnostics are in
[Murdoku clue grammar](murdoku-grammar.md); the declarations below stay here.

### Drawing details

A window line may end with the wall it sits against, `top`, `bottom`, `left`
or `right` (for example `raam: window r3c4 top`); the picture then draws a
shallow pane along that wall instead of an icon in the middle of the square.
An object line may end with a side in the same way
(`trein_bank: standable r3c8 r4c8 r5c8 right`): a seat or bed is then drawn
with its back against that wall. These suffixes only change the picture. An
area may consist of blocking squares only, such as a strip of rails; nobody
can stand there, and `--lint` reports it.

### Booklet text (`--docx`)

The booklet groups figures and clues by semantic subject, with loose clues
separately. The web player uses the same grouping. For layout and review
guidance, see [booklet and review](../.github/skills/murdoku-puzzle-generator/references/booklet-and-review.md).
`Words:` can override phrase templates while retaining their placeholders; see
the [clue grammar](murdoku-grammar.md) for wording rules.

`--docx [FILE]` writes one editable Word document: the puzzle page(s) first, then a solutions section with the solved board and worked solution of each. Optional sections (all ignored by solving, lint and PNG; `lint` only checks them for typos):

* `Title:`, `Intro:` (blank lines separate paragraphs; wrapped lines are joined, and `**bold**` is allowed), `Question:`, `Reveal:` (answer text, solution file only). Before the first section block, `Intro: text` also works as a single paragraph.
* A clue line may end in `| wording` (e.g. `Otto dir:up Tjitske = 1 | Otto zit precies één rij boven Tjitske.`); that text replaces the generated sentence and the solver ignores it. Without it the expression phrasebook supplies English or Dutch wording, e.g. `Ramen dir:left Tempura = 5` → "Ramen is exactly five columns left of Tempura." A `Rules:` line may end in `| wording` as well; that sentence appears with the figure's clues or under **Other clues** (booklet, web player), and in the picture legend. Worked solutions use the same expression wording and overrides; they never infer clue semantics from an author's prose.
* `Figures:` lines `Name: description [; image=path] [; icon=name]`. A figure gets a small thumbnail from, in order: the `image=` file (relative to the puzzle file); a file named after the person (`Name.png`/`.jpg`) in `<puzzle>-figures/` or `figures/` beside the puzzle; or the built-in emoji `icon=` (a catalogue name or `U+1F35C` whose picture is vendored in `src/csp/assets/emoji/`; `--lint` warns otherwise). Without any of these it is text only. Put licensed artwork in the figures folder; the only bundled third-party images are the vendored Noto Emoji (see `src/csp/assets/NOTICE.md`).

For multi-puzzle booklets, output options and `--nosolution`, see
[CLI options](cli.md).

In the Murdoku picture, blocked squares are shaded clearly darker than their region (standable objects keep the region colour), and area tags (for example `noble_areas`) are named in the legend. Objects that a global `count` clue counts get one faded blue dashed ring each; the ring is drawn only for object counts, not for whole-area, line or empty-area counts, and it is not repeated in a static key.

## Other existing formats

- **Calcudoku:** `Size:`, `Grid:` cage IDs, and `Cages:` arithmetic targets/operators. Cages must be connected; subtraction and division are two-cell cages.
  Single-cell cages remain valid input, but their targets are clues, not hidden
  prefilled digits: the web player lets the user enter their values normally.
  Every cell must be filled for Check to report a solved puzzle.
  Published examples and Puzzle Lab generation use cages of at least two
  cells. Fresh generation merges stranded single cells into touching cages
  and derives new arithmetic targets from the solution. Seed variations do
  the same and may change operations, never add one-cell hint cages.
- **Futoshiki:** `Grid:` givens/dots plus `Signs:` lines such as `r1c4 < r2c4`; signs join orthogonally adjacent cells.
- **Sudoku:** see the earlier section. Plain format is a grid; variants use sectioned `Givens:`, `Boxes:`, and `Extra:`.

## CLI and validation

Every command-line option, the grading semantics and the developer checks are in
[CLI options and validation](cli.md).

## Web interface

`web/`, `--export` bundles, the bundle schema and the player ground rules are in
[Web interface](web-interface.md).

## Source layout

```text
src/csp/
	core.py        generic literals, constraints, relations, rules, and solver
	puzzlefile.py  section reader and automatic family detection
	regiongrid.py  shared named-region grid reader
	<family>.py    one parser/compiler/text renderer per family
	bruteforce/    independent search implementation per family
	svg.py         SVG canvas, text as paths, PNG rasterising (resvg)
	icons.py       icon registry, Murdoku object catalogue, Unicode fallbacks
	picture.py     SVG pictures for every family
	assets/        vendored Noto Emoji SVGs and Noto Sans subset (NOTICE.md)
	docx_export.py Word booklet pages for Murdoku (optional python-docx)
	scan.py        reading a scan back: grid lines, cell tiles, icon matching, OCR
	scan_vision.py macOS Vision OCR for scan.py (optional pyobjc-framework-Vision)
	cli.py         family dispatch and shared solver options
tests/           engine, family, soundness, layering, and picture tests
examples/        small and larger unique examples for each family
benchmark/       seeded, external-corpus and cross-family benchmark programs
```

See [CLI options](cli.md#extras-and-checks) for project checks and
[pictures and icons](web-interface.md#pictures-and-icons) for rendering.

## Further engine work

Future graph kinds and families are tracked in [#266](https://github.com/operdeck/human-reasoning-puzzles/issues/266);
other engine work is tracked in the [issue list](https://github.com/operdeck/human-reasoning-puzzles/issues).
The solver does not parse natural-language clues.
