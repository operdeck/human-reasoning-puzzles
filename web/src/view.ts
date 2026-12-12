import {
  assignPerson,
  autoMarks,
  conflictingRegionColour,
  capacityConflict,
  check,
  clearCell,
  emptyState,
  History,
  locked,
  occupied,
  parseCell,
  joinedShape,
  place,
  placementConflict,
  restore,
  roomOccupants,
  setCross,
  struckNotes,
  toggleClue,
  toggleNote,
  cellId,
  usedItems,
  cycleSegment,
  segmentConflict,
  setSegment,
  type AssignTarget,
  type Bundle,
  type CellId,
  type ClueEntry,
  type Named,
  type PaletteItem,
  type State,
  type Verdict,
} from "./game";
import { trackEvent } from "./analytics";
import { clueConflict, clueStatuses } from "./status";
import { puzzleLink, type PuzzleNavigationEntry } from "./navigation";
import { creditLine } from "./credit";
import { GRADES, gradeLabel } from "./grades.mjs";

const SVG_NS = "http://www.w3.org/2000/svg";
const CROSS = "__cross__";
const LONG_PRESS_MS = 450;
let nextTooltipId = 0;

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  props: Partial<HTMLElementTagNameMap[K]> & { className?: string } = {},
  ...children: (Node | string)[]
): HTMLElementTagNameMap[K] {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

/** Inline Markdown emphasis (`**strong**`, `*em*`) as DOM nodes; never parsed as HTML. */
export function emphasis(text: string): DocumentFragment {
  const fragment = document.createDocumentFragment();
  const stack: (DocumentFragment | HTMLElement)[] = [fragment];
  const open: string[] = [];
  for (const part of text.split(/(\*\*|\*)/)) {
    if (part === "**" || part === "*") {
      if (open[open.length - 1] === part) {
        open.pop();
        const closed = stack.pop() as HTMLElement;
        stack[stack.length - 1].append(closed);
      } else {
        open.push(part);
        stack.push(el(part === "**" ? "strong" : "em"));
      }
    } else if (part) {
      stack[stack.length - 1].append(part);
    }
  }
  if (open.length === 0) return fragment;
  const plain = document.createDocumentFragment();
  plain.append(text);
  return plain;
}

/** What stands under the board: the licence, plus the credit when the board is a Murdoku. */
export function footerParagraphs(license: string, family: string): HTMLElement[] {
  const paragraphs = [
    el(
      "p",
      {},
      license + " ",
      el("a", {
        href: "https://github.com/operdeck/human-reasoning-puzzles/blob/main/examples/LICENSE.md",
        textContent: "Licence",
      }),
    ),
  ];
  // The puzzle family is Manuel Garand's invention; say so wherever one of his boards stands.
  if (family === "murdoku") paragraphs.push(creditLine());
  return paragraphs;
}

/** Parse one exported icon or segment; a parser may hand back a plain element. */
function parseSvg(markup: string): SVGSVGElement | null {
  const node = new DOMParser().parseFromString(markup, "image/svg+xml").documentElement;
  return node.tagName.toLowerCase() === "svg" ? (node as unknown as SVGSVGElement) : null;
}

function svgEl(tag: string, attrs: Record<string, string | number> = {}): SVGElement {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
  return node;
}

function storageKey(id: string): string {
  return `hrp:v1:${id}`;
}

function load(bundle: Bundle): State {
  try {
    const raw = localStorage.getItem(storageKey(bundle.id));
    return raw ? restore(bundle, JSON.parse(raw)) : emptyState(bundle);
  } catch {
    return emptyState(bundle);
  }
}

function save(bundle: Bundle, state: State): void {
  try {
    localStorage.setItem(storageKey(bundle.id), JSON.stringify(state));
  } catch {
    // Private mode or full storage: progress just isn't kept.
  }
}

interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

type CellTooltip = {
  x: number;
  y: number;
  keyboard: boolean;
} & ({ cell: CellId } | { lines: string[] });

/** One puzzle: the board from the export, an overlay for the player's moves, and the panel. */
export function verdictText(
  verdict: Verdict,
  language: string,
  reveal?: string,
  missingItem?: { singular: string; plural: string },
): string {
  const nl = language === "nl";
  if (verdict.status === "solved") {
    const story = reveal?.trim() || (nl ? "Alles staat op de goede plek." : "Everything is in the right place.");
    return `${nl ? "Opgelost!" : "Solved!"} ${story}`;
  }
  if (verdict.status === "wrong") {
    const n = verdict.wrong;
    if (nl) return `Nog niet goed: ${n} ${n === 1 ? "stuk staat" : "stukken staan"} op de verkeerde plek.`;
    return `Not right: ${n} piece${n === 1 ? " is" : "s are"} in the wrong place.`;
  }
  const m = verdict.missing;
  if (missingItem) {
    const item = m === 1 ? missingItem.singular : missingItem.plural;
    return nl
      ? `Nog geen fouten; nog ${m} ${item} te plaatsen.`
      : `No mistakes so far; ${m} ${item} still to place.`;
  }
  return nl ? `Nog geen fouten; nog ${m} te plaatsen.` : `No mistakes so far; ${m} still to place.`;
}

export function mineCounter(
  bundle: Pick<Bundle, "language" | "totals">,
  state: Pick<State, "placed">,
): { text: string; overLimit: boolean } | null {
  const total = bundle.totals?.mine;
  if (total === undefined) return null;
  const placed = Object.values(state.placed).filter((item) => item === "mine").length;
  return {
    text: `${bundle.language === "nl" ? "Mijnen" : "Mines"}: ${placed} / ${total}`,
    overLimit: placed > total,
  };
}

/**
 * A duplicate-piece warning: the entry at `cell` clashes with the one already at `at`.
 * `description` names the rule the exporter attributes the clash to.
 */
export function conflictText(
  item: string,
  cell: CellId,
  at: CellId,
  language: string,
  description?: string,
): string {
  const reason = description ? ` (${description})` : "";
  return language === "nl"
    ? `${cell}: ${item} botst met dezelfde waarde op ${at}${reason}.`
    : `${cell}: ${item} conflicts with the one at ${at}${reason}.`;
}

const BALLOON_COLOURS = ["#e74c3c", "#f39c12", "#f1c40f", "#2ecc71", "#3498db", "#9b59b6", "#e84393"];

/** Let a handful of balloons float up over the page; skipped when the user prefers less motion. */
export function celebrate(count = 18): void {
  if (typeof window === "undefined" || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
  document.querySelector(".balloons")?.remove();
  const layer = el("div", { className: "balloons" });
  layer.setAttribute("aria-hidden", "true");
  let longest = 0;
  for (let i = 0; i < count; i++) {
    const balloon = el("span", { className: "balloon" });
    const duration = 4 + Math.random() * 3;
    const delay = Math.random() * 1.5;
    longest = Math.max(longest, duration + delay);
    balloon.style.left = `${Math.random() * 92}%`;
    balloon.style.setProperty("--colour", BALLOON_COLOURS[i % BALLOON_COLOURS.length]);
    balloon.style.setProperty("--sway", `${Math.round(Math.random() * 60 - 30)}px`);
    balloon.style.animationDuration = `${duration}s`;
    balloon.style.animationDelay = `${delay}s`;
    balloon.style.transform = `scale(${0.7 + Math.random() * 0.6})`;
    layer.append(balloon);
  }
  document.body.append(layer);
  window.setTimeout(() => layer.remove(), longest * 1000 + 200);
}

const GREETINGS = [
  "Congratulations!",
  "Gefeliciteerd!",
  "Félicitations !",
  "Glückwunsch!",
  "¡Felicidades!",
  "Congratulazioni!",
  "Parabéns!",
  "おめでとう！",
];
const GREETING_KEY = "hrp:greeting";

/** The next greeting in the rotation; localStorage keeps its place across a page load. */
function nextGreeting(): string {
  let position = 0;
  try {
    const saved = Number(globalThis.localStorage?.getItem(GREETING_KEY));
    if (Number.isInteger(saved) && saved >= 0) position = saved % GREETINGS.length;
    globalThis.localStorage?.setItem(GREETING_KEY, String((position + 1) % GREETINGS.length));
  } catch {
    // Private mode can refuse storage; the first greeting still works.
  }
  return GREETINGS[position];
}

export class PuzzleView {
  private stopViewport: (() => void) | undefined;
  private history: History;
  private working: State | null = null;
  private tool: string;
  private cursor: CellId | null = null;
  private selectedNode: CellId | null = null;
  private segmentTargets = new Map<string, SVGElement>();
  private linkNodes = new Set<CellId>();
  private assignTargets = new Map<string, { rect: SVGRectElement; target: AssignTarget }>();
  private assignChips: SVGGElement | null = null;
  private assignTrayButtons = new Map<string, HTMLButtonElement>();
  private selectedItem: string | null = null;
  private selectedRoom: string | null = null;
  private boxes = new Map<CellId, Box>();
  private cells = new Map<CellId, SVGRectElement>();
  private tooltip = el("div", { className: "cell-tooltip", hidden: true });
  private cellStatus = el("span", { className: "visually-hidden" });
  private currentTooltip: CellTooltip | null = null;
  private overlay!: SVGGElement;
  private icons = new Map<string, SVGSVGElement>();
  private joinShapes = new Map<string, Map<string, SVGSVGElement>>();
  private paletteButtons = new Map<string, HTMLButtonElement>();
  private mineCount = el("p", { className: "mine-counter" });
  private verdict = el("p", { className: "verdict" });
  private warningShown = false;
  private undoButton = el("button", { type: "button", textContent: "Undo" });
  private redoButton = el("button", { type: "button", textContent: "Redo" });
  private autoBox = el("input", { type: "checkbox" });
  private warningsBox = el("input", { type: "checkbox" });
  private notesMode = false;
  private notesButton = el("button", { type: "button", className: "tool notes-toggle" });
  private clueBoxes: { box: HTMLInputElement; index: number }[] = [];
  private entryButtons = new Map<string, HTMLButtonElement>();
  private placementLabels = new Map<string, HTMLElement>();
  private namePattern: RegExp | null = null;
  private celebrated = false;
  private solvedShown = false;
  private greeting = GREETINGS[0];

  constructor(
    private bundle: Bundle,
    private boardSvg: string,
    private navigation: { previous?: PuzzleNavigationEntry; next?: PuzzleNavigationEntry } = {},
  ) {
    this.history = new History(load(bundle));
    // A puzzle saved in a solved state opens quietly; Clear lets it celebrate again.
    this.celebrated = bundle.playable && check(bundle, this.state).status === "solved";
    this.tool = bundle.palette?.[0]?.id ?? CROSS;
    const names = [...new Set(bundle.textNames ?? [])].filter(Boolean).sort((a, b) => b.length - a.length);
    if (names.length) {
      const alternatives = names.map((name) => name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|");
      this.namePattern = new RegExp(`(?<![\\p{L}\\p{N}_])(?:${alternatives})(?![\\p{L}\\p{N}_])`, "gu");
    }
    this.verdict.setAttribute("aria-live", "polite");
    this.mineCount.setAttribute("aria-live", "polite");
  }

  private get state(): State {
    return this.working ?? this.history.current;
  }

  destroy(): void {
    this.stopViewport?.();
    this.stopViewport = undefined;
  }

  render(root: HTMLElement): void {
    const b = this.bundle;
    document.title = `${b.title} · Human reasoning puzzles`;
    const puzzleNavLink = (
      entry: PuzzleNavigationEntry,
      direction: "Previous" | "Next",
      text: string,
    ): HTMLAnchorElement => {
      const link = puzzleLink(entry.id);
      link.textContent = text;
      link.title = entry.title;
      link.setAttribute("aria-label", `${direction} puzzle: ${entry.title}`);
      return link;
    };
    const puzzleNav = el(
      "nav",
      { className: "puzzle-nav" },
      el("a", { href: "#", className: "back", textContent: "← All puzzles" }),
      ...(this.navigation.previous
        ? [puzzleNavLink(this.navigation.previous, "Previous", "← Previous")]
        : []),
      ...(this.navigation.next
        ? [puzzleNavLink(this.navigation.next, "Next", "Next →")]
        : []),
      el("a", {
        href: "https://github.com/operdeck/human-reasoning-puzzles",
        textContent: "GitHub",
        target: "_blank",
        rel: "noreferrer",
        title: "View the source repository on GitHub",
      }),
    );
    puzzleNav.setAttribute("aria-label", "Puzzle navigation");
    const header = el(
      "header",
      { className: "puzzle-header" },
      puzzleNav,
      el(
        "div",
        { className: "puzzle-title" },
        ...(b.section ? [el("p", { className: "meta puzzle-section", textContent: b.section })] : []),
        el("h1", { textContent: b.number ? `${b.number}. ${b.title}` : b.title }),
        ...(b.grade
          ? [el("p", {
              className: "puzzle-grade",
              textContent: `Difficulty: ${gradeLabel(b.grade)}`,
              title: GRADES.find((entry) => entry.grade === b.grade)?.meaning ?? "",
            })]
          : []),
        ...(b.deductive === false
          ? [el("p", {
              className: "meta",
              textContent: "beyond deduction: only this solver's What if trials close it",
            })]
          : []),
      ),
    );
    const assists = el("div", { className: "assist-controls" });
    if (b.playable) {
      this.autoBox.checked = this.state.auto;
      this.autoBox.addEventListener("change", () =>
        this.commit({ ...this.state, auto: this.autoBox.checked }, true),
      );
      assists.append(el("label", { className: "auto" }, this.autoBox, " Auto-mark"));
      this.warningsBox.checked = this.state.warnings;
      this.warningsBox.addEventListener("change", () =>
        this.commit({ ...this.state, warnings: this.warningsBox.checked }, true),
      );
      assists.append(el("label", { className: "auto" }, this.warningsBox,
        b.language === "nl" ? " Waarschuwingen" : " Warnings"));
    }
    if (assists.childElementCount > 0) header.append(assists);

    const board = el("div", { className: "board", tabIndex: 0 });
    board.setAttribute("role", "application");
    board.setAttribute("aria-label", b.assign
      ? "Room assignment board; choose a person and a room"
      : b.links
        ? "Puzzle connections; tab or arrow keys select, space cycles, number keys set a count"
        : "Puzzle board; arrow keys move, space places");
    board.innerHTML = this.boardSvg;
    if (b.cellDetails || b.detailTargets?.length) {
      this.tooltip.id = `cell-tooltip-${++nextTooltipId}`;
      this.tooltip.setAttribute("role", "tooltip");
      this.cellStatus.setAttribute("role", "status");
      board.setAttribute("aria-describedby", this.tooltip.id);
      board.append(this.tooltip, this.cellStatus);
    }
    const play = el("section", { className: "play" }, board);
    if (b.assign) {
      if (b.assign.instructions) play.append(el("p", { className: "note" }, b.assign.instructions));
      play.append(this.assignTray(), this.controls(), this.verdict);
    } else if (b.links?.instructions) {
      play.append(el("p", { className: "note" }, b.links.instructions));
      play.append(this.paletteBar(), this.mineCount, this.controls(), this.verdict);
    } else if (b.playable && b.clueEntries) {
      // Figure cards select figures, so only the cross joins the controls.
      const controls = this.controls();
      controls.prepend(this.paletteBar());
      play.append(controls, this.verdict);
    } else if (b.playable) {
      play.append(this.paletteBar(), this.mineCount, this.controls(), this.verdict);
    } else {
      play.append(el("p", { className: "note", textContent: b.unsupported ?? "Not playable yet." }));
    }

    const intro = b.intro?.length
      ? el("div", { className: "puzzle-intro" }, ...b.intro.map((paragraph) =>
        el("p", {}, this.prose(paragraph))))
      : null;
    root.replaceChildren(
      header,
      ...(intro ? [intro] : []),
      el("div", { className: `layout${b.clueEntries ? " with-clue-entries" : ""}` }, play, this.panel()),
      el("footer", {}, ...footerParagraphs(this.bundle.license, this.bundle.family)),
    );
    this.setUpBoard(board);
    this.redraw();
  }

  // --- panel: clues, rules and details ------------------------------------

  private heading(key: string, fallback: string): string {
    return this.bundle.headings?.[key] ?? fallback;
  }

  private prose(text: string): DocumentFragment {
    const fragment = document.createDocumentFragment();
    let start = 0;
    if (this.namePattern) {
      for (const match of text.matchAll(this.namePattern)) {
        fragment.append(text.slice(start, match.index), el("strong", { textContent: match[0] }));
        start = match.index + match[0].length;
      }
    }
    fragment.append(text.slice(start));
    return fragment;
  }

  private panel(): HTMLElement {
    const b = this.bundle;
    const sections: [string, string, HTMLElement][] = [];
    if (b.clueEntries || b.clues.length > 0 || b.question) {
      const list = el("ol", { className: "clues" });
      let section: HTMLElement;
      if (b.clueEntries) {
        section = this.figureEntries(b.clueEntries);
      } else {
        b.clues.forEach((clue, index) => {
          const box = this.clueBox();
          box.addEventListener("change", () => this.commit(toggleClue(this.state, index)));
          this.clueBoxes.push({ box, index });
          list.append(el("li", {}, el("label", {}, el("span", {}, this.prose(clue)), box)));
        });
        section = el("div", {}, list);
      }
      if (b.question) {
        section.append(
          el(
            "div",
            { className: "question" },
            el("strong", { textContent: this.heading("question", "Question") }),
            el("p", {}, this.prose(b.question)),
          ),
        );
      }
      sections.push(["clues", this.heading(b.clueEntries ? "figure_clues" : "clues", "Clues"), section]);
    }
    const rules = el("div", {}, el("ul", {}, ...b.rules.map((rule) => el("li", {}, this.prose(rule)))));
    const figures = !b.clueEntries && b.family === "murdoku" ? (b.palette ?? []) : [];
    if (figures.length > 0) rules.append(this.namedList(this.heading("figures", "The figures"),
      figures.map((item) => ({ name: item.label, text: item.description ?? "", svg: item.svg }))));
    if (!b.combineExtras) {
      if (b.attributes?.length) rules.append(this.namedList(this.heading("attributes", "Attributes"), b.attributes));
      if (b.roles?.length) rules.append(this.namedList(this.heading("roles", "Roles"), b.roles));
    }
    sections.push(["rules", this.heading("rules_title", "Rules"), rules]);
    const extras = [...(b.attributes ?? []), ...(b.roles ?? []), ...b.key, ...(b.objects ?? [])];
    if (b.combineExtras) {
      if (extras.length) sections.push(["extras", this.heading("extras", "Case details"), this.namedList(null, extras)]);
    } else {
      if (b.objects?.length) {
        sections.push(["objects", this.heading("objects", "Objects"), this.namedList(null, b.objects)]);
      }
      if (b.key.length > 0) {
        sections.push(["key", this.heading("key", "Key"), this.namedList(null, b.key)]);
      }
    }

    const dutch = b.language === "nl";
    sections.push([
      "solution",
      this.heading("solution_steps", dutch ? "Oplossingsstappen" : "Solution steps"),
      this.solutionSteps(),
    ]);

    const tabs = el("div", { className: "tabs" });
    tabs.setAttribute("role", "tablist");
    // The solution steps are always a tab of their own, so they never show unasked.
    const aside = el("aside", { className: "panel with-details" }, tabs);
    const select = (name: string) => {
      for (const node of aside.querySelectorAll<HTMLElement>("[data-tab]")) {
        node.classList.toggle("active", node.dataset.tab === name);
        if (node instanceof HTMLButtonElement) {
          node.setAttribute("aria-selected", String(node.dataset.tab === name));
          node.tabIndex = node.dataset.tab === name ? 0 : -1;
        }
      }
    };
    for (const [name, title, body] of sections) {
      const tab = el("button", { type: "button", textContent: title });
      tab.dataset.tab = name;
      tab.id = `tab-${name}`;
      tab.setAttribute("role", "tab");
      tab.setAttribute("aria-controls", `section-${name}`);
      tab.addEventListener("click", () => select(name));
      tab.addEventListener("keydown", (event) => {
        const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
        if (!keys.includes(event.key)) return;
        event.preventDefault();
        const index = sections.findIndex(([key]) => key === name);
        const next = event.key === "Home" ? 0 : event.key === "End" ? sections.length - 1
          : (index + (event.key === "ArrowRight" ? 1 : sections.length - 1)) % sections.length;
        select(sections[next][0]);
        tabs.querySelector<HTMLButtonElement>(`[data-tab="${sections[next][0]}"]`)?.focus();
      });
      tabs.append(tab);
      const section = el("section", { className: "panel-section" }, el("h2", { textContent: title }), body);
      section.dataset.tab = name;
      section.id = `section-${name}`;
      section.setAttribute("role", "tabpanel");
      section.setAttribute("aria-labelledby", tab.id);
      aside.append(section);
    }
    select(sections[0][0]);
    return aside;
  }

  /** The worked solution, read-only, behind a spoiler warning. */
  private solutionSteps(): HTMLElement {
    const b = this.bundle;
    const dutch = b.language === "nl";
    const steps = b.solutionSteps;
    const body = el("div", { className: "solution-steps" });
    if (!steps?.paragraphs.length) {
      body.append(el("p", {
        className: "note",
        textContent: this.heading("steps_unavailable", dutch
          ? "Voor deze puzzel zijn geen oplossingsstappen beschikbaar."
          : "No solution steps are available for this puzzle."),
      }));
      return body;
    }
    body.append(el("p", {
      className: "spoiler",
      textContent: this.heading("spoiler", dutch
        ? "Spoiler: de stappen hieronder verklappen de oplossing."
        : "Spoiler: the steps below reveal the solution."),
    }));
    if (!steps.complete) {
      body.append(el("p", {
        className: "note",
        textContent: this.heading("steps_incomplete", dutch
          ? "Deze stappen leiden niet tot de hele oplossing; de rest wordt hier niet uitgelegd."
          : "These steps do not reach the whole solution; the rest is not explained here."),
      }));
    }
    body.append(el("ol", {}, ...steps.paragraphs.map((paragraph) => el("li", {}, emphasis(paragraph)))));
    return body;
  }

  private clueBox(): HTMLInputElement {
    const title = this.bundle.language === "nl" ? "Aanwijzing afvinken" : "Mark this clue as used";
    return el("input", { type: "checkbox", title });
  }

  private entryClues(entries: ClueEntry[]): HTMLElement {
    const list = el("ul", { className: "clues entry-clues" });
    for (const entry of entries) list.append(el("li", {}, this.prose(entry.text)));
    return list;
  }

  private figureEntries(entries: ClueEntry[]): HTMLElement {
    const section = el("div", { className: "figure-entries" });
    for (const item of this.bundle.palette ?? []) {
      const portrait = el("span", { className: item.svg ? "entry-portrait" : "entry-mark" });
      portrait.setAttribute("aria-hidden", "true");
      if (item.svg) portrait.innerHTML = item.svg;
      portrait.append(this.usedCross());
      const status = el("span", { className: "placement-status" });
      this.placementLabels.set(item.id, status);
      const heading = el("span", { className: "entry-label" },
        el("strong", { textContent: item.label }), ...(!item.svg ? [portrait] : []));
      const name = el("span", { className: "entry-name" },
        heading, status);
      const select = el("button", { type: "button", className: "entry-select" },
        ...(item.svg ? [portrait] : []), name);
      select.setAttribute("aria-pressed", String(this.tool === item.id));
      select.addEventListener("click", () => this.selectTool(item.id));
      this.entryButtons.set(item.id, select);
      const card = el("article", { className: "figure-entry" }, select);
      if (item.description) card.append(el("p", { className: "entry-description" }, this.prose(item.description)));
      const clues = entries.filter((entry) => entry.item === item.id);
      if (clues.length) card.append(this.entryClues(clues));
      section.append(card);
    }
    const other = entries.filter((entry) => !entry.item);
    if (other.length) section.append(
      el("h3", { textContent: this.heading("other_clues", "Other clues") }),
      this.entryClues(other),
    );
    return section;
  }

  private namedList(title: string | null, items: Named[]): HTMLElement {
    const list = el("dl", {});
    for (const { name, text, svg } of items) {
      const term = el("dt", {});
      if (svg) {
        const icon = el("span", { className: "icon" });
        icon.innerHTML = svg;
        term.append(icon);
      }
      term.append(name);
      if (text) list.append(term, el("dd", {}, this.prose(text)));
      else list.append(term);
    }
    return title ? el("div", {}, el("h3", { textContent: title }), list) : list;
  }

  // --- palette and controls ------------------------------------------------

  private paletteBar(): HTMLElement {
    const bar = el("div", { className: "palette" });
    bar.setAttribute("role", "radiogroup");
    bar.setAttribute("aria-label", "Palette");
    // Rectangles pick tiles up from the numbered cells themselves, so a palette
    // of "6 at r1c3" entries would only repeat the board.
    const figures = this.bundle.clueEntries || this.bundle.family === "rectangles"
      ? []
      : this.bundle.palette ?? [];
    const items: (PaletteItem | null)[] = [...figures, null];
    for (const item of items) {
      const id = item?.id ?? CROSS;
      const button = el("button", { type: "button", className: "tool" });
      button.setAttribute("role", "radio");
      if (item) {
        const swatch = el("span", { className: "swatch" });
        if (item.svg) swatch.innerHTML = item.svg;
        else swatch.textContent = item.symbol;
        button.append(swatch);
        if (item.svg || item.label !== item.symbol) button.append(el("span", { textContent: item.label }));
        button.title = item.description ? `${item.label}: ${item.description}` : item.label;
        swatch.append(this.usedCross());
      } else {
        const links = this.bundle.links;
        button.append(el("span", { className: "swatch cross", textContent: "✕" }),
          el("span", { textContent: links ? (this.bundle.language === "nl" ? "Wissen" : "Erase") : "Cross" }));
        button.title = links ? "Erase connection (also 0, Delete or right-click)"
          : "Cross tool (also right-click or long-press)";
      }
      button.dataset.baseTitle = button.title;
      button.addEventListener("click", () => this.selectTool(id));
      this.paletteButtons.set(id, button);
      bar.append(button);
    }
    if (this.bundle.notes) {
      this.notesButton.append(el("span", { className: "swatch", textContent: "✎" }), el("span", { textContent: "Notes" }));
      this.notesButton.title = "Pencil marks: digits go in as small notes (key N)";
      this.notesButton.addEventListener("click", () => this.setNotesMode(!this.notesMode));
      this.setNotesMode(false);
      bar.append(this.notesButton);
    }
    return bar;
  }

  /**
   * The grey cross over a palette button whose item is already on the board.
   * `preserveAspectRatio="none"` keeps the two lines corner to corner whatever
   * the button's width, so it reads like the auto-mark on a cell.
   */
  private usedCross(): SVGElement {
    const svg = svgEl("svg", {
      class: "used-cross",
      viewBox: "0 0 100 100",
      preserveAspectRatio: "none",
      "aria-hidden": "true",
    });
    const pad = 18;
    svg.append(
      svgEl("line", { x1: pad, y1: pad, x2: 100 - pad, y2: 100 - pad }),
      svgEl("line", { x1: 100 - pad, y1: pad, x2: pad, y2: 100 - pad }),
    );
    return svg;
  }

  private selectTool(id: string): void {
    this.tool = id;
    for (const [key, button] of this.paletteButtons) button.setAttribute("aria-checked", String(key === id));
    for (const [key, button] of this.entryButtons) {
      button.setAttribute("aria-pressed", String(key === id));
      button.closest(".figure-entry")?.classList.toggle("selected", key === id);
    }
  }

  private setNotesMode(on: boolean): void {
    this.notesMode = on;
    this.notesButton.setAttribute("aria-pressed", String(on));
  }

  private controls(): HTMLElement {
    this.undoButton.addEventListener("click", () => this.undo());
    this.redoButton.addEventListener("click", () => this.redo());
    const clear = el("button", { type: "button", textContent: "Clear" });
    clear.addEventListener("click", () => this.clearBoard());
    const checkButton = el("button", { type: "button", textContent: "Check", className: "primary" });
    checkButton.addEventListener("click", () => this.showVerdict());
    return el("div", { className: "controls" }, this.undoButton, this.redoButton, clear, checkButton);
  }

  private clearBoard(): void {
    this.selectedNode = null;
    this.selectedItem = null;
    this.selectedRoom = null;
    this.celebrated = false;
    this.solvedShown = false;
    this.commit({ ...emptyState(this.bundle), auto: this.state.auto, warnings: this.state.warnings });
    this.clearVerdict();
  }

  private showVerdict(): void {
    this.warningShown = false;
    const verdict = check(this.bundle, this.state);
    if (verdict.status === "solved" && this.bundle.playable) {
      this.showSolved();
      return;
    }
    this.verdict.className = `verdict ${verdict.status}`;
    const missingItem = this.bundle.totals?.mine === undefined
      ? undefined
      : {
          singular: this.bundle.language === "nl" ? "mijn" : "mine",
          plural: this.bundle.language === "nl" ? "mijnen" : "mines",
        };
    this.verdict.replaceChildren(this.prose(verdictText(
      verdict, this.bundle.language, this.bundle.reveal, missingItem,
    )));
  }

  /** One solved message for the automatic last move and the Check button alike. */
  private showSolved(): void {
    if (!this.solvedShown) {
      this.solvedShown = true;
      this.greeting = nextGreeting();
    }
    if (!this.celebrated) {
      this.celebrated = true;
      celebrate();
      // One anonymous completion per browser, so the views-vs-solves ratio means something.
      trackEvent(`puzzle-solved/${this.bundle.id}`, { once: true });
    }
    const next = this.navigation.next;
    const link = next ? puzzleLink(next.id) : el("a", { href: "#" });
    link.textContent = next
      ? this.bundle.language === "nl" ? "Volgende puzzel" : "Next puzzle"
      : this.bundle.language === "nl" ? "Alle puzzels" : "All puzzles";
    if (next) link.title = next.title;
    this.verdict.className = "verdict solved";
    this.verdict.replaceChildren(
      el("span", { className: "greeting", textContent: this.greeting }),
      this.prose(verdictText({ status: "solved" }, this.bundle.language, this.bundle.reveal)),
      el("span", { className: "verdict-next" }, link),
    );
    this.scrollVerdictIntoView();
  }

  /** On a phone the verdict sits below the board; bring it back when the move hid it. */
  private scrollVerdictIntoView(): void {
    if (typeof window === "undefined") return;
    const rect = this.verdict.getBoundingClientRect();
    const viewport = window.innerHeight || document.documentElement.clientHeight;
    if (rect.top >= 0 && rect.bottom <= viewport) return;
    this.verdict.scrollIntoView?.({ block: "nearest" });
  }

  // --- state changes -------------------------------------------------------

  private commit(next: State, preferenceOnly = false): void {
    this.working = null;
    if (this.history.push(next)) this.changed(preferenceOnly);
    else this.redraw();
  }

  private undo(): void {
    if (this.history.undo()) this.changed();
  }

  private redo(): void {
    if (this.history.redo()) this.changed();
  }

  private changed(preferenceOnly = false): void {
    save(this.bundle, this.history.current);
    if (!preferenceOnly || (this.warningShown && !this.state.warnings)) {
      if (this.bundle.playable && check(this.bundle, this.state).status === "solved") {
        // The last move announces itself; a solved board that was merely reopened stays quiet.
        if (!this.celebrated) this.showSolved();
      } else {
        this.clearVerdict();
      }
    }
    this.redraw();
  }

  private clearVerdict(): void {
    this.warningShown = false;
    this.solvedShown = false;
    this.verdict.textContent = "";
    this.verdict.className = "verdict";
  }

  private showWarning(message: string): void {
    this.warningShown = true;
    this.solvedShown = false;
    this.verdict.className = "verdict wrong";
    this.verdict.textContent = message;
  }

  // --- assignment puzzles -------------------------------------------------

  private assignTray(): HTMLElement {
    const bar = el("div", { className: "palette assign-tray" });
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", this.bundle.language === "nl" ? "Personen" : "People");
    for (const item of this.bundle.assign?.items ?? []) {
      const button = el("button", { type: "button", className: "tool assign-item" });
      button.dataset.item = item.id;
      button.setAttribute("aria-pressed", "false");
      const swatch = el("span", { className: "swatch", textContent: item.symbol ?? item.label.slice(0, 2) });
      button.append(swatch, el("span", { textContent: item.label }));
      button.title = item.label;
      button.addEventListener("click", () => {
        if (this.selectedRoom) this.editAssign(item.id, this.selectedRoom);
        else {
          this.selectedItem = this.selectedItem === item.id ? null : item.id;
          this.redraw();
        }
      });
      this.assignTrayButtons.set(item.id, button);
      bar.append(button);
    }
    return bar;
  }

  private setUpAssign(svg: SVGSVGElement): void {
    const assign = this.bundle.assign;
    if (!assign) return;
    const targets = svgEl("g", { class: "assign-targets" });
    const slotBacks = svgEl("g", { class: "assign-slot-backs", "pointer-events": "none" });
    const chips = svgEl("g", { class: "assign-chips", "pointer-events": "none" }) as SVGGElement;
    for (const target of assign.targets) {
      const [x, y, width, height] = target.box;
      const rect = svgEl("rect", {
        class: "assign-target", x, y, width, height, fill: "transparent",
        tabindex: 0, role: "button",
      }) as SVGRectElement;
      rect.dataset.room = target.id;
      this.assignTargets.set(target.id, { rect, target });
      targets.append(rect);
      for (const [slotX, slotY, size] of target.slots ?? []) {
        slotBacks.append(svgEl("rect", {
          class: "assign-slot", x: slotX, y: slotY, width: size, height: size,
          rx: size * 0.2,
        }));
      }
    }
    svg.append(targets, slotBacks, chips);
    this.assignChips = chips;
  }

  private listenAssign(board: HTMLElement, svg: SVGSVGElement): void {
    const roomOf = (node: EventTarget | null) =>
      node instanceof Element ? node.closest("[data-room]")?.getAttribute("data-room") ?? null : null;
    let timer: number | null = null;
    let longPress = false;
    const endPress = () => {
      if (timer !== null) window.clearTimeout(timer);
      timer = null;
    };
    svg.addEventListener("click", (event) => {
      if (longPress) {
        longPress = false;
        return;
      }
      const room = roomOf(event.target);
      if (!room) return;
      if (this.selectedItem) this.editAssign(this.selectedItem, room);
      else {
        this.selectedRoom = this.selectedRoom === room ? null : room;
        this.redraw();
      }
    });
    svg.addEventListener("contextmenu", (event) => {
      const room = roomOf(event.target);
      if (!room) return;
      event.preventDefault();
      this.unassignRoom(room);
    });
    svg.addEventListener("pointerdown", (event) => {
      const room = roomOf(event.target);
      if (!room || event.pointerType === "mouse") return;
      endPress();
      longPress = false;
      timer = window.setTimeout(() => {
        timer = null;
        longPress = true;
        this.unassignRoom(room);
        navigator.vibrate?.(15);
      }, LONG_PRESS_MS);
    });
    for (const event of ["pointerup", "pointercancel", "pointerleave"]) {
      svg.addEventListener(event, endPress);
    }
    for (const [room, { rect }] of this.assignTargets) {
      rect.addEventListener("focus", () => {
        this.selectedRoom = room;
        this.redraw();
      });
    }
    board.addEventListener("keydown", (event) => this.assignKey(event));
    svg.style.touchAction = "none";
  }

  private editAssign(person: string, room: string): void {
    const assign = this.bundle.assign;
    const target = assign?.targets.find((candidate) => candidate.id === room);
    if (!assign || !target) return;
    this.selectedItem = null;
    this.selectedRoom = null;
    const next = assignPerson(this.bundle, this.state, person, room);
    this.commit(next);
    const conflict = capacityConflict(this.bundle, next, room);
    if (conflict) {
      const nl = this.bundle.language === "nl";
      this.showWarning(nl
        ? `${target.label} bevat ${conflict.count} mensen; de capaciteit is ${conflict.capacity}.`
        : `${target.label} holds ${conflict.count} people; its capacity is ${conflict.capacity}.`);
    }
  }

  private unassignRoom(room: string): void {
    const occupants = roomOccupants(this.bundle, this.state, room);
    const person = this.selectedItem && this.state.placed[this.selectedItem] === room
      ? this.selectedItem
      : occupants[occupants.length - 1];
    if (!person) return;
    this.selectedItem = null;
    this.selectedRoom = null;
    this.commit(assignPerson(this.bundle, this.state, person, room));
  }

  private assignKey(event: KeyboardEvent): void {
    const assign = this.bundle.assign;
    if (!assign) return;
    const mod = event.ctrlKey || event.metaKey;
    if (mod && event.key.toLowerCase() === "z") {
      event.shiftKey ? this.redo() : this.undo();
    } else if (mod && event.key.toLowerCase() === "y") {
      this.redo();
    } else if (event.key.startsWith("Arrow")) {
      const current = assign.targets.findIndex((target) => target.id === this.selectedRoom);
      const step = event.key === "ArrowLeft" || event.key === "ArrowUp" ? -1 : 1;
      const next = current < 0 ? 0 : (current + step + assign.targets.length) % assign.targets.length;
      this.selectedRoom = assign.targets[next]?.id ?? null;
      this.redraw();
    } else if (/^[1-9]$/.test(event.key)) {
      const item = assign.items[Number(event.key) - 1];
      if (item) {
        if (this.selectedRoom) this.editAssign(item.id, this.selectedRoom);
        else {
          this.selectedItem = item.id;
          this.redraw();
        }
      }
    } else if ((event.key === " " || event.key === "Enter") && this.selectedItem && this.selectedRoom) {
      this.editAssign(this.selectedItem, this.selectedRoom);
    } else if ((event.key === "Delete" || event.key === "Backspace") && this.selectedRoom) {
      this.unassignRoom(this.selectedRoom);
    } else if (event.key === "Escape") {
      this.selectedItem = null;
      this.selectedRoom = null;
      this.redraw();
    } else {
      return;
    }
    event.preventDefault();
  }

  // --- board ---------------------------------------------------------------

  private setUpBoard(board: HTMLElement): void {
    const svg = board.querySelector("svg");
    if (!svg) return;
    svg.removeAttribute("width");
    svg.removeAttribute("height");
    const compact = svg.getAttribute("data-compact-view-box");
    const full = svg.getAttribute("viewBox");
    if (compact && full) {
      const media = window.matchMedia("(max-width: 760px)");
      const update = () => {
        svg.setAttribute("viewBox", media.matches ? compact : full);
        board.classList.toggle("compact-board", media.matches);
      };
      update();
      media.addEventListener("change", update);
      this.stopViewport = () => media.removeEventListener("change", update);
    }
    for (const rect of svg.querySelectorAll<SVGRectElement>("rect.cell")) {
      const box = {
        x: Number(rect.getAttribute("x")),
        y: Number(rect.getAttribute("y")),
        w: Number(rect.getAttribute("width")),
        h: Number(rect.getAttribute("height")),
      };
      this.boxes.set(rect.id, box);
      this.cells.set(rect.id, rect);
      rect.setAttribute("aria-label", rect.id);
      const given = this.bundle.givens?.[rect.id];
      const colour = given === undefined
        ? undefined
        : this.bundle.palette?.find((item) => item.id === given)?.colour;
      if (colour) {
        rect.setAttribute("fill", colour);
        rect.setAttribute("fill-opacity", "1");
      } else if (given !== undefined) {
        // The puzzle draws a given itself, so shade its cell with a translucent
        // wash (CSS) instead of an opaque fill that would hide the drawing.
        rect.classList.add("given");
      }
    }
    this.overlay = svgEl("g", { class: "overlay", "pointer-events": "none" }) as SVGGElement;
    const cells = svg.querySelector("g.cells");
    svg.insertBefore(this.overlay, cells);
    if (this.bundle.links) {
      const targets = svgEl("g", { class: "segment-targets" });
      for (const segment of this.bundle.links.segments) {
        const [x1, y1, x2, y2] = segment.target;
        const target = svgEl("rect", {
          x: Math.min(x1, x2) - (x1 === x2 ? segment.hitWidth / 2 : 0),
          y: Math.min(y1, y2) - (y1 === y2 ? segment.hitWidth / 2 : 0),
          width: Math.abs(x2 - x1) || segment.hitWidth,
          height: Math.abs(y2 - y1) || segment.hitWidth,
          fill: "transparent", "pointer-events": "all",
          "data-segment": segment.id, tabindex: 0, role: "button",
        });
        this.segmentTargets.set(segment.id, target);
        targets.append(target);
      }
      svg.insertBefore(targets, cells);
      this.linkNodes = new Set(this.bundle.links.nodes.map((node) => node.id));
      for (const [id, rect] of this.cells) {
        // A lattice's clue cells are decoration, not targets: they cover the
        // whole board, so letting them take taps would hide the line targets
        // underneath and only select a cell.
        if (!this.linkNodes.has(id)) {
          rect.setAttribute("pointer-events", "none");
          continue;
        }
        rect.setAttribute("tabindex", "0");
        rect.setAttribute("role", "button");
        const total = this.bundle.links.nodes.find((node) => node.id === id)?.total;
        // Bridges islands carry a total; a lattice family's clue cells do not.
        rect.setAttribute("aria-label", total === undefined ? id : `${id}: ${total}`);
      }
    }
    for (const item of this.bundle.palette ?? []) {
      if (!item.svg) continue;
      const parsed = parseSvg(item.svg);
      if (parsed) this.icons.set(item.id, parsed);
    }
    for (const join of this.bundle.joins ?? []) {
      const shapes = new Map<string, SVGSVGElement>();
      for (const [shape, markup] of Object.entries(join.shapes)) {
        const parsed = parseSvg(markup);
        if (parsed) shapes.set(shape, parsed);
      }
      this.joinShapes.set(join.item, shapes);
    }
    if (this.bundle.assign) {
      this.setUpAssign(svg);
      if (!this.bundle.playable) return;
      this.listenAssign(board, svg);
      return;
    }
    if (!this.bundle.playable) return;
    this.selectTool(this.tool);
    if (this.bundle.links) this.listenLinks(board, svg);
    else this.listen(board, svg);
  }

  private editSegment(id: string, value?: string): void {
    const next = value === undefined ? cycleSegment(this.bundle, this.state, id)
      : setSegment(this.bundle, this.state, id, value);
    const conflict = segmentConflict(this.bundle, next, id);
    this.cursor = id;
    this.selectedNode = null;
    this.commit(next);
    if (conflict) {
      const nl = this.bundle.language === "nl";
      if (conflict.kind === "crossing") {
        this.showWarning(nl
          ? `${id}: deze verbinding kruist ${conflict.at}.`
          : `${id}: this connection crosses ${conflict.at}.`);
      } else {
        const links = this.bundle.links!;
        const allowed = links.nodes.find((node) => node.id === conflict.at)?.total ?? 0;
        const count = links.segments
          .filter((segment) => segment.endpoints.includes(conflict.at))
          .reduce((sum, segment) => sum + Number(next.placed[segment.id] ?? 0), 0);
        this.showWarning(nl
          ? `${id}: eiland ${conflict.at} komt zo op ${count} verbindingen; het laat er ${allowed} toe.`
          : `${id}: island ${conflict.at} would have ${count} connections; it allows ${allowed}.`);
      }
    } else if (next.placed[id]) {
      const message = clueConflict(this.bundle, next, id);
      if (message) this.showWarning(message);
    }
  }

  private selectNode(id: CellId): void {
    const segment = this.bundle.links!.segments.find((edge) =>
      edge.endpoints.includes(id) && edge.endpoints.includes(this.selectedNode ?? ""));
    if (this.selectedNode && this.selectedNode !== id && segment) {
      this.editSegment(segment.id, this.tool === CROSS ? "0" : this.tool);
    } else {
      this.selectedNode = this.selectedNode === id ? null : id;
      this.cursor = id;
      this.redraw();
    }
  }

  private listenLinks(board: HTMLElement, svg: SVGSVGElement): void {
    const segmentTarget = (target: EventTarget | null) =>
      target instanceof Element ? target.closest("[data-segment]")?.getAttribute("data-segment") : null;
    svg.addEventListener("click", (event) => {
      const segment = segmentTarget(event.target);
      if (segment) this.editSegment(segment, this.tool === CROSS ? "0" : undefined);
      else {
        const node = this.cellForTarget(event.target);
        if (node) this.selectNode(node);
      }
    });
    svg.addEventListener("contextmenu", (event) => {
      const segment = segmentTarget(event.target);
      if (segment) this.editSegment(segment, "0");
      event.preventDefault();
    });
    svg.addEventListener("focusin", (event) => {
      this.cursor = segmentTarget(event.target) ?? this.cellForTarget(event.target);
      this.redraw();
    });
    board.addEventListener("keydown", (event) => {
      const mod = event.ctrlKey || event.metaKey;
      if (mod && event.key.toLowerCase() === "z") {
        event.shiftKey ? this.redo() : this.undo();
      } else if (mod && event.key.toLowerCase() === "y") {
        this.redo();
      } else if (event.key === "Escape") {
        this.selectedNode = null;
        this.redraw();
      } else if (event.key.startsWith("Arrow")) {
        const ids = [...this.segmentTargets.keys()];
        const direction = ["ArrowLeft", "ArrowUp"].includes(event.key) ? -1 : 1;
        const index = ids.indexOf(this.cursor ?? "");
        const next = index < 0 ? (direction > 0 ? 0 : ids.length - 1)
          : (index + direction + ids.length) % ids.length;
        const id = ids[next];
        this.segmentTargets.get(id)?.focus();
      } else if (this.cursor && (event.key === "Enter" || event.key === " ")) {
        if (this.segmentTargets.has(this.cursor)) this.editSegment(this.cursor);
        else if (this.cells.has(this.cursor)) this.selectNode(this.cursor);
      } else if (this.cursor && this.segmentTargets.has(this.cursor)
        && (this.bundle.links!.segments.find((segment) => segment.id === this.cursor)!.values.includes(event.key)
          || ["Delete", "Backspace"].includes(event.key))) {
        this.editSegment(this.cursor, ["Delete", "Backspace"].includes(event.key) ? "0" : event.key);
      } else if (!mod && this.paletteButtons.has(event.key)) {
        this.selectTool(event.key);
      } else {
        return;
      }
      event.preventDefault();
    });
  }

  private cellForTarget(target: EventTarget | null): CellId | null {
    return target instanceof SVGRectElement && target.classList.contains("cell") && this.boxes.has(target.id)
      ? target.id
      : null;
  }

  private cellAt(x: number, y: number): CellId | null {
    return this.cellForTarget(document.elementFromPoint(x, y));
  }

  private cellLines(cell: CellId, occupants = occupied(this.bundle, this.state)): string[] {
    const details = this.bundle.cellDetails?.[cell];
    if (!details) return [];
    const lines = [`${this.heading("cell", "Cell")}: ${cell}`, ...details];
    const item = occupants[cell];
    if (item) {
      const label = this.bundle.palette?.find((candidate) => candidate.id === item)?.label ?? item;
      lines.push(`${this.heading("cell_figure", "Figure")}: ${label}`);
    }
    return lines;
  }

  private showCellTooltip(cell: CellId, x: number, y: number, keyboard = false): void {
    if (!this.bundle.cellDetails?.[cell]) {
      this.hideCellTooltip();
      return;
    }
    this.currentTooltip = { cell, x, y, keyboard };
    this.refreshCellTooltip();
  }

  private showPointerTooltip(x: number, y: number, cell: CellId | null): void {
    if (this.bundle.detailTargets?.length) {
      const origin = this.cells.get("r1c1")?.getBoundingClientRect();
      if (origin?.width && origin.height) {
        const col = (x - origin.left) / origin.width;
        const row = (y - origin.top) / origin.height;
        const target = this.bundle.detailTargets.find((item) =>
          Math.abs(col - item.x) <= item.radius && Math.abs(row - item.y) <= item.radius);
        if (target) {
          this.currentTooltip = { lines: target.lines, x, y, keyboard: false };
          this.refreshCellTooltip();
          return;
        }
      }
    }
    if (cell) this.showCellTooltip(cell, x, y);
    else this.hideCellTooltip();
  }

  private showKeyboardTooltip(cell: CellId): void {
    const rect = this.cells.get(cell);
    if (!rect) return;
    const box = rect.getBoundingClientRect();
    this.showCellTooltip(cell, box.left + box.width / 2, box.top + box.height / 2, true);
  }

  private refreshCellTooltip(): void {
    if (!this.currentTooltip) return;
    const { x, y, keyboard } = this.currentTooltip;
    const lines = "cell" in this.currentTooltip
      ? this.cellLines(this.currentTooltip.cell) : this.currentTooltip.lines;
    const text = lines.join("\n");
    if (this.tooltip.textContent !== text) this.tooltip.replaceChildren(this.prose(text));
    this.tooltip.hidden = false;
    const pad = 8;
    this.tooltip.style.left = `${Math.max(pad, Math.min(x + 14, window.innerWidth - this.tooltip.offsetWidth - pad))}px`;
    this.tooltip.style.top = `${Math.max(pad, Math.min(y + 18, window.innerHeight - this.tooltip.offsetHeight - pad))}px`;
    const announcement = keyboard ? lines.join("; ") : "";
    if (this.cellStatus.textContent !== announcement) this.cellStatus.textContent = announcement;
  }

  private hideCellTooltip(): void {
    this.currentTooltip = null;
    this.tooltip.hidden = true;
    this.tooltip.textContent = "";
    this.cellStatus.textContent = "";
  }

  private listen(board: HTMLElement, svg: SVGSVGElement): void {
    let press: { cell: CellId; timer: number | null; cross: boolean | null; pointer: number } | null = null;
    const startCross = (cell: CellId) => {
      const value = !this.state.crosses.includes(cell);
      this.working = setCross(this.bundle, this.history.current, cell, value);
      this.redraw();
      return value;
    };
    svg.addEventListener("contextmenu", (event) => event.preventDefault());
    svg.addEventListener("pointerdown", (event) => {
      const cell = this.cellAt(event.clientX, event.clientY);
      if (!cell || press || (event.button !== 0 && event.button !== 2)) return;
      this.hideCellTooltip();
      // Keep the pointer's events even if it leaves the board, so a press always ends.
      try {
        svg.setPointerCapture(event.pointerId);
      } catch {
        // Synthetic or already-released pointers cannot be captured; nothing to keep.
      }
      this.cursor = cell;
      const crossNow = event.button === 2 || (this.tool === CROSS && !this.picksUp(cell));
      press = { cell, timer: null, cross: null, pointer: event.pointerId };
      if (crossNow) {
        press.cross = startCross(cell);
        event.preventDefault();
      } else if (event.pointerType !== "mouse") {
        const current = press;
        current.timer = window.setTimeout(() => {
          current.timer = null;
          current.cross = startCross(current.cell);
          navigator.vibrate?.(15);
        }, LONG_PRESS_MS);
      }
      this.redraw();
    });
    svg.addEventListener("pointermove", (event) => {
      if (press) {
        if (event.pointerId === press.pointer && press.cross !== null) {
          const cell = this.cellAt(event.clientX, event.clientY);
          if (cell && this.working) {
            this.working = setCross(this.bundle, this.working, cell, press.cross);
            this.redraw();
          }
        }
      } else if (event.pointerType !== "touch") {
        this.showPointerTooltip(event.clientX, event.clientY, this.cellForTarget(event.target));
      }
    });
    svg.addEventListener("pointerleave", () => {
      if (!press && !this.currentTooltip?.keyboard) this.hideCellTooltip();
    });
    const finish = (event: PointerEvent, cancelled: boolean) => {
      if (!press || event.pointerId !== press.pointer) return;
      const current = press;
      press = null;
      if (current.timer !== null) window.clearTimeout(current.timer);
      if (current.cross !== null && !cancelled) {
        this.commit(this.working ?? this.history.current);
      } else if (!cancelled) {
        this.apply(current.cell);
      } else {
        // A cancelled press must not leave its preview behind: the board would show
        // one state while the history holds another, and the clue colours would lag
        // a move until the next gesture.
        this.working = null;
        this.redraw();
      }
      if (!cancelled && event.pointerType !== "touch") {
        this.showPointerTooltip(event.clientX, event.clientY, this.cellAt(event.clientX, event.clientY));
      }
    };
    svg.addEventListener("pointerup", (event) => finish(event, false));
    svg.addEventListener("pointercancel", (event) => finish(event, true));
    svg.addEventListener("lostpointercapture", (event) => finish(event, true));
    svg.style.touchAction = "none";

    board.addEventListener("keydown", (event) => this.key(event));
    board.addEventListener("focus", () => {
      if (!press && this.cursor && board.matches(":focus-visible")) this.showKeyboardTooltip(this.cursor);
    });
    board.addEventListener("blur", () => {
      if (this.currentTooltip?.keyboard) this.hideCellTooltip();
    });
  }

  /**
   * Rectangles have no palette list, so a filled cell also selects its tile.
   * This works while the cross tool is active too, since the board is the only
   * way back; other families keep replacing what is already there.
   */
  private picksUp(cell: CellId): boolean {
    if (this.bundle.family !== "rectangles" || this.notesMode) return false;
    const item = occupied(this.bundle, this.state)[cell];
    return Boolean(item) && (this.bundle.palette ?? []).some((entry) => entry.id === item);
  }

  private apply(cell: CellId): void {
    if (this.picksUp(cell)) {
      this.selectTool(occupied(this.bundle, this.state)[cell]);
      return;
    }
    const next = this.tool === CROSS ? setCross(this.bundle, this.state, cell)
      : this.notesMode ? toggleNote(this.bundle, this.state, cell, this.tool)
      : place(this.bundle, this.state, cell, this.tool);
    const entered = next !== this.state && this.tool !== CROSS
      && !this.notesMode && next.placed[cell] === this.tool;
    const conflict = entered
      ? placementConflict(this.bundle, next, cell, this.tool) : null;
    const clue = entered ? clueConflict(this.bundle, next, cell) : null;
    this.commit(next);
    if (clue) {
      this.showWarning(clue);
      return;
    }
    if (conflict) {
      this.showWarning(conflictText(
        this.tool, cell, conflict.cell, this.bundle.language, conflict.description,
      ));
    }
  }

  private key(event: KeyboardEvent): void {
    const [rows, cols] = this.bundle.size;
    const mod = event.ctrlKey || event.metaKey;
    if (mod && event.key.toLowerCase() === "z") {
      event.shiftKey ? this.redo() : this.undo();
    } else if (mod && event.key.toLowerCase() === "y") {
      this.redo();
    } else if (event.key.startsWith("Arrow")) {
      const [r, c] = this.cursor ? parseCell(this.cursor) : [1, 1];
      const [dr, dc] = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[
        event.key
      ] ?? [0, 0];
      const next = this.cursor ? [r + dr, c + dc] : [1, 1];
      this.cursor = cellId(Math.min(rows, Math.max(1, next[0])), Math.min(cols, Math.max(1, next[1])));
      this.redraw();
      this.showKeyboardTooltip(this.cursor);
    } else if ((event.key === " " || event.key === "Enter") && this.cursor) {
      this.apply(this.cursor);
    } else if ((event.key === "Delete" || event.key === "Backspace") && this.cursor) {
      this.commit(clearCell(this.bundle, this.state, this.cursor));
    } else if (event.key.toLowerCase() === "n" && !mod && this.bundle.notes) {
      this.setNotesMode(!this.notesMode);
    } else if (event.key.toLowerCase() === "x" && !mod) {
      if (this.cursor) this.commit(setCross(this.bundle, this.state, this.cursor));
      else this.selectTool(CROSS);
    } else if (!mod && this.paletteButtons.has(event.key)) {
      this.selectTool(event.key);
      if (this.cursor) this.apply(this.cursor);
    } else if (!mod && /^[1-9]$/.test(event.key)) {
      const item = this.bundle.palette?.[Number(event.key) - 1];
      if (item) this.selectTool(item.id);
    } else if (event.key === "Escape" && this.currentTooltip) {
      this.hideCellTooltip();
    } else {
      return;
    }
    event.preventDefault();
  }

  private redrawAssign(): void {
    const state = this.state;
    const assign = this.bundle.assign;
    if (!assign) return;
    this.mineCount.hidden = true;
    this.undoButton.disabled = !this.history.canUndo;
    this.redoButton.disabled = !this.history.canRedo;
    this.autoBox.checked = state.auto;
    this.warningsBox.checked = state.warnings;
    this.clueBoxes.forEach(({ box, index }) => {
      box.checked = state.usedClues.includes(index);
      box.closest("li")?.classList.toggle("used", box.checked);
    });
    for (const [room, { rect, target }] of this.assignTargets) {
      const occupants = roomOccupants(this.bundle, state, room);
      rect.classList.toggle("selected", this.selectedRoom === room);
      const who = occupants
        .map((person) => assign.items.find((item) => item.id === person)?.label ?? person)
        .join(", ");
      rect.setAttribute("aria-label", `${target.label}: ${occupants.length}/${target.capacity}${who ? ` — ${who}` : ""}`);
    }
    for (const [id, button] of this.assignTrayButtons) {
      button.classList.toggle("placed", id in state.placed);
      button.classList.toggle("selected", id === this.selectedItem);
      button.setAttribute("aria-pressed", String(id === this.selectedItem));
    }
    if (!this.assignChips) return;
    const chips: SVGElement[] = [];
    for (const target of assign.targets) {
      const occupants = roomOccupants(this.bundle, state, target.id);
      occupants.forEach((person, index) => chips.push(this.assignChip(target, person, index)));
    }
    this.assignChips.replaceChildren(...chips);
  }

  private assignChip(target: AssignTarget, person: string, index: number): SVGElement {
    const item = this.bundle.assign?.items.find((candidate) => candidate.id === person);
    const slots = target.slots ?? [];
    let x: number;
    let y: number;
    let size: number;
    if (index < slots.length) {
      [x, y, size] = slots[index];
    } else {
      const [bx, by, bw, bh] = target.box;
      size = Math.max(8, Math.min(16, bw * 0.16));
      const extra = index - target.capacity;
      x = bx + bw - size - extra * (size + 2);
      y = by + bh - size - 2;
    }
    const group = svgEl("g", { class: "assign-chip" });
    group.append(svgEl("rect", { x, y, width: size, height: size, rx: size * 0.2 }));
    const text = svgEl("text", {
      x: x + size / 2, y: y + size * 0.7, "font-size": size * 0.5,
    });
    text.textContent = item?.symbol ?? person.slice(0, 2);
    group.append(text);
    const title = svgEl("title");
    title.textContent = item?.label ?? person;
    group.append(title);
    return group;
  }

  private redraw(): void {
    if (this.bundle.assign) {
      this.redrawAssign();
      return;
    }
    const state = this.state;
    const mineCount = mineCounter(this.bundle, state);
    this.mineCount.hidden = mineCount === null;
    this.mineCount.textContent = mineCount?.text ?? "";
    this.mineCount.className = `mine-counter${state.warnings && mineCount?.overLimit ? " wrong" : ""}`;
    this.undoButton.disabled = !this.history.canUndo;
    this.redoButton.disabled = !this.history.canRedo;
    this.autoBox.checked = state.auto;
    this.warningsBox.checked = state.warnings;
    const used = usedItems(this.bundle, state);
    const occupants = occupied(this.bundle, state);
    for (const [id, button] of this.paletteButtons) {
      const crossed = used.has(id);
      const adjacent = state.auto && this.cursor
        ? conflictingRegionColour(this.bundle, occupants, this.cursor, id) : undefined;
      button.hidden = Boolean(this.bundle.pathAdjacency && Object.values(occupants).includes(id));
      button.classList.toggle("used", crossed || Boolean(adjacent));
      button.title = crossed
        ? `${button.dataset.baseTitle ?? ""} — ${this.bundle.language === "nl" ? "al geplaatst" : "already placed"}`
        : adjacent
          ? `${button.dataset.baseTitle ?? ""} — ${this.bundle.language === "nl" ? "aangrenzende kleur" : "used by a neighbouring region"}`
          : button.dataset.baseTitle ?? "";
    }
    for (const [id, button] of this.entryButtons) button.classList.toggle("used", used.has(id));
    this.clueBoxes.forEach(({ box, index }) => {
      box.checked = state.usedClues.includes(index);
      box.closest("li")?.classList.toggle("used", box.checked);
    });
    const placements = Object.entries(occupants);
    for (const [id, label] of this.placementLabels) {
      const cells = placements.filter(([, item]) => item === id).map(([cell]) => cell);
      label.closest(".figure-entry")?.classList.toggle("placed", cells.length > 0);
      label.textContent = cells.length
        ? `✓ ${this.bundle.language === "nl" ? "Geplaatst" : "Placed"}: ${cells.join(", ")}`
        : this.bundle.language === "nl" ? "Nog te plaatsen" : "Not placed yet";
    }
    if (this.bundle.cellDetails || this.bundle.detailTargets?.length) {
      for (const [cell, rect] of this.cells) {
        rect.setAttribute("aria-label", this.cellLines(cell, occupants).join("; ") || cell);
      }
      this.refreshCellTooltip();
    }
    if (!this.overlay) return;
    if (this.bundle.links) {
      this.redrawLinks();
      return;
    }
    const marks = autoMarks(this.bundle, state);
    const parts: SVGElement[] = [];
    if (this.bundle.autoMark?.mark === "light") {
      const lit = state.auto ? new Set([...marks, ...Object.keys(occupied(this.bundle, state))]) : [];
      for (const cell of lit) parts.push(this.light(cell));
    } else {
      for (const cell of marks) {
        if (!state.crosses.includes(cell) && !(cell in state.placed)) parts.push(this.cross(cell, "auto"));
      }
    }
    parts.push(...this.statusOutlines());
    parts.push(...this.clashOutlines());
    const struck = struckNotes(this.bundle, state);
    for (const [cell, items] of Object.entries(state.notes)) {
      if (!(cell in state.placed)) parts.push(this.notes(cell, items, struck.get(cell)));
    }
    for (const cell of state.crosses) parts.push(this.cross(cell, "manual"));
    for (const [cell, item] of Object.entries(state.placed)) parts.push(this.piece(cell, item));
    if (this.cursor && this.boxes.has(this.cursor)) {
      const { x, y, w, h } = this.boxes.get(this.cursor)!;
      const inset = Math.max(2, w * 0.04);
      parts.push(
        svgEl("rect", {
          class: `cursor${locked(this.bundle, this.cursor) ? " locked" : ""}`,
          x: x + inset / 2,
          y: y + inset / 2,
          width: w - inset,
          height: h - inset,
        }),
      );
    }
    this.overlay.replaceChildren(...parts);
  }

  private redrawLinks(): void {
    const parts: SVGElement[] = this.statusOutlines();
    for (const segment of this.bundle.links!.segments) {
      const value = this.state.placed[segment.id] ?? "0";
      const target = this.segmentTargets.get(segment.id);
      target?.setAttribute("aria-label", `${segment.endpoints.join(" — ")}: ${value}`);
      target?.setAttribute("aria-pressed", String(value !== "0"));
      if (this.cursor === segment.id) {
        const [x1, y1, x2, y2] = segment.target;
        parts.push(svgEl("line", {
          class: "segment-selected", x1, y1, x2, y2,
          stroke: "#168caa", "stroke-width": segment.hitWidth, opacity: 0.18,
        }));
      }
      const drawing = segment.drawings[value];
      if (drawing) {
        const parsed = new DOMParser().parseFromString(drawing, "image/svg+xml").documentElement;
        if (parsed instanceof SVGSVGElement) {
          parsed.classList.add("segment-piece");
          parts.push(parsed);
        }
      }
    }
    const node = this.selectedNode ?? this.cursor;
    // Only a real node gets the ring: a lattice's clue cells are not nodes.
    if (node && this.linkNodes.has(node) && this.boxes.has(node)) {
      const { x, y, w, h } = this.boxes.get(node)!;
      parts.push(svgEl("ellipse", {
        class: "node-selected", cx: x + w / 2, cy: y + h / 2,
        rx: w * 0.35, ry: h * 0.35, fill: "none", stroke: "#168caa", "stroke-width": w * 0.04,
      }));
    }
    this.overlay.replaceChildren(...parts);
  }

  /**
   * Where two touching pieces break a rule that says they may not sit next to each
   * other, ringed in red while Auto-mark is on: tents that touch or equal values a
   * knight's move apart. Only pairs are drawn, so a whole crowded row is not
   * painted red for one duplicate.
   */
  private clashOutlines(): SVGElement[] {
    if (!this.state.auto) return [];
    const parts: SVGElement[] = [];
    const pieces = occupied(this.bundle, this.state);
    const done = new Set<string>();
    for (const group of this.bundle.peers ?? []) {
      if (group.cells.length !== 2) continue;
      const [first, second] = group.cells;
      const item = pieces[first];
      if (item === undefined || pieces[second] !== item) continue;
      if (group.items && !group.items.includes(item)) continue;
      const key = [first, second].sort().join("|");
      if (done.has(key)) continue;
      done.add(key);
      const cells = group.cells.filter((cell) => this.boxes.has(cell));
      if (cells.length < 2) continue;
      const group_ = svgEl("g", { class: "clash" });
      const detail = group.description ? ` (${group.description})` : "";
      const title = svgEl("title");
      title.textContent = this.bundle.language === "nl"
        ? `Deze twee stukken botsen${detail}.`
        : `These two pieces conflict${detail}.`;
      group_.append(title);
      for (const cell of cells) {
        const { x, y, w, h } = this.boxes.get(cell)!;
        group_.append(svgEl("rect", { class: "tint", x, y, width: w, height: h }));
      }
      group_.append(svgEl("path", { class: "edge", d: this.scopeEdge(cells) }));
      parts.push(group_);
    }
    return parts;
  }

  /**
   * Auto-mark's green or red for a clue, drawn as one outline just inside the whole scope
   * (a cage, an island, a numbered cell) with a faint tint, beneath the player's marks.
   */
  private statusOutlines(): SVGElement[] {
    const parts: SVGElement[] = [];
    const labels = new Map<CellId, string[]>();
    const statuses = clueStatuses(this.bundle, this.state);
    const anchored = new Map(statuses.map((clue) => [clue.anchor, clue]));
    for (const glyph of this.overlay?.ownerSVGElement?.querySelectorAll("[data-clue]") ?? []) {
      const status = anchored.get(glyph.getAttribute("data-clue") ?? "");
      if (status) {
        glyph.setAttribute("data-clue-status", status.status);
        glyph.setAttribute("aria-description", status.text);
      } else {
        glyph.removeAttribute("data-clue-status");
        glyph.removeAttribute("aria-description");
      }
    }
    for (const clue of statuses) {
      const cells = clue.cells.filter((cell) => this.boxes.has(cell));
      if (!cells.length) continue;
      for (const cell of cells) labels.set(cell, [...(labels.get(cell) ?? []), clue.text]);
      if (clue.anchor) continue;
      const group = svgEl("g", { class: `clue-status ${clue.status}` });
      const title = svgEl("title");
      title.textContent = clue.text;
      group.append(title);
      for (const cell of cells) {
        const { x, y, w, h } = this.boxes.get(cell)!;
        group.append(svgEl("rect", { class: "tint", x, y, width: w, height: h }));
      }
      group.append(svgEl("path", { class: "edge", d: this.scopeEdge(cells) }));
      parts.push(group);
    }
    if (this.bundle.status?.length || this.bundle.links) {
      for (const [cell, rect] of this.cells) {
        const descriptions = labels.get(cell);
        if (descriptions) rect.setAttribute("aria-description", descriptions.join("; "));
        else rect.removeAttribute("aria-description");
      }
    }
    return parts;
  }

  /** The boundary of a set of cells, inset so it never covers the printed borders. */
  private scopeEdge(cells: CellId[]): string {
    const inside = new Set(cells);
    const has = (row: number, col: number) => inside.has(cellId(row, col));
    const sides: [number, number, [number, number], [number, number]][] = [
      [-1, 0, [0, -1], [0, 1]],
      [1, 0, [0, -1], [0, 1]],
      [0, -1, [-1, 0], [1, 0]],
      [0, 1, [-1, 0], [1, 0]],
    ];
    const segments: string[] = [];
    for (const cell of cells) {
      const [row, col] = parseCell(cell);
      const { x, y, w, h } = this.boxes.get(cell)!;
      const d = Math.max(2, Math.min(w, h) * 0.09);
      for (const [dr, dc, start, stop] of sides) {
        if (has(row + dr, col + dc)) continue;
        // Shorten the line at an outer corner and lengthen it at an inner one, so the
        // inset lines of neighbouring cells meet.
        const trim = ([er, ec]: [number, number]) =>
          !has(row + er, col + ec) ? d : has(row + er + dr, col + ec + dc) ? -d : 0;
        if (dr !== 0) {
          const edge = dr < 0 ? y + d : y + h - d;
          segments.push(`M${x + trim(start)} ${edge}H${x + w - trim(stop)}`);
        } else {
          const edge = dc < 0 ? x + d : x + w - d;
          segments.push(`M${edge} ${y + trim(start)}V${y + h - trim(stop)}`);
        }
      }
    }
    return segments.join("");
  }

  private light(cell: CellId): SVGElement {
    const { x, y, w, h } = this.boxes.get(cell)!;
    return svgEl("rect", { class: "lit", x, y, width: w, height: h });
  }

  /** Pencil marks in a small grid, each digit in its own spot; ruled-out ones are hidden. */
  private notes(cell: CellId, items: string[], struck: Set<string> | undefined): SVGElement {
    const { x, y, w, h } = this.boxes.get(cell)!;
    const palette = this.bundle.palette ?? [];
    const side = Math.max(3, Math.ceil(Math.sqrt(palette.length)));
    const group = svgEl("g", { class: "notes", "font-size": (Math.min(w, h) / side) * 0.8 });
    for (const item of items) {
      if (struck?.has(item)) continue;
      const index = palette.findIndex((entry) => entry.id === item);
      if (index < 0) continue;
      const text = svgEl("text", {
        x: x + (w * ((index % side) + 0.5)) / side,
        y: y + (h * (Math.floor(index / side) + 0.78)) / side,
      });
      text.textContent = palette[index].symbol;
      group.append(text);
    }
    return group;
  }

  private cross(cell: CellId, kind: "auto" | "manual"): SVGElement {
    const { x, y, w, h } = this.boxes.get(cell)!;
    const pad = Math.min(w, h) * 0.3;
    const group = svgEl("g", { class: `mark ${kind}`, "stroke-width": Math.min(w, h) * 0.06 });
    group.append(
      svgEl("line", { x1: x + pad, y1: y + pad, x2: x + w - pad, y2: y + h - pad }),
      svgEl("line", { x1: x + w - pad, y1: y + pad, x2: x + pad, y2: y + h - pad }),
    );
    return group;
  }

  private piece(cell: CellId, itemId: string): SVGElement {
    const { x, y, w, h } = this.boxes.get(cell)!;
    const item = this.bundle.palette?.find((candidate) => candidate.id === itemId);
    const group = svgEl("g", { class: "piece" });
    // A joined item grows into the segment its neighbours ask for, so a run of
    // ships reads as a ship rather than a row of squares.
    const shape = joinedShape(this.bundle, this.state, cell, itemId);
    const join = shape ? this.joinShapes.get(itemId)?.get(shape) : undefined;
    const icon = join ?? this.icons.get(itemId);
    const labelled = this.bundle.placement?.perItem === 1;
    if (icon) {
      const size = Math.min(w, h) * (labelled ? 0.6 : 0.92);
      const copy = icon.cloneNode(true) as SVGSVGElement;
      copy.setAttribute("x", String(x + (w - size) / 2));
      copy.setAttribute("y", String(labelled ? y + h * 0.06 : y + (h - size) / 2));
      // Set the geometry attributes as well as the inline style: Safari ignores the
      // CSS width/height on a nested <svg> and falls back to the icon's intrinsic
      // size, which draws a Pattern square a cell wide and shifts it up and left.
      copy.setAttribute("width", String(size));
      copy.setAttribute("height", String(size));
      // Inline, so the board's own `width: 100%` rule cannot stretch the piece.
      copy.style.width = `${size}px`;
      copy.style.height = `${size}px`;
      if (join && shape) copy.setAttribute("data-join", shape);
      group.append(copy);
    }
    if (labelled) {
      const name = item?.label ?? itemId;
      const fontSize = Math.min(h * (icon ? 0.2 : 0.26), (w * 0.9) / Math.max(3, name.length * 0.58));
      const tagWidth = Math.min(w * 0.94, name.length * fontSize * 0.62 + fontSize);
      const tagY = icon ? y + h * 0.7 : y + (h - fontSize * 1.5) / 2;
      group.append(
        svgEl("rect", {
          class: "tag",
          x: x + (w - tagWidth) / 2,
          y: tagY,
          width: tagWidth,
          height: fontSize * 1.5,
          rx: fontSize * 0.4,
        }),
      );
      const text = svgEl("text", { x: x + w / 2, y: tagY + fontSize * 1.08, "font-size": fontSize });
      text.textContent = name;
      group.append(text);
    } else if (!icon) {
      const text = svgEl("text", { class: "symbol", x: x + w / 2, y: y + h * 0.68, "font-size": h * 0.55 });
      text.textContent = item?.symbol ?? itemId;
      group.append(text);
    }
    return group;
  }
}
