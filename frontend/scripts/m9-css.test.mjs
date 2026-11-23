// Two stylesheet rules M9 added for keyboard and zoom users (FND-17). jsdom lays nothing out, and a
// CSS module read as text through Vite comes back empty, so the files are read from disk here.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const here = dirname(fileURLToPath(import.meta.url));
const read = (path) => readFileSync(join(here, path), "utf-8");

describe("M9 stylesheets", () => {
  it("FND-17: the matrix's scrolling box has scroll padding for the fixed header and Step column", () => {
    const css = read("../src/ui/RaciMatrix/RaciMatrix.module.css");
    const scroll = /\.scroll\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(scroll).toContain("scroll-padding-top: var(--size-matrix-head)");
    expect(scroll).toContain("scroll-padding-left: var(--size-matrix-step)");
  });

  it("FND-17: the compact filter chips wrap instead of running past the screen at 200% zoom", () => {
    const css = read("../src/ui/FilterChips/FilterChips.module.css");
    const compact = /\.compactGroup\s*\{([^}]*)\}/.exec(css)?.[1] ?? "";
    expect(compact).toContain("flex-wrap: wrap");
    expect(compact).not.toContain("nowrap");
  });

  it("FND-17: a screen body that is a tab stop draws its focus ring inside", () => {
    const css = read("../src/ui/layout/ScreenFrame.module.css");
    expect(css).toMatch(
      /\.body:focus-visible\s*\{[^}]*outline-offset:\s*calc\(-1 \* var\(--size-focus-offset\)\)/,
    );
  });
});
