# Player feedback: Auto-mark and Warnings

Every playable board carries **Clear**, **Check**, **Auto-mark** and **Warnings**,
and no Hint or Show solution control. Clear removes the player's pieces, pencil
notes and crosses while keeping the givens and both preferences; Check compares
the board with its stored solution and reports solved, incomplete or incorrect,
ignoring notes, crosses and anything Auto-mark draws.

The two toggles control two independent layers:

- **Auto-mark** is visual only. It draws progress badges, exclusion crosses and
  candidate strikes. Everything it draws disappears when it is off, and it never
  edits a pencil mark or a cross the player made.
- **Warnings** is text only. It states specific reasons in a live status list
  beside the board, and it never blocks a move.

Both read the visible rules and the entries on the board, and nothing else: no
solver, no completion search, no inference about unfilled cells, and no stored
answer. Pencil notes and crosses are scribbles: no rule, warning, Check or
"is this scope complete?" decision reads them. A blank cell is unknown, never an
implicit negative.

Warnings may describe the same conflict as a mark; neither changes legality.

A badge must never cover a clue the puzzle prints. It sits in a corner of an
anchor cell, so a family whose clue lives in that corner — a cage sum, a Kakuro
run, an area number — either anchors the badge on a cell with no ink or declares
no counter at all. Calcudoku does the latter: its cages state reasons in the
warnings list and Auto-mark shows only the peer overlay, because a counter over a
cage repeats what the cage already says and hides it. Re-check the same risk
wherever a clue is printed inside the grid (Kakuro, Killer Sudoku, Rectangles,
Minesweeper, Mosaic, Slitherlink).

## Where a family's behaviour lives

`src/csp/feedback.py` turns each puzzle file into a `feedback` block of
family-agnostic rules, and `web/src/feedback.ts` evaluates them. TypeScript never
names a family. Each family declares its behaviour explicitly, including "none",
so the toggles stand on every board; `tests/test_feedback.py` checks the
declarations against the puzzles and `web/src/feedback.test.ts` checks the rules
in both toggle states.

## Rule vocabulary

| Kind | What it reads | Auto-mark | Warnings |
|---|---|---|---|
| `count` | How many of some items sit in a set of cells | current/target badge | over target; a finished scope whose total is not allowed |
| `sum` | A weighted sum or product over cells | current/target badge | already over for a monotone operation; a finished clue whose total is wrong; a repeated digit |
| `total` | How many of each item the board holds | current/target badge, only when the board is full if the clue needs that | over target; a full board whose total is wrong |
| `pairs` | Domino pairs, one per type | finished pairs / total | the same pair placed twice |
| `visibility` | How many towers a line shows | only when the line is full | a full line that shows the wrong number |
| `sandwich` | The digits between 1 and the highest digit | only when the line is full | a full line with the wrong sum |
| `arrow` | A bulb equal to the sum of its tail | running sum against the bulb | the tail already over the bulb; a full arrow that is wrong |
| `parity` | One cell's parity | ✓/! once the cell holds a digit | a digit of the wrong parity |
| `runs` | Run lengths of a line's filled cells | only when the line is full | a full line whose runs differ from the clue |
| `sight` | Monsters along a traced line, with mirrors | only when the path is filled | a filled sightline that sees the wrong number |
| `order` | Pieces filling a path from its bulb | filled prefix / length | a filled cell after an empty one |
| `sequence` | Consecutive numbers touching each other | none | a repeated number; consecutive values that do not touch |
| `repeat` | The same number twice in a line, both showing | marks both cells | the same reason |
| `adjacent` | Equal pieces side by side | marks both cells | the same reason |
| `distinct` | Neighbouring regions with the same colour | marks both cells; strikes the colour as a candidate | the same reason |
| `lines` | Two lines reading the same | none | two finished lines that are identical |
| `inequality` | Two cells' values against a relation | strikes impossible candidates | two placed values that break the relation |
| `once` | One piece per row and column | marks the clashing cells | a row or column holding more than one piece |
| `area` | The cells of one rectangle | current/area badge, green only when the shape is right | over area; the wrong shape once the area is reached |
| `cage` | A cage with subtraction, division or a stated number | none | a finished cage whose value is wrong |


## What each family declares

"Auto-mark" and "Warnings" below are what the family's bundle carries for the
published examples; a family with no rules says so, and its toggles change
nothing.

| Family | Auto-mark | Warnings |
|---|---|---|
| Akari | Lights every cell a bulb reaches | Two bulbs in sight of each other; a numbered wall with more bulbs than it allows, with its count as a badge |
| Battleships | Row and column ship totals | A row or column over its total |
| Binairo, Tango | Line balance against half the line | Three equal symbols in a row; a finished line that is unbalanced; two identical finished lines; Tango's sign conflicts |
| Bridges | Island totals, from the links board | A crossing; an island over its total (under is progress) |
| Calcudoku | Peer-based candidate overlay only; no counters, because a badge would sit on the cage clue | Peer duplicates; a finished cage that is wrong; a sum already over its target |
| Dominosa | Finished pairs out of the total | The same domino pair placed twice |
| Futoshiki | Peer overlay; candidates an inequality neighbour rules out | Peer duplicates; two placed values that break an inequality |
| Hidato, Numbrix | None; the palette hides values already used or given | A repeated number; consecutive values that do not touch (Hidato also diagonally, Numbrix orthogonally only) |
| Hitori | Marks adjacent shaded cells and repeated unshaded numbers | The same two reasons |
| Kakurasu | Weighted row and column totals | A line over its total; a finished line with the wrong total |
| Kakuro | Each run's current sum | Repeated digits in a run; a run over its total; a finished run with the wrong sum |
| Magnets | Plus and minus totals per line | Adjacent equal poles; a polarity over its total |
| Map | Strikes colours a neighbouring region already uses | Two neighbouring regions with the same colour |
| Minesweeper | Mines around each numbered cell | A neighbourhood over its clue; a finished neighbourhood that is wrong; the total |
| Mosaic | Black cells around each numbered cell | A window over its clue; a finished window that is wrong |
| Pattern | None until a line is full, then ✓/! | A finished line whose runs differ from the clue |
| Rectangles | Assigned cells against each clue's area | Over area; the wrong shape once the area is reached |
| Rooms | None; no progress colours, because not every room must be full | A room that is full or over capacity, never blocking the placement |
| Slitherlink | Selected edges against each numbered cell | A cell over its clue or finished with the wrong count; a lattice point with more than two edges |
| Queens, Star Battle | Exclusion crosses; row, column and region counts | Touching pieces; a row, column or region over its quota |
| Sudoku, Arrow, Even/Odd, Killer, Sandwich | Peer overlay kept apart from notes; a variant clue's result only when its scope is full | Peer conflicts; a finished variant clue that is wrong |
| Suguru | Peer overlay for region and king-neighbour rules | Repeated region values; equal touching values |
| Tents and Trees | Exclusion crosses; row and column tent counts | Touching tents; a line over its total |
| Thermometers | Filled prefix of each thermometer | A filled cell after an empty one |
| Towers, Skyscraper Sudoku | Peer overlay; a visibility clue only when its line is full | Peer conflicts; a finished line that shows the wrong number |
| Undead | A sight clue only when its path is filled; board totals only when the board is full | A finished sightline that sees the wrong number; a full board whose totals are wrong |
| Murdoku | Row and column crosses | A row or column holding more than one figure, or two figures in one square |
| Logic grid | Not playable yet, so it declares nothing | Not applicable |

## Adding a family

Add a builder to `BUILDERS` in `src/csp/feedback.py` — or deliberately declare
nothing — and cover its row in `tests/test_feedback.py`. A new rule kind belongs
in both `feedback.py` and `web/src/feedback.ts` with a test for each toggle
state; never branch on a family name in TypeScript. A clue whose meaning is not
monotone must not show a partial result: show it only when its whole scope has
entries.

