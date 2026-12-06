// @vitest-environment node
// The exported solution must never trip a warning or leave a progress badge off
// its target: that is the strongest check that Auto-mark and Warnings stay local
// and sound. Needs `npm run export` first (the `feedback-audit` CI job does it);
// without an export the check is skipped rather than guessed.

import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { feedback, type Meter } from "./feedback";
import type { Bundle } from "./game";

const DIR = join(__dirname, "..", "public", "puzzles");
const exported = existsSync(DIR);

describe.skipIf(!exported)("exported bundles", () => {
  const files = exported
    ? readdirSync(DIR).filter((name) => name.endsWith(".json") && name !== "index.json")
    : [];

  for (const file of files) {
    it(`${file} raises no warning when the stored solution is on the board`, () => {
      const bundle = JSON.parse(readFileSync(join(DIR, file), "utf8")) as Bundle;
      if (!bundle.playable) return;
      const state = {
        placed: { ...(bundle.solution ?? {}) },
        crosses: [],
        notes: {},
        usedClues: [],
        auto: true,
        warnings: true,
      };
      const result = feedback(bundle, state);
      // A thermometer's filled prefix is progress, and a room at capacity is a
      // note rather than a conflict: both are expected on a solved board.
      const offTarget = result.meters.filter(
        (entry: Meter) => entry.state !== "at" && !entry.label.startsWith("Thermometer"),
      );
      const warnings = result.warnings.filter((text) => !/ is (full|vol) \(/.test(text));
      expect({ warnings, offTarget }).toEqual({ warnings: [], offTarget: [] });
    });
  }
});
