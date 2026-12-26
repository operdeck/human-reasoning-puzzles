Read this when generating or reviewing a board from the newer families.

**Every new family ships five original examples of increasing difficulty** — not
one token example. Order them by measured grade and size, give each a one-line
comment with its grade, and record any tier the ladder cannot reach in
`docs/puzzle-collection.md`.

## Rooms

Rooms is not a cell grid: people choose a value (a room) from a plan. A room may
hold several people up to its capacity and may span several plan cells; the
kitchen example has one cell and capacity two, which is valid. Author with
`puzzle-lab rooms-clues` / `rooms-check` (see the skill) and keep each plain clue
kind to one alias. The plan picture and the booklet page carry the property key;
the web export turns people into `assign.items` and rooms into `assign.targets`
with capacity, box, cells, properties and one slot per capacity unit. The player
state is person -> room; slots are display only. Preview the tray, a room tap,
capacity warnings, keyboard flow and a phone-width plan before calling the UI
done.

## Bridges

`fresh bridges` grows a spanning tree of islands with one or two non-crossing
bridges per neighbouring island pair, derives the island numbers, and checks
uniqueness independently over all connected networks. `--open-share` lowers the
island density, not clue removal. A tree is a legal answer, but the rules also
allow loops, so uniqueness must count looped networks: a board that looks unique
among trees often has a second, looping answer. Use sweeps to select a range of
techniques, with distinct island layouts and seeds. Local counts, `cut`,
patterns, chains and `closure` can all be reached without the `what_if`
fallback, and at 13×13 or larger the sparser boards yield them more often.

Two counted Boolean units represent a pair's multiplicity. State their ordering
explicitly: a second bridge requires a first. A neighbour numbered one cannot
take a double bridge. These generic count and exclusion constraints expose
obvious deductions without introducing weighted or puzzle-specific core rules.
The connected graph uses only the first unit, and nothing bounds how many pairs
are used, so a loop is a legal answer.

## Hitori

`fresh hitori` grows a connected shading with no two shaded cells touching, gives
each line a random Latin ordering, then copies a neighbour's number into every
shaded cell, so the duplicates are the deduction. Boards with a second answer are
redrawn; `--open-share` lowers the share of shaded cells.

The ladder reaches `cover2`, `chains` and `what_if` on these boards. It does not
produce `single`, `count` or `reach` examples: uniqueness leans on a repeated
number's pair of cells (a `cover2` combination) or on the connectedness of the
open cells, so that gap is recorded under coverage gaps instead of shipping a
trivial board. Keep numbers in 1..Size for readable pictures.

## Slitherlink

`fresh slitherlink` grows a random hole-free polyomino on the cell grid and uses
its boundary as the loop, so every lattice point already has degree two; a pinch
point (a diagonal join) is rejected. Each cell's clue counts its sides on that
boundary, and clues are thinned while the answer stays unique — `--open-share`
asks for fewer clues. The sample set starts at `count` and jumps to
`subsumption`, `cover3`, `closure` and `what_if`; there is no `reach`/`cut`/`chains`
board yet, which is recorded under coverage gaps.

The model is edge-centric: one Boolean per lattice edge, a `COUNT` per numbered
cell and per point (`{0, 2}`), and one graph over the points a line passes
through, fed by a reified "point is used" literal. Do not add loops by hand: the
boundary construction and the brute force both enforce the single-loop rule. The
web player uses the generic `links` block with one-bit edges (`values: ["0", "1"]`)
and a pre-rendered line drawing, so no TypeScript change is needed for a new edge
family.

## Coloured Shikaku

Start with `puzzle-lab sweep coloured-shikaku --size 4 --open-share 0.6`. The
builder plants a four-coloured rectangular tiling, pairs some same-colour
markers, and thins area numbers and colour givens while keeping a unique
partition **and** colouring. Look for boards where removing the letter labels
loses uniqueness, so the letters matter. Start at 3 × 3 to 6 × 6: larger boards
with few givens can make the cover deductions expensive. Matching letters are
local to one board. Do not copy published boards or use standard Shikaku
statistics to grade this variant.

## Square Jam

Start with `puzzle-lab sweep square-jam --size 4 --open-share 0.6`. The builder
tiles the grid with squares that never meet four at a corner, four-colours them,
letters every cell by colour, then thins colour givens (keeping at least one)
and letters while the tiling and colouring stay unique. `--open-share` near 1
leaves few letters and hard boards; easy (`single`) boards appear only at 4 × 4
with low open shares. Grading is the bottleneck, not uniqueness: sparse 5 × 5
boards that need `what_if` take seconds to over a minute, and 6 × 6 ones minutes,
so time a candidate with `uv run csp FILE` before choosing it. 4 × 4 `what_if`
boards grade in about a second.

## Unique Marker

Start with `puzzle-lab sweep unique-marker --size 4 --open-share 0`. The
builder tiles the board with tetrominoes, assigns each one a colour and a cell
or internal-edge marker, and adds lettered decoys on borders. It replaces
some fixed colours with letters or `?` only while the tiling and colouring
remain jointly unique. Higher `--open-share` allows more decoys and fewer fixed
colours. For larger boards, start with one decoy and measure the solver's
grading time before choosing examples. Check that the independent solution
marks at least one lettered edge `inactive` across the published examples, and
that at least one matching letter pair is **active**: the same letter on two
pieces that must share a colour. The builder can thin until every active letter
is gone and only border decoys remain, so inspect the solutions and adjust a
clue or pick another seed until an active pair is load-bearing. The family tests
check both properties over the published examples.

## Towers, Mosaic, Dominosa, Rectangles, Magnets, Undead, Pattern and Map

These eight families share one authoring loop, and its lessons apply to any new
family:

1. Run `puzzle-lab sweep FAMILY --size N --open-share X --seed S --count K --save DIR`
   for a few sizes and floors. The summary line is the honest answer to "which
   tiers can this builder reach?"; pick examples from the saved files, whose
   names carry size, tier, grade and seed, then copy them into `examples/` as
   `<family>_<n>_<rows>x<cols>.txt` with a one-line comment that matches the
   grade you measured.
2. If the sweeps never reach a tier, first ask whether the ladder can: a grade
   needs a rule with something to combine (Map's pairwise `AT_MOST_ONE` rules
   give `subsumption` and `cover2` nothing, so it has no medium rung). If it can,
   add a difficulty search to `csp.climb` instead of picking seeds by hand: it
   mutates a unique board (`climb.rectangles` moves numbers, merges and splits
   pieces) and keeps only unique, ladder-solved boards until the grade lands in
   the tier; `puzzle-lab fresh ... --tier hard` and `sweep --tier hard` call it.
   If it cannot, record the missing tier under coverage gaps in
   `docs/puzzle-collection.md` with the
   reason. Do not hand-edit a board, and do not relabel a neighbouring tier.
3. A hard board that only `what_if` closes is allowed as a family's last and
   hardest example, never more than one per family, but it joins the
   beyond-deduction frontier: add it to `BEYOND_DEDUCTION` in `tests/test_web.py`
   and update both numbers of the "N of the M published" sentences in
   `docs/puzzle-collection.md` and `RELEASE_NOTES.md`
   (`test_the_documented_example_count_matches_the_collection` checks them).
4. Relation-only families (Towers, Magnets, Undead, Pattern, like Kakurasu and
   Tango) rate `relations` whatever their size, so `puzzle-lab` calls a board
   with 16 or fewer variables easy and the bigger ones medium. Their hard tier
   needs `chains`, `cover3` or `what_if`, which only a few of the sweeps reach.
5. Compile pitfalls: assign givens after every constraint exists (see
   `AGENT.md`), keep an auxiliary relation's variables distinct (a Undead sight
   line may cross a cell twice, so its relation lists each cell once and keeps
   the visits separately), and cap relation arity (Towers lines of 7 and Pattern
   lines of 15 are the practical limits).
6. Visual pitfalls: draw the number a player must read on a tile they can
   cover inside `canvas.above()`; give each family cell-level palette items
   (`web.ITEMS`, or `CELL_SOLUTIONS` plus `svg.swatch` when the solver's
   variables are not cells); and use `--png` on one board per family for the
   README. Preview the web player (`web/`, `npm run dev` with exported bundles
   in `web/public/puzzles`, which is not committed) and look at the palette, a
   placed tile and the clue labels before calling the UI done.
7. Families that are a variant of an existing one (the Sudoku variants) are
   `Family:` aliases of the base kind with their own label, so the collection
   gets a section per variant and nothing is renumbered. Add a family to
   `puzzle_lab.SMALL_RELATION_FAMILIES` when all its clues are relations, so a
   board of at most 16 variables rates easy rather than medium. Pick examples
   with different seeds per family; with very small boards the audit still finds
   shared solutions (only 288 4 × 4 Sudoku grids), and the fix is another
   candidate from the same `sweep --save` folder.
8. When a family cannot reach a tier on this engine (Kakuro has no hard board,
   Map no medium one, Sandwich and Skyscraper Sudoku stop at 6 × 6), say so in
   `docs/puzzle-collection.md` with the reason and link the issue that would
   change it (`#46`, `#50`, `#178`), instead of shipping a board of another tier.
