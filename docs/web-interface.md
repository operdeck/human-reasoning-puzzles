# Web interface

Developer guide for `web/`, the TypeScript + Vite player. Players use the
[puzzle index](https://operdeck.github.io/human-reasoning-puzzles/); puzzle authors
need [Model and puzzle formats](model-and-puzzle-formats.md) and
[Murdoku clue grammar](murdoku-grammar.md).

## Local setup

Node 22.12 or later, and Python 3.12+:

```sh
uv sync --extra svg
cd web && npm install
npm run export   # writes web/public/puzzles from --export bundles
npm run dev      # or: npm test, npm run build
```

`npm run build` prerenders pages for search engines and visitors without
JavaScript. See [discoverability](discoverability.md) for the generated pages,
repository topics, site verification, sitemap submission and the optional
cookie-free usage counter.

## Ground rules

- **Backdrops:** decoration only, never part of the solution. They are omitted on
  phones and on booklet pages too full for them; desktop boards, booklet pictures
  and landing previews keep them.
- **Controls:** click or tap a cell, or use the arrow keys and Space or the piece's
  number key. Right-click, long-press or the Cross tool crosses a square;
  Ctrl+Z undoes.
- **Givens:** a cell the puzzle itself fills — a given ship cell, a printed
  digit, a placed figure — has a light-grey background; the player's own pieces
  stay on white. The shade is translucent, so the given's drawing or digit stays
  readable on it, and a given whose palette item carries a colour (a Rectangles
  number, a Map region) keeps that colour instead.
- **Auto-mark:** available on every playable board, even when there is nothing
  extra to mark. It can cross ruled-out squares and used figure buttons, hide
  ruled-out pencil marks, light Akari squares, or strike a Map colour already
  used by a neighbouring region. A clue turns **red** when the entries already
  break it, on the printed clue or island itself. **Green** is reserved for a
  quota the clue itself states — bulbs beside a numbered wall, ships or tents in
  a line, stars in a row, mines or black cells in a window, loop edges around a
  cell, an island's bridges, a line's weighted total, a balanced line, a
  completed Nonogram line, a finished rectangle, a full sightline. A clue whose
  number the player has to work out is **red-only**: cages (Calcudoku, Killer,
  Kakuro), arrows, parity cells, sandwiches and visibility lines never turn green,
  because a matching sum does not make the digits right. Cages and directional
  sums wait until full. Completed line clues use their original number or the
  line's outside boundary; Rectangles outlines the assigned region above its
  target area. A solid or dashed edge distinguishes the two states without
  colour. Pattern has no explicit white input: blanks and manual Crosses leave
  ordinary partly-white lines unjudged.
- **Notes:** digit puzzles only, key N. Auto-mark hides notes ruled out by a
  placed peer.
- **Warnings:** independent of auto-mark, on by default, saved per puzzle.
  Mistakes stay editable; conflicting placements show the other cell and the
  exported rule when available, without consulting the solution. Warnings
  never prevent a placement. Clearing the board preserves both help settings.
- **Check** compares the current entries with the stored answer. There are no
  interactive Hint or Show solution buttons.
- **Progress** is saved in the browser.
- **Solution steps:** the last tab of the side panel holds the worked solution, the
  same text as `--explain` and the booklet, behind a spoiler warning. The panel
  is always tabbed, so the steps never show until that tab is chosen; reading
  them changes nothing on the board. Incomplete steps say so, and a bundle
  without steps shows that none are available.
- **Murdoku:** figure cards replace the figure buttons; select a card to place a
  figure. Hover over a cell, or reach it with the arrow keys, to read its area,
  objects, count rules, marked-cell rules and occupant. The Case details tab keeps
  objects, board symbols, roles and attributes together. References to figures
  are bold. Object tooltips use the object name as a label, keeping any article
  supplied by the puzzle author even when the object occurs in multiple cells.
  The standard `door` and `window` symbols are localized in Dutch tooltips
  unless the author supplies a name in `Words:`.
- **Rooms:** choose a person in the tray and tap a room, or tap a room and then
  a person. Number keys pick a person, Tab or the arrow keys move between rooms,
  Delete removes an occupant, right-click or long-press unassigns and Ctrl+Z
  undoes. Each room shows one slot per capacity unit. Exactly at capacity is
  valid; an over-capacity move is accepted and can produce a text warning.
- **Family boundary:** family knowledge lives in `src/csp/web.py`, not in
  TypeScript. After changing `web/`, run `npx tsc --noEmit` and `npm test`.
- **Grades:** puzzle entries show a player-facing label instead of the solver's
  internal rule name (`single`, `relations`, …), and a “Difficulty ratings”
  glossary under the family the wheel landed on defines each label and the
  “beyond deduction” badge. Each puzzle page centers its family or series above
  the title and shows the same difficulty label in small letters below it,
  before the assistance checkboxes on their own row. Labels, definitions and
  glossary copy live in `web/src/grades.mjs`,
  which `scripts/prerender.mjs` imports as well, so the static pages, the puzzle
  descriptions and the player agree; `index.json` keeps the raw grade for
  tooling. A new rung on the solver's ladder needs an entry there, and an
  unknown grade stays visible under its raw name.
- **Family roulette:** the index opens with a wheel of puzzle families
  (`web/src/wheel.ts`), one slice per section, and shows only the family the
  wheel came to rest on, below it. *Spin the wheel* lands on a random family and
  never repeats the one showing; dragging or flicking the wheel browses it by
  hand, naming the family sliding past. Two steppers walk the family list in
  reading order and wrap around: the ‹ › buttons under the wheel and the
  previous/next links beside the GitHub link in the header, which are real
  `#family-…` links while a plain click turns the wheel. A slice's caption is its
  family without a shared “Murdoku · ” prefix, the full name stays in the
  tooltip, and captions are cut to the room a slice has. The turn is a CSS
  transform on the rotor, so `prefers-reduced-motion` lands at once. The
  prerendered home page still lists every family for crawlers and for readers
  without JavaScript; the wheel is the way in, not the only way.
- **Family anchors:** every index section has an id from `web/src/sections.mjs`
  (`#family-` plus the section label in lowercase words, e.g.
  `#family-tents-and-trees`). The router treats such a hash as "select this
  family" rather than a puzzle id: the wheel opens on it, and the README gallery
  links to these anchors from both the family name and its picture. A choice
  made on the wheel writes the same hash with `replaceState`, so the address can
  be shared without adding a history entry per turn.
- **Family rules:** every family section states its rules once, under its preview and
  its puzzle links: the “How to play” block above the difficulty glossary. The
  text is family-level, not per puzzle, because a bundle's `rules` list gains that
  puzzle's own givens (fleet sizes, mine counts, Kropki dots, jigsaw boxes). It
  lives in `src/csp/web.py`: `SECTION_RULES` per section label, reusing the
  wording in `story.py` so the player, the booklet and the index agree, and one
  `MURDOKU_ABOUT` description for the whole Murdoku family, whose rules are
  written per case. `--export` puts it on the section's first index entry, like
  the card picture; a section without an entry shows no block, and
  `tests/test_web.py` fails when a published section has no description.
  A family with no browser player leads its block with “Not playable online yet.”
  and the `unsupported` reason from the bundle, then still states the rules; the
  per-puzzle badge covers a section where only some puzzles play. That reason is a
  full sentence: the index shows it verbatim. A Murdoku block also ends with the
  inventor's credit (`credit.ts` in the app, `MURDOKU_CREDIT` in `prerender.mjs`),
  so the line appears only while a Murdoku family is on show, never in the site
  header.
- **Section cards:** each family section's thumbnail is the same picture as its
  README gallery card, not the unsolved static board. `collection.SECTION_PREVIEWS`
  names the `docs/images` file once; `--export` copies it into the site and marks
  the section's first index entry with `preview`, and both the app and the
  prerendered pages still fall back to the entry's `static` SVG when a section has
  no card (the Murdoku series and the Sudoku variants have none). The wheel shows
  one section's card at a time; the prerendered home page shows them all. Adding a
  card means updating that mapping and the README row together; a test parses the
  gallery and fails when they disagree. The card's text is the section's family
  rule text, not a separate summary: `tests/test_collection.py` checks that the
  README description and the “How to play” block say exactly the same thing.
  Most cards are solved pictures, so a preview gives that one puzzle away by
  design.

## Installable app (PWA)

The published site can be added to an iPhone home screen and opens in standalone
mode (no Safari bars):

- **Icons** live in `web/public/`: `apple-touch-icon.png` (180×180),
  `icon-192.png`, `icon-512.png`. They come from the README's first Murdoku case
  (`docs/images/murdoku_1_first_case.png`), cropped to the board and flattened on
  white so iOS does not paint the transparent parts black. Keep the board inside
  the 10% margin; iOS rounds the corners.
- **Manifest:** `web/public/manifest.json` is the `npm run dev` copy. The build
  (`web/scripts/prerender.mjs`) writes the published `dist/manifest.json` from
  `SITE_URL`, with absolute `start_url`, `scope` and icon paths under
  `/human-reasoning-puzzles/`. Change the site path in one place, not in the
  icons.
- **Head:** every prerendered page (home, `/murdoku/`, `/p/<id>/`) gets the
  manifest, apple-touch-icon, apple-mobile-web-app meta tags and `theme-color`
  from `head()`; the viewport is `viewport-fit=cover`. `web/index.html` carries
  the dev copy with relative paths.
- **Safe areas:** `body` pads with `env(safe-area-inset-*)`; every puzzle page
  has a visible "← All puzzles" link, so standalone mode always has a way back.
- **Offline:** the build writes `dist/sw.js` with a cache version hashed from the
  precached files. It precaches the app shell, the `/murdoku/` page, the CSS/JS,
  the manifest, the icons and every `puzzles/*.json|svg` bundle, so all puzzles
  are playable offline after the first load/install.
  Assets and bundles are cache-first; navigations are network-first and fall back
  to the cached shell, whose path-based route (`puzzleIdFromPath`) loads the
  cached bundle. A visited `/p/<id>/` page is also cached on the fly. A new build
  changes the version, so `activate` deletes the old cache. `web/index.html`
  intentionally has no registration (dev); the prerendered pages register
  `${root}sw.js` from `head()`.

Test on an iPhone with Safari → Share → Add to Home Screen. iOS caches the icon:
remove and re-add the shortcut after changing it. Locally, `npm run build`
followed by `npx vite preview` shows the prerendered pages and the manifest.

## Export bundles

`--export DIR` writes an interactive `<stem>.svg` and `<stem>.json` per puzzle,
plus `index.json`. The index carries `schema`, `license` and entries with
`id`, `number`, `section`, `title`, `family`, `familyLabel`, `size`, `grade`,
`deductive` and `playable`; a section's first entry also carries `preview` (its
card picture) and `rules` (the family's rules, described above).
`collection.arrange` supplies the booklet's numbering and sections.

Bundles include:

- `size`, `palette`, `placement`, `givens` and `solution`: board dimensions,
  available items, placement limits and cell or segment values.
- `autoMark`, `regions`, `peers`, `notes`, `status` and `pairs`: generic
  interaction metadata. `status` describes the visible rule and optionally
  an `anchor` matching a `data-clue` element in the SVG. An anchor is not a
  hit target. Counts can carry weights, and rules that require a complete
  scope inspect committed entries, not notes or manual crosses.
  Peer groups derive from model constraints and may include a localized rule
  `description` for warnings; they do not depend on the solution.
- `rules`, `clues`, `key`, `question`, `reveal`, `headings`, `attributes`,
  `roles`, `language` and `license`: the player-facing text.
- `solutionSteps`: worked-solution paragraphs with limited Markdown emphasis,
  and `complete`, indicating whether they reach the solution. The index omits
  these steps.

For published solved puzzles, `deductive: false` marks those graded `what_if`:
this solver needs its trial rule. A bundle may still carry `playable: false` and
an `unsupported` reason for a family the site cannot host yet, and the player then
shows that reason instead of a board; every published family is playable. The
TypeScript bundle and link types are defined in `web/src/game.ts`.

Bridges exports a generic `links` interaction: numbered `nodes` and `segments`
with endpoints, allowed values, SVG drawings, hit targets and mutually exclusive
segments. Click a corridor to cycle zero, one and two bridges; the controls also
offer explicit single/double choices. Progress, undo and checking refer
to segment ids rather than water cells. The TypeScript player reads that
metadata without implementing Bridges rules. Number totals and crossing
feedback use the player's links, not the stored solution.

Rooms exports a generic `assign` interaction: `items` are people, `targets` are
rooms with a capacity, a plan `box`, plan `cells`, colour, properties and one
slot per capacity unit; `solution` maps item ids to target ids. The player keys
`state.placed` by item and values it by target, so undo, saving, checking and
the worked solution use the same plumbing. The hit area is the room box, so a tap
anywhere in a multi-cell room targets the room. Slots are display only; a room's
capacity never has to match its number of plan cells. Capacity feedback uses the
visible capacity and the warnings setting, never the stored solution.

Each Murdoku `key` entry also includes the corresponding board symbol as `svg`. If windows with one name use both wall panes and separate icons, the key shows both.

## Pictures and icons

Every family has one renderer in `picture.py`; SVG, PNG, the booklet and the
player derive from it. Text is converted to paths from the bundled Noto Sans
subset, so output does not depend on installed fonts. Pieces come from
`icons.py`; Murdoku objects and figure icons use `icons.CATALOGUE`. All artwork
is vendored under `src/csp/assets/` with its licences (`NOTICE.md`); rendering
never uses the network. Unknown or unvendored icons fall back to a text label
and `--lint` warns. Add an icon to `CATALOGUE`, run
`uv run python scripts/vendor_emoji.py U+<code>`, and rebuild the font subset with
`scripts/subset_font.py`.
