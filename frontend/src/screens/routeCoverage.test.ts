// Every routed screen has an accessibility check (M9; FND-17, S-F8; .claude/rules/frontend.md: "an
// axe-based test on the catalogue page and each screen"). The routes are read from `App.tsx`; a screen
// added later without an axe test in its folder fails here, and the message names it.
// The module-by-state matrix (docs/checks/M9-state-matrix.md, `scripts/eval/state_matrix.py`) records
// which states of spec 01 section 5.4 each module's tests name.
import { describe, expect, it } from "vitest";

const app = import.meta.glob("../App.tsx", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;
const tests = import.meta.glob("./**/*.test.tsx", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

// Where a screen's axe test lives when it is not in its own folder: the two stub pages share a test.
const SHARED_TESTS: Record<string, string> = { Deliver: "Decide", NotFound: "." };

function routedScreenFolders(): string[] {
  const source = Object.values(app)[0] ?? "";
  const folders = new Set<string>();
  for (const match of source.matchAll(/from "\.\/screens\/([A-Za-z]+)\/[A-Za-z]+"/g)) {
    const folder = match[1];
    if (folder !== undefined) folders.add(folder);
  }
  return [...folders].sort();
}

function axeChecksIn(folder: string): number {
  const where = SHARED_TESTS[folder] ?? folder;
  return Object.entries(tests)
    .filter(([path]) =>
      where === "." ? /^\.\/[^/]+\.test\.tsx$/.test(path) : path.startsWith(`./${where}/`),
    )
    .reduce((total, [, text]) => total + text.split("expectNoAxeViolations(").length - 1, 0);
}

describe("FND-17, S-F8: every routed screen has an accessibility check", () => {
  it("finds the routed screens in App.tsx", () => {
    expect(routedScreenFolders().length).toBeGreaterThanOrEqual(11);
  });

  it("each routed screen's tests run axe at least once", () => {
    const without = routedScreenFolders().filter((folder) => axeChecksIn(folder) === 0);
    expect(without, "screens with no axe check in their tests").toEqual([]);
  });

  it("the catalogue page and the shell are checked too", () => {
    const text = Object.entries(tests)
      .filter(([path]) => path.includes("/catalogue/"))
      .map(([, value]) => value)
      .join("\n");
    expect(text).toContain("expectNoAxeViolations(");
  });
});
