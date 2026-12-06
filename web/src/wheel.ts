// The index's family roulette.
//
// One slice per puzzle family section. A spin lands on a random family and the
// header's family links step through them one at a time, while a drag or a flick
// lets a reader browse the wheel by hand; the index then shows only the family
// the wheel came to rest on. The prerendered pages keep the full list for
// crawlers and for readers without JavaScript, so this wheel is a way in, not the
// only way.
//
// The geometry is plain arithmetic on the wheel's rotation, measured in degrees
// clockwise from the pointer at twelve o'clock, so it can be tested without a
// browser. The section grouping lives here too, beside the wheel it feeds.

import { el, svgEl } from "./dom";

/** The wheel's drawing box, in SVG user units. */
const SIZE = 200;
const CENTRE = SIZE / 2;
const RIM = 94;
const HUB = 20;
/** Where slice captions start, and the radius their font size is fitted to. */
const LABEL_INNER = 30;
const LABEL_RADIUS = 60;

/** Whole turns a spin adds before it lands, so the wheel visibly turns. */
const SPIN_TURNS = 4;
const SPIN_MS = 3200;
const SNAP_MS = 520;
/** How much further a flick carries on: milliseconds of its release speed. */
const FLING_MS = 220;
const FLING_MAX = 540;

/** Pastel slices, cycled so that neighbours never share a colour. */
const SLICE_COLOURS = [
  "#ffd9c9",
  "#ffe9b8",
  "#d9ecc0",
  "#c9e7e4",
  "#cfe0f6",
  "#dfd6f4",
  "#f6d3e6",
  "#f0e0cd",
];

/** The wheel stage's id: a `#family-…` link opens the index here, that family showing. */
export const WHEEL_ID = "puzzle-families";

/** Stay inside `[0, size)` for negative and overflowing values. */
function wrap(value: number, size: number): number {
  return ((value % size) + size) % size;
}

/** Degrees on the wheel taken by one family. */
export function sliceAngle(count: number): number {
  return 360 / Math.max(1, count);
}

/** The rotation that brings family `index` under the pointer at twelve o'clock. */
export function rotationFor(index: number, count: number): number {
  return -(index + 0.5) * sliceAngle(count);
}

/** The family under the pointer while the wheel shows `rotation`. */
export function indexAt(rotation: number, count: number): number {
  const angle = wrap(-rotation, 360);
  return Math.min(count - 1, Math.floor(angle / sliceAngle(count)));
}

/**
 * Where to stop a spin: at least `turns` whole turns clockwise from `from`, with
 * family `index` under the pointer.
 */
export function spinRotation(
  from: number,
  index: number,
  count: number,
  turns = SPIN_TURNS,
): number {
  const ahead = from + turns * 360;
  return ahead + wrap(rotationFor(index, count) - ahead, 360);
}

/** The rotation nearest to `from` that rests on `index`, turning the shorter way. */
export function nearestRotation(from: number, index: number, count: number): number {
  return from + (wrap(rotationFor(index, count) - from + 180, 360) - 180);
}

/** The nearest resting place: the family already under the pointer wins. */
export function snapRotation(rotation: number, count: number): number {
  return nearestRotation(rotation, indexAt(rotation, count), count);
}

/**
 * A slice caption's font size: as large as the slice's own width at the caption
 * radius allows, so a crowded wheel stays legible instead of overprinting.
 */
export function labelFontSize(count: number): number {
  const arc = (2 * Math.PI * LABEL_RADIUS) / Math.max(1, count);
  return Math.max(3.6, Math.min(8, arc * 0.62));
}

/** A slice caption: a Murdoku series drops the "Murdoku · " it shares with twelve others. */
export function sliceLabel(label: string): string {
  const parts = label.split(" · ");
  return parts.length > 1 ? parts[parts.length - 1] : label;
}

/** A caption cut to the room its slice has; the full label stays in the tooltip. */
function fitted(text: string, count: number): string {
  const room = Math.max(6, Math.floor((RIM - LABEL_INNER - 4) / (labelFontSize(count) * 0.52)));
  return text.length > room ? `${text.slice(0, room - 1)}…` : text;
}

/** A point at `angle` degrees clockwise from twelve o'clock, on `radius`. */
function pointAt(angle: number, radius: number): [number, number] {
  const radians = ((angle - 90) * Math.PI) / 180;
  return [
    Math.round((CENTRE + radius * Math.cos(radians)) * 100) / 100,
    Math.round((CENTRE + radius * Math.sin(radians)) * 100) / 100,
  ];
}

/** The wedge between two angles, as an SVG path. */
export function slicePath(start: number, end: number): string {
  const [x0, y0] = pointAt(start, RIM);
  const [x1, y1] = pointAt(end, RIM);
  const large = end - start > 180 ? 1 : 0;
  return `M ${CENTRE} ${CENTRE} L ${x0} ${y0} A ${RIM} ${RIM} 0 ${large} 1 ${x1} ${y1} Z`;
}

/** The red pointer above the rim, pointing down at the slice under it. */
function pointerPath(): string {
  return `M ${CENTRE} 0 L ${CENTRE - 9} ${CENTRE - RIM + 6} L ${CENTRE + 9} ${CENTRE - RIM + 6} Z`;
}

export interface FamilyWheelOptions {
  /** The family labels, one slice each, in index order. */
  families: readonly string[];
  /** The family already showing: the index renders it without a turn. */
  initial?: number;
  /** Called once a turn or a drag has come to rest on another family. */
  onSelect: (index: number) => void;
  /** A number in [0, 1) per spin; injected by tests. */
  random?: () => number;
  /** Whether to skip the turning; read from `prefers-reduced-motion` by default. */
  reducedMotion?: () => boolean;
}

/**
 * The spinning family wheel: the wheel itself, the family it came to rest on,
 * and the buttons a reader needs to reach every family.
 */
export class FamilyWheel {
  readonly element: HTMLDivElement;
  private readonly families: readonly string[];
  private readonly onSelect: (index: number) => void;
  private readonly random: () => number;
  private readonly reduced: () => boolean;
  private readonly svg: SVGSVGElement;
  private readonly rotor: SVGGElement;
  private readonly status: HTMLParagraphElement;
  private readonly spinButton: HTMLButtonElement;
  private rotation = 0;
  private selected = 0;
  /** The last family handed to `onSelect`; -1 until the reader picks one. */
  private emitted = -1;
  private animating = false;
  private timer: number | undefined;
  private suppressClick = false;
  private drag:
    | { lastAngle: number; velocity: number; at: number; moved: boolean }
    | undefined;

  constructor(options: FamilyWheelOptions) {
    this.families = options.families;
    this.onSelect = options.onSelect;
    this.random = options.random ?? Math.random;
    this.reduced =
      options.reducedMotion ??
      (() => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false);
    const last = Math.max(0, this.families.length - 1);
    this.selected = Math.min(Math.max(options.initial ?? 0, 0), last);
    this.rotation = this.families.length ? rotationFor(this.selected, this.families.length) : 0;

    this.svg = svgEl("svg", {
      class: "wheel-svg",
      viewBox: `0 0 ${SIZE} ${SIZE}`,
      "aria-hidden": "true",
      focusable: "false",
    }) as SVGSVGElement;
    this.rotor = svgEl("g", { class: "wheel-rotor" }) as SVGGElement;
    this.rotor.style.transform = `rotate(${this.rotation}deg)`;
    this.svg.append(this.rotor);
    this.svg.append(svgEl("circle", { class: "wheel-ring", cx: CENTRE, cy: CENTRE, r: RIM }));
    this.svg.append(svgEl("circle", { class: "wheel-hub", cx: CENTRE, cy: CENTRE, r: HUB }));
    this.svg.append(svgEl("path", { class: "wheel-pointer", d: pointerPath() }));
    this.drawFace();

    this.status = el("p", { className: "wheel-status", role: "status" });
    this.status.textContent = this.families[this.selected] ?? "";
    this.spinButton = el("button", {
      type: "button",
      className: "wheel-spin primary",
      textContent: "Spin the wheel",
    });
    // The wheel keeps its own stepper; the header links walk the same list.
    const previous = el("button", {
      type: "button",
      className: "wheel-step",
      textContent: "‹",
      title: "Previous family on the wheel",
    });
    previous.setAttribute("aria-label", "Previous family on the wheel");
    const next = el("button", {
      type: "button",
      className: "wheel-step",
      textContent: "›",
      title: "Next family on the wheel",
    });
    next.setAttribute("aria-label", "Next family on the wheel");
    previous.addEventListener("click", () => this.step(-1));
    this.spinButton.addEventListener("click", () => this.spin());
    next.addEventListener("click", () => this.step(1));

    this.element = el(
      "div",
      { className: "wheel-stage", id: WHEEL_ID, role: "group" },
      this.svg,
      this.status,
      el("p", {
        className: "wheel-hint",
        textContent: "Spin for a random family, or drag the wheel to browse.",
      }),
      el("div", { className: "wheel-controls" }, previous, this.spinButton, next),
    );
    this.element.setAttribute("aria-label", "Puzzle family wheel");

    this.svg.addEventListener("pointerdown", this.onPointerDown);
    this.svg.addEventListener("pointermove", this.onPointerMove);
    this.svg.addEventListener("pointerup", this.onPointerUp);
    this.svg.addEventListener("pointercancel", this.onPointerUp);
    this.svg.addEventListener("click", this.onClick);
    this.rotor.addEventListener("transitionend", this.onTransitionEnd);
  }

  /** The family showing now. */
  get index(): number {
    return this.selected;
  }

  /** Turn to a given family, the shorter way round. */
  select(index: number): void {
    const count = this.families.length;
    if (!count) return;
    const wanted = wrap(index, count);
    if (wanted === this.selected && !this.animating && this.emitted === wanted) return;
    this.rotateTo(nearestRotation(this.rotation, wanted, count), SNAP_MS);
  }

  /** Move `delta` families along, as the header's family links do. */
  step(delta: number): void {
    const count = this.families.length;
    if (!count) return;
    this.select(indexAt(this.rotation, count) + delta);
  }

  /** Land on a random family; returns the one chosen. */
  spin(): number {
    const count = this.families.length;
    if (!count) return 0;
    if (this.animating) return indexAt(this.rotation, count);
    let index = Math.min(count - 1, Math.floor(this.random() * count));
    // A spin that repeats the family already showing teaches nothing new.
    if (count > 1 && index === this.selected) {
      index = (index + 1 + Math.min(count - 2, Math.floor(this.random() * (count - 1)))) % count;
    }
    this.rotateTo(spinRotation(this.rotation, index, count), SPIN_MS);
    return index;
  }

  destroy(): void {
    this.cancelTimer();
    this.svg.removeEventListener("pointerdown", this.onPointerDown);
    this.svg.removeEventListener("pointermove", this.onPointerMove);
    this.svg.removeEventListener("pointerup", this.onPointerUp);
    this.svg.removeEventListener("pointercancel", this.onPointerUp);
    this.svg.removeEventListener("click", this.onClick);
    this.rotor.removeEventListener("transitionend", this.onTransitionEnd);
    this.element.remove();
  }

  /** Draw every slice and its caption, once. */
  private drawFace(): void {
    const count = this.families.length;
    const face = svgEl("g", { class: "wheel-face" });
    this.rotor.append(face);
    if (!count) return;
    const step = sliceAngle(count);
    const fontSize = labelFontSize(count);
    this.families.forEach((label, index) => {
      const start = index * step;
      const slice =
        count === 1
          ? svgEl("circle", {
              class: "wheel-slice",
              cx: CENTRE,
              cy: CENTRE,
              r: RIM,
              fill: SLICE_COLOURS[0],
            })
          : svgEl("path", {
              class: "wheel-slice",
              d: slicePath(start, start + step),
              fill: SLICE_COLOURS[index % SLICE_COLOURS.length],
            });
      const title = svgEl("title");
      title.textContent = label;
      slice.append(title);
      face.append(slice);

      const anchor = CENTRE - LABEL_INNER;
      const caption = svgEl("text", {
        class: "wheel-label",
        x: CENTRE,
        y: anchor,
        "font-size": fontSize,
        "dominant-baseline": "middle",
        transform: `rotate(${(index + 0.5) * step} ${CENTRE} ${CENTRE}) rotate(-90 ${CENTRE} ${anchor})`,
      });
      caption.textContent = fitted(sliceLabel(label), count);
      face.append(caption);
    });
  }

  /** Turn to `target` over `ms`, then report the family under the pointer. */
  private rotateTo(target: number, ms: number): void {
    this.cancelTimer();
    this.rotation = target;
    if (ms <= 0 || this.reduced()) {
      this.animating = false;
      this.rotor.style.transition = "none";
      this.rotor.style.transform = `rotate(${target}deg)`;
      this.settle();
      return;
    }
    this.animating = true;
    this.spinButton.disabled = true;
    this.rotor.style.transition = `transform ${ms}ms cubic-bezier(.16,.86,.14,1)`;
    this.rotor.style.transform = `rotate(${target}deg)`;
    // Browsers fire transitionend; the timer covers a tab that never rendered it.
    this.timer = window.setTimeout(() => this.settle(), ms + 200);
  }

  /** Stop where the wheel is now and show that family. */
  private settle(): void {
    this.cancelTimer();
    this.animating = false;
    this.spinButton.disabled = false;
    const count = this.families.length;
    if (!count) return;
    this.selected = indexAt(this.rotation, count);
    this.status.textContent = this.families[this.selected];
    if (this.selected !== this.emitted) {
      this.emitted = this.selected;
      this.onSelect(this.selected);
    }
  }

  private cancelTimer(): void {
    if (this.timer !== undefined) {
      window.clearTimeout(this.timer);
      this.timer = undefined;
    }
  }

  /** Degrees clockwise from twelve o'clock to the pointer, if it is on the wheel. */
  private pointerAngle(event: PointerEvent | MouseEvent): number | undefined {
    const box = this.svg.getBoundingClientRect();
    if (!box.width || !box.height) return undefined;
    const x = event.clientX - (box.left + box.width / 2);
    const y = event.clientY - (box.top + box.height / 2);
    if (!x && !y) return undefined;
    return (Math.atan2(x, -y) * 180) / Math.PI;
  }

  private readonly onPointerDown = (event: PointerEvent): void => {
    if (this.animating || !this.families.length) return;
    const angle = this.pointerAngle(event);
    if (angle === undefined) return;
    this.suppressClick = false;
    this.drag = { lastAngle: angle, velocity: 0, at: event.timeStamp, moved: false };
    this.rotor.style.transition = "none";
    this.element.classList.add("grabbing");
    try {
      this.svg.setPointerCapture(event.pointerId);
    } catch {
      // A synthetic or already-released pointer needs no capture.
    }
  };

  private readonly onPointerMove = (event: PointerEvent): void => {
    const drag = this.drag;
    if (!drag) return;
    const angle = this.pointerAngle(event);
    if (angle === undefined) return;
    const delta = wrap(angle - drag.lastAngle + 180, 360) - 180;
    const elapsed = Math.max(1, event.timeStamp - drag.at);
    drag.velocity = 0.3 * drag.velocity + 0.7 * (delta / elapsed);
    drag.lastAngle = angle;
    drag.at = event.timeStamp;
    if (Math.abs(delta) > 1) drag.moved = true;
    this.rotation += delta;
    this.rotor.style.transform = `rotate(${this.rotation}deg)`;
    // Name the family sliding past, so a reader browsing by hand can see where it stops.
    this.status.textContent = this.families[indexAt(this.rotation, this.families.length)];
  };

  private readonly onPointerUp = (): void => {
    const drag = this.drag;
    this.drag = undefined;
    this.element.classList.remove("grabbing");
    if (!drag) return;
    this.suppressClick = drag.moved;
    if (!drag.moved) return;
    const fling = Math.max(-FLING_MAX, Math.min(FLING_MAX, drag.velocity * FLING_MS));
    this.rotateTo(snapRotation(this.rotation + fling, this.families.length), SNAP_MS);
  };

  /** A tap on a slice turns to that family. */
  private readonly onClick = (event: MouseEvent): void => {
    if (this.suppressClick) {
      this.suppressClick = false;
      return;
    }
    if (this.animating || !this.families.length) return;
    const angle = this.pointerAngle(event);
    if (angle === undefined) return;
    this.select(indexAt(-angle, this.families.length));
  };

  private readonly onTransitionEnd = (): void => {
    if (this.animating) this.settle();
  };
}

