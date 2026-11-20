// Story S-F8 scenario 5 (FND-20): "Given the same pattern appears on two screens, then both
// screens render it from the same component." A screen or shell style sheet that defines a class
// named for a library pattern (button, chip, card, input, menu, ...) is drawing its own copy, so
// the test fails it. It reads the style sheets with Node, so it lives beside the style check.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const src = join(dirname(fileURLToPath(import.meta.url)), "..", "src");

const LIBRARY_NAMES = new Set([
  "button",
  "chip",
  "badge",
  "card",
  "field",
  "input",
  "select",
  "menu",
  "dialog",
  "toast",
  "table",
  "tab",
  "tabs",
  "banner",
  "panel",
  "heading",
  "icon",
]);

function stylesheets(directory) {
  return readdirSync(directory).flatMap((name) => {
    const path = join(directory, name);
    if (statSync(path).isDirectory()) return stylesheets(path);
    return path.endsWith(".css") ? [path] : [];
  });
}

function classNames(css) {
  return [...css.matchAll(/\.([a-zA-Z][\w-]*)\s*[{,:.\s]/g)].map((match) => match[1]);
}

describe("S-F8 scenario 5: the same pattern comes from the same component", () => {
  const feature = [...stylesheets(join(src, "screens")), ...stylesheets(join(src, "shell"))];

  it("there are screen and shell style sheets to check, so the test cannot pass for nothing", () => {
    expect(feature.length).toBeGreaterThan(5);
  });

  it("S-F8: no screen or shell style sheet defines a class named for a library pattern", () => {
    const offenders = [];
    for (const file of feature) {
      for (const name of classNames(readFileSync(file, "utf8"))) {
        if (LIBRARY_NAMES.has(name.toLowerCase())) {
          offenders.push(`${relative(src, file)}: .${name}`);
        }
      }
    }
    expect(offenders).toEqual([]);
  });

  it("the check can fail: a planted copy of a library pattern is caught", () => {
    const planted = ".button { color: red; }\n.card:hover { x: y }\n.fine { z: 1 }";
    const caught = classNames(planted).filter((name) => LIBRARY_NAMES.has(name.toLowerCase()));
    expect(caught).toEqual(["button", "card"]);
  });
});
