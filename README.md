# Human Reasoning Puzzles

**Play free logic puzzles online, and build your own with an explainable Python constraint solver.**

[![Play the puzzles](https://img.shields.io/badge/%E2%96%B6%20Play%20the%20puzzles-online-2ea44f?style=for-the-badge)](https://operdeck.github.io/human-reasoning-puzzles/)

**On iPhone:** open the site in Safari, tap Share and choose *Add to Home Screen*; it opens without Safari bars.

Explore playable and printable puzzles, from Sudoku, Queens and Star Battle to
Zebra grids and Murdoku mystery series. An explainable constraint engine solves the
way a person would with named deduction rules; Puzzle Lab creates and validates
puzzles, and a [typed Murdoku clue language](#a-murdoku-clue-language-that-says-what-you-mean)
expresses complex relations between people, areas and objects.

**For players:** Murdoku, Sudoku, Queens, Kakuro, Akari and more run in the browser with
notes and auto-marking, and keep working offline once installed. **For developers:** a
Python 3.12 constraint engine, generator, grader and TypeScript + Vite player, Apache-2.0.

## A first Murdoku case

Four people on a 4 × 4 floor plan with three rooms, one per row and column.
Trees, bushes, tables and cabinets block cells; chairs and the bed are standable.

<table>
<tr><td><img src="docs/images/murdoku_1_first_case.png" width="230" alt="Murdoku first case"></td><td>

**Clues**

1. Ingrid is on a chair.
2. Joost is next to the tree.
3. Lotte is on the bed.

**Wouter**, the victim, takes the last free square and is alone with the
murderer.

</td></tr>
</table>

<details>
<summary>Show the worked solution</summary>

- **The direct clues.** Ingrid is on a chair (1). Joost is beside the tree (2). An area boundary separates r2c2 from the tree; beside requires the same area, so **Joost on r1c1** (on the patio). Lotte is on the bed (3): **in the guest room**.

- By *r1c1 holds at most one person*, *exactly one person per row* and *exactly one person per column*, Joost takes column 1; therefore **Lotte on r4c2** is the only remaining place and **Joost occupies row 1 and column 1; exactly one person occupies each row and column, so no one else can use those lines**.

- By *r4c2 holds at most one person*, *exactly one person per row* and *exactly one person per column*, Lotte takes row 4; therefore **Ingrid on r3c4** is the only remaining place and **Lotte occupies row 4 and column 2; the one-person-per-line rule excludes everyone else**.

- By *r3c4 holds at most one person* and *exactly one person per row*, Ingrid takes row 3; therefore **Wouter on r2c3** is the only remaining place.

- **Answer.** Ingrid did it: she shares the sitting room with Wouter.

<img src="docs/images/murdoku_1_first_case-solution.png" width="230" alt="Murdoku solution">
</details>

## Credits

**Murdoku is [Manuel Garand](https://murdoku.com)'s invention, not this project's.** He is a puzzle maker from Montréal, and his Murdoku books (Lannoo in Dutch, Union Square & Co. in English) are the real thing, so buy one and solve it with pen and paper. The puzzles here are the author's own, some written with AI help; they are an homage, not a replacement. Murdoku is a trademark of Digivoid Studios Inc., and this project is not affiliated with it.

## Quick start

Requires Python 3.12+. Run directly with `uv`:

```bash
uv run csp examples/sudoku_1_4x4.txt
uv run csp examples/demo/murdoku_1_first_case.txt --explain
uv run csp examples/queens_6_4x4.txt --show-model
uv run csp examples/akari_1_6x6.txt --svg akari.svg
uv run puzzle-lab rate examples/queens_1_4x4.txt
uv run puzzle-lab fresh starbattle --size 7 --stars 1 --tier easy --output /tmp/queens.txt
```

`--explain` writes a worked solution, `--grade` prints the hardest deduction used, `--show-model` explains the compiled model, `--brute-force` checks uniqueness, and `--svg`/`--png` draw the puzzle and its solution. Every other option is in [CLI options](docs/cli.md); generation, rating and validation are in the [non-Murdoku authoring skill](.github/skills/non-murdoku-puzzle-authoring/SKILL.md), Murdoku has its own skill, and file formats are in [Model and puzzle formats](docs/model-and-puzzle-formats.md).

## A Murdoku clue language that says what you mean

Murdoku clues are typed expressions over people, areas, rows, objects and marks,
so one clue can chain several relations. Each clue is type-checked, checked by an
independent brute force, and explained by the solver.

> The person on a horse stands in an area next to the area of whoever is on the
> traveller square.

```
some (people on object:horse) in (areas touches (area of (people on mark:traveller)))
```

Read it inside out: the traveller's area, then the areas sharing a side with it;
the outer `in` asks that the horse rider is in one of them. See
[Murdoku clue grammar](docs/murdoku-grammar.md).

## Some other types of puzzles

Many other puzzles are supported. What they have in common is they are solvable by a generic constraint engine.

These are a few examples, not the full
list of supported puzzle families.

<table>
<tr>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-queens">Queens</a></strong><br>Place one queen in every row, column and region; queens may not touch, not even diagonally.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-queens"><img src="docs/images/queens_3_7x7-solution.png" width="150" alt="Solved Queens puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-sudoku">Sudoku (Kropki example)</a></strong><br>Fill the grid so every row, column and box contains each digit once.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-sudoku"><img src="docs/images/sudoku_16_4x4_kropki_consecutive_thermometers.png" width="150" alt="Solved Sudoku puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-star-battle">Star Battle</a></strong><br>Place stars so each row, column and region holds the same number; stars may not touch, not even diagonally.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-star-battle"><img src="docs/images/starbattle_2_8x8-solution.png" width="150" alt="Solved Star Battle puzzle"></a></td>
</tr>
<tr>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-battleships">Battleships</a></strong><br>Place every ship as a straight horizontal or vertical run of cells, one per length the puzzle gives; different ships never touch, not even diagonally. The numbers give the ship cells in each row and column, and waves mark water.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-battleships"><img src="docs/images/battleships_2_8x8_fleet-solution.png" width="150" alt="Solved Battleships puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-tents-and-trees">Tents and Trees</a></strong><br>Put a tent next to each tree (horizontally or vertically), one tent per tree; tents never touch each other, and the numbers give the tents per row and column.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-tents-and-trees"><img src="docs/images/tents_3_4x4-solution.png" width="150" alt="Solved Tents and Trees puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-akari">Light Up / Akari</a></strong><br>Place lights so every white cell is lit and no two lights see each other; a number tells how many lights touch that black cell.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-akari"><img src="docs/images/akari_1_6x6-solution.png" width="150" alt="Solved Akari puzzle"></a></td>
</tr>
</table>

<table>
<tr>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-towers">Towers</a></strong><br>Fill the grid so every row and column holds each height once; an edge clue says how many towers are visible from there, because a tower hides every shorter one behind it.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-towers"><img src="docs/images/towers_2_5x5-solution.png" width="150" alt="Solved Towers puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-mosaic">Mosaic</a></strong><br>Colour every cell black or white; a number says how many cells in the 3x3 block around it, itself included, are black.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-mosaic"><img src="docs/images/mosaic_2_5x5-solution.png" width="150" alt="Solved Mosaic puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-dominosa">Dominosa</a></strong><br>Cover the whole grid with dominoes so that every pair of numbers from the full set (0-0, 0-1, ... up to the highest number) is used exactly once. Each cell shows its number as dots, the way a domino stone does; a cell without dots is a 0.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-dominosa"><img src="docs/images/dominosa_2_6x7-solution.png" width="150" alt="Solved Dominosa puzzle"></a></td>
</tr>
<tr>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-rectangles">Rectangles</a></strong><br>Divide the grid into rectangles so that each contains exactly one number, equal to the number of cells in that rectangle.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-rectangles"><img src="docs/images/rectangles_3_9x9-solution.png" width="150" alt="Solved Rectangles puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-magnets">Magnets</a></strong><br>Each domino is either a magnet, with one plus and one minus end, or neutral. The numbers count the plus (top, left) and minus (bottom, right) ends in each row and column, and touching cells of different dominoes never carry the same pole.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-magnets"><img src="docs/images/magnets_3_6x6-solution.png" width="150" alt="Solved Magnets puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-undead">Undead</a></strong><br>Put a ghost, vampire or zombie in every empty cell so the totals are met. The border numbers count the monsters seen along that line, which bends at every mirror: zombies are always seen, vampires only directly, ghosts only in a mirror.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-undead"><img src="docs/images/undead_5_5x5-solution.png" width="150" alt="Solved Undead puzzle"></a></td>
</tr>
<tr>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-pattern">Pattern</a></strong><br>Fill cells so that each row and column contains the runs of filled cells listed for it, in order, with at least one empty cell between runs.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-pattern"><img src="docs/images/pattern_2_8x8-solution.png" width="150" alt="Solved Pattern puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-map">Map</a></strong><br>Colour every region red, yellow, green or blue so that no two regions that share a border have the same colour; the dotted regions are coloured to start with.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-map"><img src="docs/images/map_3_9x9-solution.png" width="150" alt="Solved Map puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-thermometers">Thermometers</a></strong><br>Fill each thermometer from its bulb without gaps, so that every row and column holds the number of filled cells shown.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-thermometers"><img src="docs/images/thermometers_2_5x5-solution.png" width="150" alt="Solved Thermometers puzzle"></a></td>
</tr>
<tr>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-kakuro">Kakuro</a></strong><br>Fill the white cells with the digits 1 to 9. The number of a clue cell is the sum of the run of white cells below it (down) or to its right (across), and a run never repeats a digit.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-kakuro"><img src="docs/images/kakuro_2_5x5-solution.png" width="150" alt="Solved Kakuro puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-hidato">Hidato</a></strong><br>Write 1 up to the number of open cells so that every number touches the next one, along a side or at a corner; numbers given are fixed.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-hidato"><img src="docs/images/hidato_2_5x5-solution.png" width="150" alt="Solved Hidato puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-killer-sudoku">Killer Sudoku</a></strong><br>Fill the grid so every row, column and box contains each digit once. Each dashed cage holds different digits that add up to the small number in its corner.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-killer-sudoku"><img src="docs/images/killer_2_6x6-solution.png" width="150" alt="Solved Killer Sudoku puzzle"></a></td>
</tr>
<tr>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-rooms">Rooms</a></strong><br>Give every person one room. Several people may share a room, a room may stay empty, and a room never holds more than its capacity; the clues name rooms by their properties and say who is together, apart, alone or where.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-rooms"><img src="docs/images/rooms_2_5x7-solution.png" width="150" alt="Solved Rooms puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-bridges">Bridges / Hashiwokakero</a></strong><br>Connect numbered islands to their nearest horizontal or vertical neighbours. At most two bridges join a pair; each island's number counts its incident bridges. Bridges never cross or pass through other islands. All islands form one connected network.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-bridges"><img src="docs/images/bridges_2_7x7-solution.png" width="150" alt="Solved Bridges puzzle with single and double bridge decks"></a></td>
</tr>
<tr>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-hitori">Hitori</a></strong><br>Shade cells so no row or column shows a number twice among its unshaded cells, two shaded cells never share an edge, and every unshaded cell stays connected to the rest.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-hitori"><img src="docs/images/hitori_1_5x5-solution.png" width="150" alt="Solved Hitori puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-slitherlink">Slitherlink</a></strong><br>Draw one closed loop along the grid lines. A number says how many of its cell's four sides are on the loop; every lattice point meets the line zero or two times, and all drawn lines form that one loop.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-slitherlink"><img src="docs/images/slitherlink_1_5x5-solution.png" width="150" alt="Solved Slitherlink puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-coloured-shikaku">Coloured Shikaku</a></strong><br>Cover the grid with coloured rectangles, each containing exactly one marker. A number gives its rectangle's area; a question mark leaves the area open. Rectangles that share a side have different colours. Matching letters have the same colour, and dotted cells start with their given colour.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-coloured-shikaku"><img src="docs/images/coloured-shikaku_3_4x4-solution.png" width="150" alt="Solved Coloured Shikaku puzzle"></a></td>
</tr>
<tr>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-square-jam">Square Jam</a></strong><br>Cover the grid with coloured squares of any size. No four squares may meet at one corner, and squares that share a side have different colours. Matching letters have the same colour, and dotted cells start with their given colour.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-square-jam"><img src="docs/images/square-jam_3_6x6-solution.png" width="150" alt="Solved Square Jam puzzle"></a></td>
<td><strong><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-unique-marker">Unique Marker</a></strong><br>Divide the grid into tetrominoes, four side-connected cells each, so every cell belongs to exactly one piece and every piece contains exactly one active marker. A marker printed in a cell is always active. A marker printed on the border between two cells is active only if both cells belong to the same piece; on a border between pieces it is ignored. Give both the tiling and the colouring. Each piece takes its active marker's colour: a fixed-colour marker gives that colour, active markers with the same letter share a colour, different letters are not linked, and a question mark gives no colour. Pieces that share a side must have different colours, so each piece is one connected patch of one colour.<br><a href="https://operdeck.github.io/human-reasoning-puzzles/#family-unique-marker"><img src="docs/images/unique-marker_6_6x6-solution.png" width="150" alt="Solved Unique Marker puzzle"></a></td>
</tr>
</table>

## Play offline

Open the site once and the whole collection stays on the device: every puzzle, its
notes and its worked solution. After that, flight mode changes nothing, which makes
it a good travelling companion. Add it to your home screen and it opens as an app,
with no account and no ads.

## Play Online

`web/` is a TypeScript + Vite player for every example, published to
[GitHub Pages](https://operdeck.github.io/human-reasoning-puzzles/) by
`.github/workflows/pages.yml` on pushes to `main`. The site opens with a roulette
wheel of puzzle families: spin it for a random family, drag it to browse, or tap
a family's slice, and only that family's puzzles show below. Python is the single
source of truth; the player reads `--export` bundles. See
[Web interface](docs/web-interface.md) for setup, controls, notes, warnings and
ground rules.

<img align="right" src="web/public/apple-touch-icon.png" width="100"
alt="Home-screen icon of the puzzle player">

The same site installs as an iPhone home-screen app: open it in Safari, tap
Share and choose *Add to Home Screen*, and it opens without Safari bars. That is
also what makes [offline play](#play-offline) work: the build writes the manifest,
the icons and a service worker that precaches the app shell, the assets and every
puzzle bundle. See [Installable app](docs/web-interface.md#installable-app-pwa).

On a Mac, `scripts/install_macos_app.py` builds a Dock app with its own icon that
serves the local player and stops it when you quit:

```bash
uv run python scripts/install_macos_app.py --build --force
```

See [macOS app shortcut](docs/macos-app.md).

<sub>Anonymous, cookie-free site usage is visible in the private
[GoatCounter dashboard](https://prrrdoku.goatcounter.com/).</sub>

## Also from this maker

[Chrono Groove](https://github.com/operdeck/ChronoGroove) is a free classical
music timeline party game for Spotify: scan a track with QRSong, listen, and
place the work in the right century. Open source, written in Python and
Streamlit.

## Licence

The code is Apache 2.0 (see `LICENSE`). The puzzles in `examples/` are **not**: they are
© Otto Perdeck, all rights reserved, and may not be copied or reused without the author's
explicit permission (see `examples/LICENSE.md`); playing them on this project's own site is
allowed. Generated `--docx` booklets and the web player carry this notice.
