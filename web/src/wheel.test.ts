// @vitest-environment happy-dom
import { describe, expect, it, vi } from "vitest";
import {
  FamilyWheel,
  indexAt,
  labelFontSize,
  nearestRotation,
  rotationFor,
  sliceAngle,
  sliceLabel,
  slicePath,
  snapRotation,
  spinRotation,
} from "./wheel";

const families = ["Murdoku · Demo", "Bridges", "Murdoku · Japan", "Sudoku"];

/** A pointer event with the timestamp the fling arithmetic needs. */
function pointer(type: string, clientX: number, clientY: number, timeStamp: number): PointerEvent {
  const event = new PointerEvent(type, { clientX, clientY, pointerId: 1, bubbles: true });
  Object.defineProperty(event, "timeStamp", { value: timeStamp });
  return event;
}

/** A 200×200 wheel at the top-left corner, so 12 o'clock is (100, 0). */
function placed(families: readonly string[], onSelect = vi.fn(), extra = {}) {
  const wheel = new FamilyWheel({ families, onSelect, random: () => 0, ...extra });
  document.body.append(wheel.element);
  const svg = wheel.element.querySelector("svg")!;
  svg.getBoundingClientRect = () => ({ left: 0, top: 0, width: 200, height: 200 }) as DOMRect;
  return { wheel, svg, onSelect };
}

/** The rotation the wheel is showing, in degrees. */
function rotationOf(element: Element): number {
  const value = /rotate\((-?[\d.]+)deg\)/.exec((element as HTMLElement).style.transform);
  return Number(value?.[1] ?? 0);
}

function finish(wheel: FamilyWheel): void {
  wheel.element.querySelector(".wheel-rotor")!.dispatchEvent(new Event("transitionend"));
}

describe("wheel geometry", () => {
  it("gives every family the same slice", () => {
    expect(sliceAngle(4)).toBe(90);
    expect(sliceAngle(47)).toBeCloseTo(7.66, 2);
    // A single family fills the wheel; an empty index still needs no division by zero.
    expect(sliceAngle(1)).toBe(360);
    expect(sliceAngle(0)).toBe(360);
  });

  it("puts the family asked for under the pointer", () => {
    for (const count of [1, 2, 4, 13, 47]) {
      for (let index = 0; index < count; index += 1) {
        expect(indexAt(rotationFor(index, count), count)).toBe(index);
      }
    }
  });

  it("reads the family under the pointer from any rotation", () => {
    expect(indexAt(0, 4)).toBe(0);
    expect(indexAt(-135, 4)).toBe(1);
    expect(indexAt(900, 4)).toBe(2);
    for (const rotation of [-1234.5, 45, 361, -0.1]) {
      expect(indexAt(rotation, 9)).toBeLessThan(9);
      expect(indexAt(rotation, 9)).toBeGreaterThanOrEqual(0);
    }
  });

  it("spins forward at least four whole turns onto the chosen family", () => {
    for (const index of [0, 1, 7]) {
      const from = 123;
      const target = spinRotation(from, index, 8);
      expect(target - from).toBeGreaterThanOrEqual(4 * 360);
      expect(indexAt(target, 8)).toBe(index);
    }
  });

  it("steps the shorter way round", () => {
    // Every family rests 45° away from the wheel's "no rotation" pose.
    expect(nearestRotation(20, 0, 4)).toBeCloseTo(rotationFor(0, 4));
    expect(nearestRotation(80, 0, 4)).toBeCloseTo(rotationFor(0, 4));
    expect(nearestRotation(rotationFor(0, 4), 3, 4)).toBeCloseTo(rotationFor(0, 4) + 90);
    expect(nearestRotation(rotationFor(0, 4), 1, 4)).toBeCloseTo(rotationFor(1, 4));
  });

  it("rests on the family already under the pointer", () => {
    for (const rotation of [-45, 44, 1000.7, -390]) {
      for (const count of [2, 4, 47]) {
        const snapped = snapRotation(rotation, count);
        expect(indexAt(snapped, count)).toBe(indexAt(rotation, count));
        expect(Math.abs(snapped - rotation)).toBeLessThanOrEqual(sliceAngle(count) / 2);
      }
    }
  });

  it("fits captions to the slice and keeps names readable", () => {
    expect(labelFontSize(3)).toBe(8);
    expect(labelFontSize(47)).toBeLessThan(labelFontSize(12));
    expect(labelFontSize(1000)).toBeGreaterThanOrEqual(3.6);
    expect(sliceLabel("Murdoku · Japanese food")).toBe("Japanese food");
    expect(sliceLabel("Arrow Sudoku")).toBe("Arrow Sudoku");
  });

  it("draws a wedge from the centre that closes on the rim", () => {
    const path = slicePath(0, 90);
    expect(path.startsWith("M 100 100 L ")).toBe(true);
    expect(path).toContain("A 94 94 0 0 1");
    expect(path.endsWith("Z")).toBe(true);
  });
});

describe("FamilyWheel", () => {
  it("draws a slice and a caption per family, with the full name in the tooltip", () => {
    const { wheel } = placed(families);
    expect(wheel.element.querySelectorAll(".wheel-slice")).toHaveLength(4);
    expect([...wheel.element.querySelectorAll(".wheel-slice title")].map((node) => node.textContent))
      .toEqual(families);
    expect([...wheel.element.querySelectorAll(".wheel-label")].map((node) => node.textContent))
      .toEqual(["Demo", "Bridges", "Japan", "Sudoku"]);
    expect(wheel.element.querySelector(".wheel-status")?.textContent).toBe("Murdoku · Demo");
    wheel.destroy();
  });

  it("cuts a caption to its slice and leaves the tooltip whole", () => {
    const first = "Murdoku · Murder in the orient express";
    const long = Array.from({ length: 47 }, (_, index) => (index ? `Family ${index}` : first));
    const { wheel } = placed(long);
    const caption = wheel.element.querySelector(".wheel-label")!.textContent!;
    expect(caption.endsWith("…")).toBe(true);
    expect(caption.length).toBeLessThan("Murder in the orient express".length);
    expect(wheel.element.querySelector(".wheel-slice title")!.textContent).toBe(first);
    wheel.destroy();
  });

  it("lands on a random family and reports it once", () => {
    const { wheel, onSelect } = placed(families);
    expect(wheel.spin()).toBe(1);
    expect(onSelect).not.toHaveBeenCalled();
    finish(wheel);
    expect(onSelect).toHaveBeenCalledWith(1);
    expect(indexAt(rotationOf(wheel.element.querySelector(".wheel-rotor")!), 4)).toBe(1);
    expect(wheel.index).toBe(1);
    expect(wheel.element.querySelector(".wheel-status")?.textContent).toBe("Bridges");
    finish(wheel);
    expect(onSelect).toHaveBeenCalledTimes(1);
    wheel.destroy();
  });

  it("never repeats the family already showing", () => {
    const { wheel, onSelect } = placed(families);
    finish(wheel);
    wheel.spin();
    finish(wheel);
    expect(onSelect).toHaveBeenLastCalledWith(1);
    wheel.spin();
    finish(wheel);
    expect(onSelect).toHaveBeenLastCalledWith(0);
    wheel.spin();
    finish(wheel);
    expect(onSelect).toHaveBeenLastCalledWith(1);
    wheel.destroy();
  });

  it("steps through the families and wraps around, from the wheel's own buttons", () => {
    const { wheel, onSelect } = placed(families, vi.fn(), { initial: 3 });
    wheel.element.querySelector<HTMLButtonElement>('[aria-label="Next family on the wheel"]')!.click();
    finish(wheel);
    expect(onSelect).toHaveBeenLastCalledWith(0);
    wheel.element.querySelector<HTMLButtonElement>('[aria-label="Previous family on the wheel"]')!
      .click();
    finish(wheel);
    expect(onSelect).toHaveBeenLastCalledWith(3);
    wheel.destroy();
  });

  it("browses by hand: a drag settles on the slice under the pointer", () => {
    const { wheel, svg, onSelect } = placed(families);
    // Turning the wheel clockwise a quarter brings the last slice to the pointer.
    svg.dispatchEvent(pointer("pointerdown", 100, 0, 0));
    svg.dispatchEvent(pointer("pointermove", 200, 100, 500));
    svg.dispatchEvent(pointer("pointerup", 200, 100, 500));
    svg.dispatchEvent(new MouseEvent("click", { clientX: 200, clientY: 100, bubbles: true }));
    finish(wheel);
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect).toHaveBeenLastCalledWith(3);
    expect(indexAt(rotationOf(wheel.element.querySelector(".wheel-rotor")!), 4)).toBe(3);
    wheel.destroy();
  });

  it("names the family under the pointer while it is being dragged", () => {
    const { wheel, svg } = placed(families);
    svg.dispatchEvent(pointer("pointerdown", 100, 0, 0));
    svg.dispatchEvent(pointer("pointermove", 200, 100, 500));
    expect(wheel.element.querySelector(".wheel-status")?.textContent).toBe("Sudoku");
    expect(wheel.index).toBe(0);
    wheel.destroy();
  });

  it("takes a tap on a slice as a choice of that family", () => {
    const { wheel, svg, onSelect } = placed(families);
    svg.dispatchEvent(new MouseEvent("click", { clientX: 200, clientY: 100, bubbles: true }));
    finish(wheel);
    expect(onSelect).toHaveBeenCalledWith(1);
    wheel.destroy();
  });

  it("lands at once when the reader asked for less motion", () => {
    const { wheel, onSelect } = placed(families, vi.fn(), { reducedMotion: () => true });
    wheel.spin();
    expect(onSelect).toHaveBeenCalledWith(1);
    wheel.destroy();
  });

  it("ignores the wheel while a turn is still running", () => {
    const { wheel, svg } = placed(families);
    expect(wheel.spin()).toBe(1);
    expect(wheel.spin()).toBe(1);
    svg.dispatchEvent(pointer("pointerdown", 100, 0, 0));
    svg.dispatchEvent(pointer("pointermove", 200, 100, 100));
    finish(wheel);
    expect(wheel.index).toBe(1);
    wheel.destroy();
  });

  it("draws a single family as one full disc", () => {
    const { wheel } = placed(["Bridges"]);
    expect(wheel.element.querySelectorAll(".wheel-slice")).toHaveLength(1);
    expect(wheel.element.querySelector(".wheel-slice")?.tagName.toLowerCase()).toBe("circle");
    wheel.spin();
    finish(wheel);
    expect(wheel.index).toBe(0);
    wheel.destroy();
  });
});
