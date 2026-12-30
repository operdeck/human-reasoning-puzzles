# Notes for agents working on this repo

This is the canonical repository guide for Copilot, Cline, Claude, and other
coding agents. Read it first, then read `README.md` for the model and how the
puzzles map onto it. Use a task-specific skill only when one applies.

**Agents never merge.** Branch, commit in meaningful chunks, open the pull
request early and stop at a green PR with its check URL. Opening, reviewing and
merging are the human authors' responsibility, and `main` moves only when a human
merges it — never enable auto-merge, never fast-forward `main`, and never merge
"because CI is green".

## Intent

A single constraint engine that solves many puzzle families **the way a person
would** — by named deduction rules that can explain themselves — rather than
by search. Adding a puzzle should mean writing a compiler, not touching the
solver.

Explainability is a goal, not a side effect: every deduction lands in
`model.log` with a rule name and a human-readable reason, which is what
`--verbose` and `--step` print.

## Invariants — do not break these

`COUNT` constraints list allowed totals of true literals. Their optional
`reified_by` literal is true exactly when the total is allowed. Keep count
propagation sound for gaps and parity as well as interval bounds; a count
constraint creates a strong link only when both-false support is impossible.

**`AT_MOST_ONE` must never force a value.** It forbids a second truth; it does
not require a first. `EXACTLY_ONE` forces its final option; `COUNT` forces a
literal only when its allowed totals leave one feasible completion. An earlier
version of this code had one `Group` type doing both
jobs, which is sound for Sudoku (9 cells, 9 digits, each used once) and
unsound for Murdoku (7 people, 43 squares, most empty). It concluded things
like "square 37 only fits Vladimir, so Vladimir is there". There is a
regression test for this: `test_at_most_one_does_not_force`.

**Rules return `True` only if they changed something**, and the solver
restarts the ladder on any success. A rule that reports change without
changing state loops forever.

**`core.py` imports nothing from puzzle modules.** Progress is reported via
the `on_step` callback so the engine never learns how to draw a board. If you
find yourself importing a renderer into core, the callback is what you want.

**Every rule must be sound for any model**, not just the puzzles in
`examples/`. Prove it before adding it. `rule_subsumption` carries its proof
in the docstring; follow that pattern.

**Only `core` touches model internals.** Puzzle modules, the CLI and the
tests use the public `Model` API (`literal`, `constrain`, `relate`, the
inspection methods, `assign`/`eliminate`). Renderers learn what changed from
`Step.var`/`Step.value`, never by parsing strings.

**Solving, explaining and drawing are separate layers.** `core` records
*why* each step happened as structure on `Step` (`sources`, `scope`,
`placing`, `trail`), never as wording. `proof` shortens a solve using only
that and the public API. `murdoku` owns the board, and `board_rules()` is the
structured meaning of its board constraints — look names up there, never parse
them. `expression` owns the clue grammar; `murdoku_lang` is Murdoku's front door
(legacy hints and evaluation) and `murdoku_lower` compiles the AST.
Wording (`Language:`, `Words:`, phrasebooks)
lives in `story` and `murdoku_expression_words`; pictures only in `picture`. Explanation concerns
never go on `Board` or into `core`. `test_modules_only_import_their_own_layer`
enforces the import graph.

**One expression grammar serves every clue language.** `expression` owns the
syntax, AST and formatter that `murdoku_lang` and `rooms` both read; each family
resolves names, checks the sorts it knows and lowers the AST in its own layer,
and refuses every form it gives no meaning (with a line and column). Do not add
a second clue parser, and do not put family names or board knowledge in
`expression`: a construct one family needs goes into the shared grammar and the
other family rejects it, as `murdoku_typecheck` does for `sum`/`max`.

## Interfaces

| Boundary | Contract |
|---|---|
| puzzle module -> engine | `compile_puzzle(...) -> Model`; Murdoku uses `murdoku_lower.compile_statements(...)` over `murdoku.compile_board(...)` |
| clue syntax -> family | `expression.parse_statement(...)`; `murdoku_typecheck`/`murdoku_lower` for Murdoku, `rooms.parse_clue` for Rooms |
| engine -> rules | `Rule(name, apply)`, `apply(model) -> bool`; log every deduction under `name` |
| engine -> caller | `Solver(model, rules).solve(on_step) -> Result` |
| progress | `on_step(rule_name, steps)` after each rule that fires |
| CLI -> puzzle | `cli.load(text, kind) -> Puzzle(kind, model, draw)` |
| explanation | `report.describe(model, rules) -> str`, public `Model` API only |
| proof | `Move.of(rule, steps)`, `shortest(start, moves, required=...)`, `replay(start, moves, on_step)`, `episodes(start, moves)`, `essential(model, history, step)` |
| worked solution | `story.explain(text) -> str` for Murdoku; `sudoku_story.explain(text) -> Explanation` for Sudoku; `generic_story.explain(text, start, fired) -> Explanation` for any model |
| brute force | `bruteforce.solutions(text, kind, limit) -> list[dict]`; never imports `core` |

Label every constraint with `family=` when compiling a new puzzle type;
`--show-model` groups by it and falls back to the name with digits masked.
`generic_story` tells every non-Murdoku solve by those families ("By *each
number once per column*") and quotes the constraint name for a single clue,
so write names a player can read. Constraint and relation names must be unique
within a model: proof replay looks them up by name, and
`test_every_example_is_told_completely_with_unique_names` checks every example.
The first paragraph of each rule's docstring is what `--show-model` prints
as that rule's summary, so keep it to one plain sentence.

## Committing and publishing

The repo is **public**: every tracked file is published, so keep credentials and
private material out of it and read the git-ignored `AGENT.local.md` for anything
machine-specific.

- **Branch, commit in meaningful chunks, and open the pull request early.**
  Work on a feature branch with small, single-purpose commits. Push the first
  coherent commit and open the pull request at once — a draft is fine — so CI
  runs in parallel while the rest is written. Add later commits to the same
  pull request instead of holding a long change on disk until it feels
  finished.
- **A puzzle's cast is content, never code.** An author's real people (and any
  private cast) belong in the puzzle file only. Docstrings, tests, examples and
  docs use neutral stand-ins (Ada, Ben, Cleo, Dirk), and a family's module, its
  fixtures and its release note never name someone's family.
- **Puzzle-authoring belongs in the lab.** When a puzzle needs more than a
  correct answer — only certain clue kinds, no alias twice, one person
  discovered last — or a task needs a repeatable authoring step, add it to
  `puzzle-lab`, the relevant skill and its tests instead of writing a one-off
  script: `csp.rooms_search` with `puzzle-lab rooms-clues` and `rooms-check`
  searches and verifies such a brief (this generalises to other families).
- **Run only the tests relevant to the change locally; leave the rest to CI.**
  The full suite is slow. Run the test file or family you changed, plus the
  default `uv run pytest -q` when the change can ripple, and run the linters —
  `uvx ruff check src tests benchmark`, `uvx ruff format --check src tests
  benchmark`, and `uv run mypy src` — for code changes. Do not run the
  `solutions` and `booklet` matrices locally just to be sure: CI runs every
  Python test on 3.12 and 3.13, plus all web checks, on every pull request.
  `.github/workflows/tests.yml` shards them into eight deterministic
  `--shard=INDEX/8` partitions per version, including the `solutions` and
  `booklet` cases; the full-booklet generation test runs separately so it does
  not share a shard with full-site export. Keep CI under 20 minutes and cover
  every puzzle and suite by optimizing or splitting expensive tests, never by
  dropping coverage. CI prints per-test outcomes and slow-test timings.
  Local LLM-based checks that cannot run in CI, such as independent review of
  booklet or web output, may take longer but must be split into reviewable pieces.
- **Do not sit on a push waiting for CI.** A full run takes around half an hour:
  say what is still running and give the check URL, then carry on with the next
  task and poll occasionally; the owner watches the build too.
- **Never merge, and never push `main`.** Merging is an explicit human
  responsibility: finish with a green pull request and hand it over with the
  check URL. Do not enable auto-merge, do not fast-forward `main`, and do not
  merge because CI is green — report the PR and stop.
- **Close the issue a merged PR fixes.** A `Closes #N` line closes it when the
  owner merges; check afterwards and close it by hand only if GitHub did not.
- **No `.docx` or `.pdf` is ever published.** The repo is public, so Word and
  PDF files are source material, not content: they stay out of commits. The
  `proprietary puzzles/` folder no longer exists and its documents are gone from
  this machine, but `.gitignore` keeps the entry in case they return. Stage
  files by explicit path, never `git add -A`.
- **The pre-push check covers the push, not the clone.** Before every push, this
  must print `0` for the commits you are about to publish:
  `git rev-list --objects origin/main..HEAD | grep -ciE '\.(docx|pdf)$|proprietary puzzles/'`.
  Do not widen it to `--all`: that also walks `refs/stash`, `refs/cline/*` and
  old history, where the Orient Express `.docx`
  (`examples/murder-in-the-orient-express/murdoku_orient_express.docx`) is still
  reachable (added in `4696b62`, dropped in `7126130`), so `--all` can never
  print `0` and the check gets ignored.
- **Push without prompts, and keep the credentials local.** `GIT_TERMINAL_PROMPT=0
  git push origin <branch>`, and push your feature branch only: `main` is the
  owner's, so never push to it and never force-push anything. Authentication comes
  from this machine's own setup — the git-ignored `AGENT.local.md` says how — never
  from anything committed here.
- **No credentials in tracked files.** A token, the account name used to
  authenticate, a credential helper or an e-mail address stays out of `AGENT.md`,
  the skills, the docs and the tests; notes about this machine belong in the
  git-ignored `AGENT.local.md`.
- **Never use shell heredocs.** `<<EOF`, `cat <<'PY'`, `git commit -F - <<...`
  and `--body-file /dev/stdin <<...` mangle input in this shell (echoed
  `heredoc>` prompts, truncated or interleaved capture), so do not use them.
  Write scripts, commit messages and PR/issue text to a real file with an editor,
  then pass the file: `git commit -F <file>`, `gh pr create --body-file <file>`,
  `gh issue comment N --comment "$(cat <file>)"`. For a one-line commit message,
  `git commit -m "..."`.
- **Never force-push** or rewrite history that is on `origin`.
- **Published puzzles are not copied.** `prrrdoku1-3.txt` are the owner's
  own puzzles. Anything taken from a book or newspaper gets new names or is
  generated instead, as `wie-doet-het-met-wie-1.txt` and the graded Sudokus and
  Calcudokus are.
- **README pictures and solutions are generated**, never hand-edited: redraw
  `docs/images/*.png` with `--png` (rasterised from the SVG renderer) and re-run `--explain` whenever drawing or
  wording changes, and keep the README in step. The home-screen illustration is
  not a separate mockup: the README shows `web/public/apple-touch-icon.png`, the
  icon the site actually installs, so one file serves the app and the README. In
  the README, "Prrrdoku" appears only as the example file names, not as a general
  term.

## Working alongside the owner

- **Feed general guidance back into the skills.** When the owner gives a rule
  that applies beyond the current task, record it in `AGENT.md` or the relevant
  `.github/skills/.../SKILL.md` in the same pull request. The skills are the
  durable memory; the conversation is not.
- **Never use a heredoc — no exceptions, ever.** `cat <<'EOF' > file`, here-strings
  (`<<<`), and every other here-doc form are banned in this setup, whatever the
  shell, whatever the purpose. Write files with an editor tool or `printf`, and
  give `git commit` its message with `-m`, a second `-m` for the body.
- **Preview every visible change.** A picture, icon, legend, board or web
  player change needs a before/after the owner can look at: render it
  (`--png`, `--export` for the player, `--docx` for the booklet), compare the
  sizes and states that matter, and name or attach the images in the pull
  request. A green test run is not a visual review.

## Adding a rule

Write `rule_x(model) -> bool` in `core.py`, add `Rule("x", rule_x)` to
`DEFAULT_RULES` in cost order, and add a unit test that exercises it on a
hand-built model of a few literals (see
`test_subsumption_prunes_the_wider_constraint`).
`test_every_step_is_logged_under_its_rule_name` fails if the name passed to
`assign`/`eliminate` does not match the `Rule` name.

Candidates, roughly in order of value:

- ~~Naked / hidden subsets, Fish~~ — done as `rule_cover(k)`, the
  *k*-constraint generalisation of subsumption. One rule covers all four
  Sudoku patterns; only connected groups of anchors are searched. *k*=4
  (quads, Jellyfish) is not in the ladder: no example needs it.
- **Chains** — done as `rule_chains`: alternating strong/weak links,
  shortest chain first, with weak links also from two-variable relations.
  Each logged step carries the chain (`Step.chain`) and why each link holds
  (`Step.sources`, one per link), so `proof` can replay it and `story` can
  tell it. Since chains, `what_if` fires only on `prrrdoku3.txt` and the
  fiendish Calcudoku. Next: weak links from relations over three or more
  variables, and keeping links between runs (chains are the slow rung).
- ~~Three-value wings~~ — done as `rule_wing`, the XYZ-Wing: a three-option
  pivot and two two-option helpers that together force their shared value into
  one of three options, so anything linked "not both true" to all three loses
  it. It rests only on those links, so it stays sound for any model, and it
  reaches eliminations `rule_chains` cannot, whose alternating links assume a
  two-option pivot. `follow_wing` replays it, `proof.HARDEST_FIRST` lists it,
  and `story` tells it. No example needs it (see below); on the Norvig corpus
  it takes over one `what_if`.
- ~~Bounded what-if~~ — done as `rule_what_if`, using `Model.clone()`. It
  runs only `single`/`count`/`relations`/`subsumption` on the copy, never itself,
  so it stays one level deep. Within the first variable (fewest options)
  that has a refutable value, it keeps the refutation with the shortest
  trail. Searching *all* variables for the globally shortest one was tried
  and reverted: the fiendish Calcudoku went from 3 what-ifs in 0.15 s to 27
  in 10 s.
- ~~Counting constraints~~ — `Kind.COUNT` accepts an allowed set of true
  counts and an optional `reified_by` literal. `rule_count` handles bounds and
  gaps, whole variables whose options all lie inside the counted literals, and
  shared capacity between disjoint scopes of one family, while `single`,
  `cover2`/`cover3`, and support-checked chain links generalize the existing
  deductions. Proof replay, story narration, and model reports include count
  deductions.

A new rule also needs: a case in `proof.Move` so `--explain` can replay it,
wording in `story` and `generic_story`, and a place in `proof.HARDEST_FIRST`.
`test_no_step_ever_contradicts_the_brute_force_solution` checks every step
it logs on every example.

Keep the ladder honest: if a rule never fires on any example, say so rather
than listing it as working.

## Reading a scan

A transcription starts from a photo or scan. `csp.scan` does the measuring —
`ocr` (macOS Vision through pyobjc, or pytesseract), `find_grid` (lines detected,
not assumed; it refuses ambiguous or uneven fits and tilted pages, but its results
still need visual checking), `tiles` (normalised square cells), `icon_mask` +
`rank_cells` (which cells repeat one example icon) and `contact_sheet` (a labelled
sheet for the owner to correct). `uv run python -m csp.scan PAGE --size N --tiles
DIR --sheet FILE --seed r3c5 --ocr` runs the whole pipeline.

It needs `uv sync --extra scan`; numpy and opencv are imported on first use, so the
solver itself keeps its zero-dependency install. Use `--ocr-language nl+en` to
select Dutch and English; tesseract also needs those language data installed.

What it cannot do is *name* a shape: matching says which cells repeat, never what
an icon depicts. Ask for one example cell per kind or for the lists, and never
invent a cell to make a clue parse — a placeholder board is fine only when the
file header says so. Scans and derived images stay in the git-ignored
`proprietary puzzles/`. The skill's [Reading a scan](.github/skills/murdoku-puzzle-generator/references/reading-a-scan.md)
section has the full workflow and the traps.

## Murdoku format and occupancy

Use the [canonical Murdoku grammar](docs/murdoku-grammar.md)
for file syntax and semantics, and
[the Murdoku authoring skill](.github/skills/murdoku-puzzle-generator/SKILL.md)
for puzzle workflows. Keep vocabulary in the format guide; do not duplicate it
here or accept legacy spellings.

There is one meaning per word, and commas form unions. Multi-element left
operands require an explicit determiner. The reference evaluator defines what
an expression means; the compiler and independent brute force must agree with
it. Lower expressions in `murdoku_lower`, never in `core.py`, and preserve the
tuned pattern table so migration does not change grades. Compose expressions
instead of adding a puzzle-specific keyword.

Repeated `Regions:` IDs form one logical area, even when disconnected;
`AreaTags:` are separate, overlapping sets. Every object footprint explicitly
declares `blocking` or `standable`, is connected, and does not overlap another
footprint. Only free cells are occupiable. Edge items, point objects, and marks
do not occupy cells. People occupy distinct squares, rows, and columns; roles
may overlap unless constrained, while attributes are fixed facts. Names,
colours, and pictures must match what they depict. Every example object and
figure needs a registered icon; the authoring skill has the checklist.

`--lint` reports malformed declarations as errors and missing icons,
unreachable areas, or unused roles as warnings. `--require-forward` also
requires a solve without `what_if`. `--svg` or `--png` without a path writes
`<puzzle-stem>.svg`/`.png` beside the input, and the solved image adds `-solution`;
an explicit path overrides the default. `--interactive` (with `--svg`) adds cell
ids for an app and writes no solution picture. `--nosolution` skips solving and
writes only the puzzle on the console or in PNG/SVG and DOCX/PDF output; existing
solution files are untouched. It cannot be combined with solving options or
`--export`. `--export DIR` writes a JSON
bundle and interactive board per puzzle, plus `index.json`, for the web player in
`web/` (see `src/csp/web.py`; it fails when any puzzle cannot be exported). Each
bundle and index entry records `deductive`, whether the ladder closes the puzzle
without its `what_if` fallback, so the player can flag the beyond-deduction
frontier. The player in `web/`
stays family-agnostic: palettes, scopes, rules and wording come from the bundle,
so new family knowledge belongs in `web.py`, not in TypeScript. On a `links`
board only the nodes the bundle names are click targets; every other cell is
decoration with `pointer-events` off, so a lattice's clue cells cannot swallow a
tap meant for the line between them. The index shows a
player-facing label for each solver grade instead of the internal rule name;
labels, definitions and the glossary copy live in `web/src/grades.mjs`, shared
with `prerender.mjs`, so a new ladder rung needs an entry there (the export
keeps the raw grade). After changing `web/`, run `npx tsc --noEmit` and
`npm test` there. The site is installable as an
iPhone home-screen app and plays offline: `prerender.mjs` writes the manifest,
the PWA head tags and a generated `sw.js` (precaching the shell, assets and every
puzzle bundle), the icons live in `web/public/`, and `prerender.test.ts` checks
the tags, the manifest, the worker and the icon files. Usage counting is opt-in
and silent by default: `prerender.mjs` adds GoatCounter's cookie-free `count.js`
only when `ANALYTICS_URL` is set, `web/src/analytics.ts` counts one view per
route and one `puzzle-solved/<id>` event per browser, and
`docs/discoverability.md` explains the switch and how to read it. The README
states the offline property as a selling point, so keep it in step with the
precache. On macOS,
`scripts/install_macos_app.py` builds `~/Applications/Human Reasoning Puzzles.app`
as a stay-open AppleScript applet that picks a free local port, serves the built
`web/dist` under its published `/human-reasoning-puzzles/` base path (the
prerendered base tag and the service worker need it; at `/` the page is blank) on
`127.0.0.1`, and kills the server on quit (see
`docs/macos-app.md`); a script-only executable would bounce in the Dock forever
because it never finishes launching, and a non-stay-open applet quits at once and
kills its own server. `--docx [FILE]` (or a quoted glob) writes
an editable Word booklet, puzzles first and then solutions, from
`docx_export`. A Murdoku takes two pages, a nearly full-width board with the
story and then the rules, figures, clues and question, and so does its
solution; never shrink a board to save a page. `--nosolution` writes just the
puzzle pages for proof-reading or for a puzzle the rules do not close. New Murdoku
puzzles should carry the optional `Title:`, `Intro:`,
`Figures:`, `Question:`, `Reveal:` and `| wording` booklet text (see the Murdoku
skill) and never commit generated `.docx` files. After significant puzzle or
`story.py` wording changes, do the skill's whole-booklet "Booklet review": read the
generated text for language and consistency, not for solving.

## Murdoku global counts

Use the [expression reference](docs/murdoku-grammar.md#expression-clue-language)
for count and occupancy meaning. The evaluator is authoritative;
`murdoku_lower` lowers counts to generic model primitives outside `core.py`.
Preserve the tuned count/population patterns and their grades rather than
turning every expression into a large relation.

Reified emptiness must be equivalent to zero people on the footprint,
including blocked cells. Reuse an empty Boolean per logical area or cell
even when tags overlap. Migrated free-cell-only counts use `empty free cells`.
Count every entry in `People:` unless the operand explicitly selects a
subset. Attributes are fixed facts: an attribute count may reject an
inconsistent model but cannot locate a person. See
`benchmark/murdoku_global_counts.py` before changing the count/chain workload.
The text board and `--step` show true/open totals, additional demand, and
feasible totals; active location scopes are highlighted without adding
puzzle-specific behavior to `core.py`.
Pictures mark object-related count scopes with subtle dashed rings
(`picture._scope_outline`), not whole-area, line, mark or empty-area counts.
Adjacent object footprints keep separate rings; irregular footprints use
per-square rings so no uncounted square is enclosed. Do not explain the rings
in the static legend or the booklet/web key. Booklet boards draw the rings but
leave out count lines (`count_lines=False`) because the surrounding puzzle text
already states the counts.

## External corpora

Published Sudoku collections live outside git. `benchmark/corpus.py` reads them
into rows of 81 characters, `benchmark/fetch.py` samples them into
`benchmark/.cache/` (git-ignored), and nothing else touches the network:

    uv run python -m benchmark.fetch --source all --count 500 --seed 42

A source names its files and the columns its puzzles hide behind (`question`,
`answer`, `rating`, `source` for sudoku-extreme), so a new collection is a
`Source` plus, when it is neither plain text nor an 81-column CSV, one parser.
Derive an answer only with the brute force and only when the source ships none;
drop and count any row whose answer contradicts its own givens or that has no
unique solution, because a bad oracle blames the engine for a broken file.
Samples are reproducible: the file name and `manifest.json` carry the source
file hashes, bucket, size and seed, and an existing sample is reused until
`--force`. `test_benchmark.py` keeps all of this offline, and holds the import
direction: the benchmark imports `csp`, never the other way round.

## Adding a puzzle family

1. New module with `compile_puzzle(...) -> Model`.
2. Pick the variables carefully — **this is where the real design work is.**
  Ask what the puzzle's constraints quantify over. Murdoku's "at most one
  figure per row and column" is about people, so people are the variables;
  copying Sudoku's cell-centric shape produced an unsatisfiable model.
  Queens and Star Battle share a parser and builder. With `Stars: 1`, region
  variables choose one cell each, with exactly-one row/column constraints and
  at-most-one constraints per 2x2 window; with `Stars: 2+`, cell Booleans and
  count constraints represent multiple stars. One-star boards keep the Queens
  display name, queen piece and rule wording.
3. Express every rule as `EXACTLY_ONE` / `AT_MOST_ONE` sets, plus relations
   (over two or more variables) for clues that link people.
4. A `render(..., title, steps) -> str` function. `steps` are the deductions
   just made; show what they changed, including eliminations a person would
   mark on paper (Murdoku crosses out squares nobody can reach).
5. Wire into `puzzlefile.detect` and `KINDS`, `cli.load` and
   `cli.write_picture`, `bruteforce.SOLVERS`, `picture.py`, and give the
   module a line in the layering test's `ALLOWED` map (`futoshiki.py` is
   the smallest complete example to copy). Draw every piece (stars, tents,
   bulbs, ships...) through `icons`: add a registry `Icon` with a Unicode
   `symbol` for text output and a shape or vendored emoji for pictures, use
   `icons.symbol(...)` in `render()` and `icons.draw(...)` in `picture.py`;
   the parametrised registry test then checks it renders.
6. Add `bruteforce/<family>.py` with `solutions(text, limit) -> list[dict]`,
   a plain search sharing only the reader and the rule definitions. Keep the
   rule definitions (what a clue or cage *means*) in one place that both the
   compiler and the brute force call, as `murdoku.conditions` does.
   Sudoku's `Puzzle.houses()` is the same idea for groups: Jigsaw boxes and
   extra houses (`Extra:`, for NRC boxes and X-Sudoku diagonals alike) are
   defined once and used by compiler, brute force and
   picture alike.
7. Test against an **independent** source of truth — a published solution,
   the brute force, or a property check (permutation, givens preserved).
   Self-consistency is not verification.
8. If people choose containers instead of cells, do not force the player's
   cell state. Add a family-agnostic bundle block (like `links` or `assign`) and
   a matching pure state branch in `web/src/game.ts` and `view.ts`; key
   `placed` by item when the containers are not cells. The plan's hit areas and
   slot geometry come from the exporter; no family name or rule may appear in
   `web/src/*.ts`. Every family ships playable; the player still understands a
   bundle with `playable: false` and an `unsupported` reason, for a family that
   has no board to show yet.
9. Pitfalls every new family has met, each now covered by a shared tool:
   - **Assign givens last.** `Model.assign` only propagates through the
     constraints that exist when it runs, so givens set while the cells are
     still being declared never reach the line counts or "not both" rules, and
     the ladder then needs `what_if` for what `single` should do.
   - **Do not name a module after a builtin** (`map`): call the module
     `mapcolour` and keep `map` as the family name.
   - **Section syntax.** `read_sections` takes `Key: value` on one line only
     before the first block header; every clue line after that is a block
     (`Top:` alone, numbers on the next line). Docstrings and docs show that form.
     A line starting with `#` is a comment, so a grid token may never be `#`
     (blocked cells are `X`); the reader would silently drop the row.
   - **A clue language reuses `expression`.** Do not write a regex grammar:
     parse the shared language, resolve the family's names and sorts, refuse
     every other form with its line and column, document the allowlist, and add
     a migration hint for any form you retire. Rooms is the worked example.
   - **Variants of an existing family** (Killer, Arrow, ... Sudoku) get their own
     `Family:` name in `puzzlefile.FAMILY_KINDS` and `collection.FAMILY_LABELS`, so
     they form separate web and booklet sections without renumbering the base
     family, and their rules are one shared object (`sudoku.Rule`) that compiler,
     brute force and picture all read.
   - **Salt builders that draw a shared object** (a Latin square) with the family
     name, or one seed gives every variant the same answer grid, and the audit then
     reports shared solutions. The 4 × 4 Sudoku has only 288 grids, so collisions
     between small examples still happen: choose another candidate, never edit one.
   - **Clue numbers on tiles a player can cover** (Mosaic, Dominosa,
     Rectangles, Map) are drawn inside `with canvas.above():`, which puts them
     over the player's moves in the web player; clicks pass through.
   - **Solver variables that are not cells** (domino types, rectangles, map
     regions) give the web player a cell-level solution through
     `web.CELL_SOLUTIONS`, and the palette uses registry icons or
     `svg.swatch`/`svg.pastel`/`svg.MAP_COLOURS`, so the picture, palette and
     solution agree.
   - **A family needs a `puzzle-lab fresh` builder** (a random solution, then
     givens or clues thinned with `fresh.thin` while `is_unique` holds), and
     `puzzle-lab sweep FAMILY --size N` shows which tiers and grades it reaches
     before any example is chosen.

For a new family, ship **five** original examples of increasing difficulty —
measured grade first, then size — and check every example for uniqueness and
per-step soundness. At most one of the five, the last and hardest, may need
`what_if`; the other four must close by deduction (`deductive: true`). A
`what_if` example joins `BEYOND_DEDUCTION` in `tests/test_web.py` and the
"N of the M published" counts. Record any tier the ladder cannot reach in
`docs/puzzle-collection.md`. Add its example and
solution visual to the root README's compact gallery, linked to its web index
section, document its model/file syntax in
`docs/model-and-puzzle-formats.md`. Update the relevant authoring skill. Use
existing generic primitives; if they are insufficient, open a separate core
design issue instead of adding puzzle-specific code to `core.py`.

For non-Murdoku puzzle authoring, use the repository `puzzle-lab` CLI to
generate, rate, and search examples. Keep difficulty claims tied to its
deductive solving and uniqueness checks; if the current solver cannot support
a tier for a family, document the gap rather than label an unsolved or trivial
puzzle. Follow `.github/skills/non-murdoku-puzzle-authoring/SKILL.md`.
Murdoku has its own generator skill and tools; do not change them for
non-Murdoku work. `puzzle-lab murdoku-board SPEC` (`src/csp/murdoku_board.py`)
drafts Murdoku boards from a short theme spec; it decides placements only with
the Murdoku brute force, so clue meaning stays in `murdoku`. Use `--avoid
examples` to skip layouts already used in the collection (including rotated,
mirrored and region-renamed copies). A spec's `decor:` objects are excluded
from clue suggestions. `--suggest` closes the kept drafts with
`clue_search suggest`, reports the grade, and checks whether the late figure is
resolved after every other figure. Drafts go to the git-ignored `drafts/`
folder.

The web index is the full visual inventory. Every family section shows the same
card picture as its README gallery card, declared once in
`collection.SECTION_PREVIEWS`: `--export` copies that exact `docs/images` file into
the site and marks the section's first entry with `preview`, and the app and the
prerendered pages fall back to the entry's unsolved `static` picture only when a
section has no card. Most cards are solved pictures, which is why the index reads
as colourful as the README; a test parses the README gallery to keep the two in
step, so never draw a one-off thumbnail. A card's description is the section's
family rule text, not a separate hand-written summary: `tests/test_collection.py`
parses the gallery and fails when the README text and the web “How to play”
block differ. A card's picture links to the same
`#family-…` anchor as its title, so a reader who taps the image reaches the
family's puzzle list. Show one preview per `section`, including
each Murdoku series, not one image per puzzle or one for all Murdoku. Keep the
table-like rows compact: thumbnail first, then puzzle links in one or two
columns. Preserve `collection.arrange` sections and numbering, including separate
Binairo and Tango groups. Check narrow/desktop layouts and puzzle-link
navigation.

The live index opens with a roulette wheel, `web/src/wheel.ts`, instead of the
whole list: one slice per section, a spin that lands on a random family (never
the one already showing), and drag and fling to browse by hand. The family list
is walked in reading order, wrapping around, from two places at once: the ‹ ›
buttons under the wheel and the previous/next links beside the GitHub link in the
header. The header links are real `#family-…` links so they can still be opened
in a new tab, while a plain click turns the wheel. Only the chosen family shows
beneath it, with its card picture, its puzzles and its rules, and the address
keeps that choice (`#family-…`) so a spin can be shared without a history entry.
Those rules are the family's, stated once in `web.SECTION_RULES` and, for all of
Murdoku, in `web.MURDOKU_ABOUT`; a bundle's own `rules` list carries a puzzle's
extra givens and must never stand in for the family, and `tests/test_web.py`
fails when a published section has no description. A family the site cannot host
yet leads its block with "Not playable online yet." before the rules; a section
with only some puzzles playable keeps the per-puzzle "not yet supported" badge
instead. The
prerendered home page
keeps every section as static HTML for crawlers and readers without JavaScript,
so the full-inventory rule applies to that page and to the export, not to the
wheel's one-family-at-a-time view. A family's slice caption drops the "Murdoku · "
prefix it shares with twelve others; keep the full label in the tooltip, the
status line and the section heading. Respect `prefers-reduced-motion` by landing
at once, and check the wheel at narrow and desktop widths.

## Current rule coverage, measured

Numbers from actual runs, not estimates:

| Puzzle | Result | Rules that fired |
|---|---|---|
| `sudoku_1_4x4.txt` | solved, 11 iterations | `single` 10 |
| `sudoku_5_9x9.txt` | solved, 50 iterations | `single` 49 |
| `sudoku_10_9x9_pointing.txt` | solved, 60 iterations | `single` 57, `subsumption` 2 |
| `sudoku_13_9x9_naked_pair.txt` | solved, 65 iterations | `single` 58, `subsumption` 4, `cover2` 2 |
| `sudoku_11_9x9_hidden_pair.txt` | solved, 59 iterations | `single` 56, `cover2` 1, `subsumption` 1 |
| `sudoku_14_9x9_xwing.txt` | solved, 57 iterations | `single` 54, `cover2` 2 |
| `sudoku_15_9x9_swordfish.txt` | solved, 59 iterations | `single` 56, `cover2` 1, `cover3` 1 |
| `sudoku_17_9x9_chains.txt` | solved, 74 iterations | `single` 55, `subsumption` 9, `chains` 6, `cover2` 3 |
| `sudoku_8_9x9_x.txt` | solved, 56 iterations | `single` 55 (two solutions without its diagonals) |
| `sudoku_12_6x6_jigsaw.txt` | solved, 35 iterations | `single` 30, `subsumption` 3, `cover2` 1 |
| `sudoku_6_9x9_nrc.txt` | solved, 54 iterations | `single` 53 (two solutions without its extra boxes) |
| `futoshiki_3_5x5.txt` | solved, 49 iterations | `single` 25, `relations` 12, `chains` 8, `cover2` 3 |
| `wie-doet-het-met-wie-3.txt` | solved, 23 iterations | `single` 10, `relations` 6, `subsumption` 4, `cover2` 2 |
| `murdoku_3_house.txt` | solved, 11 iterations | `single` 5, `relations` 4, `subsumption` 1 |
| `murdoku_sparse_mystery.txt` | solved, 5 iterations | `single` 4 |
| `murdoku_global_counts.txt` | solved, 11 iterations | `single` 8, `count` 2 |
| `murdoku_composition.txt` | solved, 44 iterations | `single` 25, `count` 15, `relations` 3 |
| `japan-2-samen-onderweg.txt` | solved, 29 iterations | `single` 17, `count` 7, `relations` 3, `subsumption` 1 |
| `rooms_1_4x5.txt` | solved, 8 iterations | `single` 4, `count` 3 |
| `rooms_2_5x7.txt` | solved, 9 iterations | `single` 5, `count` 1, `relations` 2 |
| `rooms_3_6x8.txt` | solved, 31 iterations | `single` 15, `count` 2, `relations` 10, `subsumption` 1, `what_if` 2 |
| `prrrdoku1.txt` | solved, 14 iterations | `single` 7, `relations` 4, `subsumption` 2 |
| `prrrdoku2.txt` | solved, 36 iterations | `single` 17, `count` 1, `relations` 14, `chains` 2, `what_if` 1 |
| `prrrdoku3.txt` | solved, 242 iterations | `single` 99, `count` 63, `relations` 67, `subsumption` 5, `cover2` 2, `what_if` 5 |
| `calcudoku_1_4x4.txt` | solved, 23 iterations | `single` 16, `relations` 6 |
| `calcudoku_3_6x6.txt` | solved, 55 iterations | `single` 36, `relations` 18 |
| `calcudoku_4_6x6.txt` | solved, 60 iterations | `single` 36, `relations` 20, `cover2` 3 |
| `calcudoku_5_6x6.txt` | solved, 58 iterations | `single` 36, `relations` 18, `cover2` 3 |
| `calcudoku_6_6x6.txt` | solved, 58 iterations | `single` 36, `relations` 18, `cover2` 3 |
| `calcudoku_7_6x6.txt` | solved, 60 iterations | `single` 36, `relations` 20, `cover2` 3 |
| `calcudoku_8_6x6.txt` | solved, 60 iterations | `single` 36, `relations` 20, `cover2` 3 |
| `calcudoku_9_6x6.txt` | solved, 61 iterations | `single` 36, `relations` 21, `cover2` 3 |
| `calcudoku_10_6x6.txt` | solved, 63 iterations | `single` 36, `relations` 23, `cover2` 3 |
| `calcudoku_11_7x7.txt` | solved, 82 iterations | `single` 49, `relations` 26, `cover2` 4, `cover3` 2 |
| `calcudoku_12_6x6.txt` | solved, 74 iterations | `single` 36, `relations` 30, `cover2` 2, `chains` 2, `what_if` 3 |

The Murdoku rows use expression compilation. Counts include propagation of
hidden gates, not just human placements; migration preserves the hardest rule
and deductive frontier, not the number of auxiliary steps.

No example in `examples/` needs `rule_wing`; it is in the ladder for models
that do, and the Norvig benchmark credits it (see `benchmark/`).

`japan-2-samen-onderweg.txt` shows the count bounds in use. Mio on the bank and Keiko
beside the lantern put two whole variables in Osaka, so `count` raises its
floor to two; the busiest-area comparison then gives Tokyo three; two plus
three reserves all five travellers, so Okinawa's ceiling is zero. The puzzle
needs no `what_if`, and its worked solution states that argument in words.

The Calcudokus were generated the same way as the graded Sudokus (random
Latin square, random cages, uniqueness checked by brute force) because
newspaper puzzles are copyrighted. `test_every_example_is_unique_and_the_engine_finds_it`
re-checks every example with `csp.bruteforce`. Most random 6x6 Calcudokus need only `relations`; about
one in ten needs `cover2`, and fewer need `what_if`.

The graded Sudokus were generated (random minimal puzzles, uniqueness checked
by backtracking) and picked because each needs its rule: the tests cut the
ladder just before it and assert the puzzle stalls. A single firing can
unlock a whole puzzle, so the counts are small.

The late-reveal Prrrdokus preserve their original assignments while changing
the board or clues so Vladimir is the final placement and her companion stays
ambiguous until then. Puzzle 1 moves r4c2 from kampeerplek to speeltuin.
Puzzle 2 replaces Jos's kitchen-shop location clue with
`Anna dir:up Mao = 5` and retains `Jos dir:manhattan Mao >= 13`; it needs
`what_if` and keeps Vladimir last.
Puzzle 3 moves r2c5 from Bankastraat to Helmholtzstraat, moves r1c6 and r2c6
from Bankastraat to Klimgebied Noord to keep Bankastraat connected, and adds
`Mao dir:manhattan Otto <= 6`. `--track-person Vladimir` traces the live square and
region-overlap companion candidates; regression tests check the final
placement, ambiguity and connected region.

Prrrdoku 3 still needs `what_if` (5 firings). The
document's own solution argues by cases too ("Waar zit Anna?"). Its key clue,
"Luna is furthest from Mao", is a three-person relation, which gives chains
no weak links yet.

## Known gaps

- The source documents behind the Prrrdoku files are no longer on this machine
  (they lived, one per puzzle, in the git-ignored `proprietary puzzles/`). Their
  boards were **images** in `word/media/*.png`, with colour legends in the
  tables. If a source ever turns up again, cross-check its transcription against
  the candidate lists in its worked solution and run `--brute-force` on it.
- Puzzle 3 as first published had no solution under same-region, orthogonal
  "next to" semantics: the koffer on r1c5 sat in Bankastraat. Its board,
  solution picture and worked solution were corrected (r1c5 now in
  Helmholtzstraat); puzzle 1's worked solution listed a cross-region square
  for Tjitske and was corrected too. The answers did not change.
- "Only Luna may stand in the water" is the board rule
  `no (people except Luna) in area:water` in `prrrdoku3.txt`, so clue numbers
  still match the document. Its fixed-person lowering preserves the measured
  route without auxiliary gates.
- `--explain` follows the solver's own route, shortened. Where the solver
  still needs `what_if` (Prrrdoku 3), the story says "X kan niet op ...:
  dan ..." rather than the document's more insightful case splits.
- `relations` re-scans every relation from scratch on each pass (it prunes
  a whole relation per firing, so there are few passes). Three-way
  relations (`furthest`) make each scan quadratic in domain size. A
  dirty-variable queue would skip relations whose variables did not change.
