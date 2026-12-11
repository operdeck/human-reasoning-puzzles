import { trackView } from "./analytics";
import type { Bundle } from "./game";
import { creditLine } from "./credit";
import { el } from "./dom";
import {
  BEYOND_DEDUCTION_NOTE,
  GLOSSARY_INTRO,
  GRADES,
  gradeLabel,
  isKnownGrade,
} from "./grades.mjs";
import { adjacentPuzzles, puzzleIdFromPath, puzzleLink } from "./navigation";
import { SECTION_PREFIX, familySections } from "./sections.mjs";
import { FamilyWheel, WHEEL_ID } from "./wheel";
import { PuzzleView } from "./view";

interface IndexEntry {
  id: string;
  number: number;
  section: string;
  title: string;
  family: string;
  familyLabel: string;
  size: [number, number];
  grade: string;
  deductive: boolean;
  static: string;
  preview?: string;
  /** The section's family rules, on its first entry only; never this puzzle's own. */
  rules?: string[];
  playable: boolean;
  unsupported?: string;
}

interface PuzzleIndex {
  license: string;
  puzzles: IndexEntry[];
}

/** A family section of the index: its heading, its anchor and its puzzles in reading order. */
interface FamilySection {
  label: string;
  anchor: string;
  entries: IndexEntry[];
  /** The family's rules, stated once for the whole section. */
  rules?: string[];
}

const base = new URL("puzzles/", document.baseURI);
const app = document.getElementById("app")!;
let indexRequest: Promise<PuzzleIndex> | undefined;
let puzzleView: PuzzleView | undefined;
let familyWheel: FamilyWheel | undefined;

async function fetchText(name: string): Promise<string> {
  const response = await fetch(new URL(name, base));
  if (!response.ok) throw new Error(`${name}: ${response.status} ${response.statusText}`);
  return response.text();
}

function fetchIndex(): Promise<PuzzleIndex> {
  if (!indexRequest) {
    indexRequest = fetchText("index.json")
      .then((text) => JSON.parse(text) as PuzzleIndex)
      .catch((error: unknown) => {
        indexRequest = undefined;
        throw error;
      });
  }
  return indexRequest;
}

function glossary(): HTMLElement {
  // A <details> control needs no URL: "#glossary" would look like a puzzle id,
  // because the app routes puzzles through the hash.
  return el(
    "details",
    { className: "glossary" },
    el("summary", { textContent: "Difficulty ratings" }),
    el("p", { textContent: GLOSSARY_INTRO }),
    el(
      "dl",
      {},
      ...GRADES.flatMap(({ label, meaning }) => [
        el("dt", { textContent: label }),
        el("dd", { textContent: meaning }),
      ]),
    ),
    el("p", { className: "glossary-badge", textContent: BEYOND_DEDUCTION_NOTE }),
  );
}

/** One family section: its card picture, its heading and its puzzles, as the wheel picks it. */
function familySection(section: FamilySection): HTMLElement {
  const representative = section.entries[0];
  const rules = familyRules(section);
  const preview = el("img", {
    className: "family-thumbnail",
    src: new URL(representative.preview ?? representative.static, base).href,
    alt: `${section.label} puzzle preview`,
    loading: "lazy",
    decoding: "async",
    width: 180,
    height: 180,
  });
  preview.addEventListener("error", () => {
    preview.replaceWith(el("span", {
      className: "family-thumbnail preview-unavailable",
      textContent: "Preview unavailable",
    }));
  }, { once: true });
  return el(
    "section",
    { className: "family", id: section.anchor },
    el("div", { className: "family-preview" }, preview),
    el(
      "div",
      { className: "family-puzzles" },
      el("h2", { textContent: section.label }),
      el("ul", { className: "puzzle-list" }, ...section.entries.map(puzzleItem)),
    ),
    ...(rules ? [rules] : []),
  );
}

/** Why none of this family's puzzles can be played in the browser yet, if none can. */
function unplayableCaveat(section: FamilySection): string | undefined {
  const unplayable = section.entries.filter((entry) => entry.playable === false);
  if (!unplayable.length || unplayable.length < section.entries.length) return undefined;
  return unplayable[0].unsupported ?? "";
}

/**
 * How to play this kind of puzzle, from the section's own rules rather than a
 * puzzle's, plus anything the family itself needs: a "not playable yet" caveat,
 * or the credit its inventor is due.
 */
function familyRules(section: FamilySection): HTMLElement | undefined {
  const rules = section.rules ?? [];
  const caveat = unplayableCaveat(section);
  const murdoku = section.entries[0].family === "murdoku";
  if (!rules.length && caveat === undefined && !murdoku) return undefined;
  const block = el("section", { className: "family-rules" });
  if (caveat !== undefined) {
    block.append(el(
      "p",
      { className: "family-caveat" },
      el("strong", { textContent: "Not playable online yet." }),
      ...(caveat ? [` ${caveat}`] : []),
    ));
  }
  if (rules.length) {
    block.append(
      el("h3", { textContent: "How to play" }),
      el("ul", {}, ...rules.map((rule) => el("li", { textContent: rule }))),
    );
  }
  if (murdoku) block.append(creditLine());
  return block;
}

/** One puzzle in a family list: its link, size and grade, and its caveat badges. */
function puzzleItem(entry: IndexEntry): HTMLElement {
  const link = puzzleLink(entry.id);
  link.textContent = `${entry.number}. ${entry.title}`;
  const meta = el("span", {
    className: "meta",
    textContent: `${entry.size[0]}×${entry.size[1]} · ${gradeLabel(entry.grade)}`,
  });
  if (!isKnownGrade(entry.grade)) {
    meta.title = "This solver grade has no player-facing name yet.";
  }
  return el(
    "li",
    {},
    link,
    meta,
    ...(entry.deductive === false
      ? [el("span", {
          className: "badge",
          textContent: "beyond deduction",
          title: "Only this solver's What if trials close this puzzle.",
        })]
      : []),
    ...(entry.playable
      ? []
      : [el("span", { className: "badge", textContent: "not yet supported", title: entry.unsupported ?? "" })]),
  );
}

/**
 * The `#family-…` hand-off from the README gallery or a prerendered page, or ""
 * for a plain visit. Never a puzzle id: those route to the player.
 */
function sectionFromHash(): string {
  const hash = location.hash.slice(1);
  if (!hash.startsWith(SECTION_PREFIX)) return "";
  try {
    return decodeURIComponent(hash);
  } catch {
    return "";
  }
}

/**
 * The family links beside the GitHub link: they walk the family list one section
 * at a time, the way scrolling the old long list did. Each is a real
 * `#family-…` link, so it can still be opened in a new tab, while a plain click
 * turns the wheel instead of rebuilding the index.
 */
function familyNav(
  sections: readonly FamilySection[],
  wheel: () => FamilyWheel | undefined,
): [HTMLElement, (position: number) => void] {
  const link = (delta: number, text: string): HTMLAnchorElement => {
    const anchor = el("a", { href: "#", textContent: text });
    anchor.addEventListener("click", (event) => {
      if (event.defaultPrevented || event.button !== 0 ||
          event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const current = wheel();
      if (!current) return;
      event.preventDefault();
      current.step(delta);
    });
    return anchor;
  };
  const previous = link(-1, "‹ Previous family");
  const next = link(1, "Next family ›");
  const nav = el("nav", { className: "family-nav" }, previous, next);
  nav.setAttribute("aria-label", "Puzzle families");
  /** Point both links at the families either side of `position`, wrapping around. */
  const update = (position: number) => {
    const count = sections.length;
    const at = (delta: number) => sections[(((position + delta) % count) + count) % count];
    const targets: [HTMLAnchorElement, string, FamilySection][] = [
      [previous, "Previous family", at(-1)],
      [next, "Next family", at(1)],
    ];
    for (const [anchor, name, target] of targets) {
      anchor.href = `#${target.anchor}`;
      anchor.title = target.label;
      anchor.setAttribute("aria-label", `${name}: ${target.label}`);
    }
  };
  return [nav, update];
}

async function showIndex(current: () => boolean): Promise<void> {
  const index = await fetchIndex();
  if (!current()) return;
  puzzleView?.destroy();
  puzzleView = undefined;
  familyWheel?.destroy();
  familyWheel = undefined;
  document.title = "Human reasoning puzzles";
  // The export is in reading order, as in the booklet; the wheel makes families of it.
  const sections: FamilySection[] = familySections(index.puzzles).map(
    ({ label, anchor, entries }) => ({ label, anchor, entries, rules: entries[0].rules }),
  );
  const wanted = sectionFromHash();
  const showing = Math.max(0, sections.findIndex((section) => section.anchor === wanted));
  const panel = el("div", { className: "family-panel" });
  const [nav, pointNavTo] = familyNav(sections, () => familyWheel);
  const showFamily = (position: number) => {
    const section = sections[position];
    panel.replaceChildren(familySection(section));
    pointNavTo(position);
    // Keep the address shareable, without a history entry for every turn.
    history.replaceState(null, "", `#${section.anchor}`);
  };
  familyWheel = sections.length
    ? new FamilyWheel({
        families: sections.map((section) => section.label),
        initial: showing,
        onSelect: showFamily,
      })
    : undefined;
  if (familyWheel) showFamily(showing);
  app.replaceChildren(
    el(
      "header",
      { className: "site-header" },
      el("h1", { textContent: "Human reasoning puzzles" }),
      el("p", {
        textContent:
          "Logic puzzles that can be solved by reasoning alone, as a person would. " +
          "Spin the wheel for a family and pick a puzzle to play in the browser.",
      }),
      el(
        "div",
        { className: "site-links" },
        ...(sections.length ? [nav] : []),
        el(
          "p",
          { className: "repo-link" },
          el("a", {
            href: "https://github.com/operdeck/human-reasoning-puzzles",
            textContent: "GitHub",
            target: "_blank",
            rel: "noreferrer",
            title: "View the source repository on GitHub",
          }),
        ),
      ),
    ),
    ...(familyWheel ? [familyWheel.element, panel] : []),
    glossary(),
    el(
      "footer",
      {},
      el(
        "p",
        {},
        `${index.license} `,
        el("a", {
          href: "https://github.com/operdeck/human-reasoning-puzzles/blob/main/examples/LICENSE.md",
          textContent: "Licence",
        }),
      ),
    ),
  );
}

async function showPuzzle(id: string, current: () => boolean): Promise<void> {
  const [bundleText, svg, index] = await Promise.all([
    fetchText(`${id}.json`),
    fetchText(`${id}.svg`),
    fetchIndex(),
  ]);
  if (!current()) return;
  const bundle = JSON.parse(bundleText) as Bundle;
  puzzleView?.destroy();
  familyWheel?.destroy();
  familyWheel = undefined;
  puzzleView = new PuzzleView(bundle, svg, adjacentPuzzles(index.puzzles, id));
  puzzleView.render(app);
}

let routing = 0;

async function route(): Promise<void> {
  // The app shell served for an offline /p/<id>/ navigation has no data-puzzle-id;
  // read the id from the path then. A hash or the static page still wins.
  const fromPath = puzzleIdFromPath(location.pathname, new URL(document.baseURI).pathname);
  const id = decodeURIComponent(location.hash.slice(1) || app.dataset.puzzleId || fromPath || "");
  const ticket = ++routing;
  // A later hash change wins, even if this page arrives after it.
  const current = () => ticket === routing;
  // `#family-...` names an index section, never a puzzle.
  const section = id.startsWith(SECTION_PREFIX) ? id : "";
  const puzzle = !section && id && /^[\w.-]+$/.test(id) ? id : "";
  try {
    if (puzzle) await showPuzzle(puzzle, current);
    else await showIndex(current);
    if (!current()) return;
    // One anonymous view per route, on the puzzle's canonical path.
    trackView(puzzle || undefined);
  } catch (error) {
    if (!current()) return;
    puzzleView?.destroy();
    puzzleView = undefined;
    familyWheel?.destroy();
    familyWheel = undefined;
    app.replaceChildren(
      el("p", { className: "error", textContent: `Could not load the puzzle: ${String(error)}` }),
      el("a", { href: "#", textContent: "← All puzzles" }),
    );
  }
  if (!current()) return;
  // A `#family-…` link shows that family; start at the wheel that selected it.
  const target = section
    ? document.getElementById(WHEEL_ID) ?? document.getElementById(section)
    : null;
  if (target) target.scrollIntoView();
  else window.scrollTo(0, 0);
}

window.addEventListener("hashchange", route);
void route();
