// Story S-F8 scenario 5 (FND-20): "Given the same pattern appears on two screens, then both
// screens render it from the same component." A screen or shell style sheet that defines a class
// named for a library pattern (button, chip, card, input, menu, ...), in whole or as one word of a
// longer name (saveButton, btn-primary), is drawing its own copy, and so is a rule that makes
// something look clickable with cursor: pointer. The test fails both. It is a heuristic, not a
// proof: a pattern under a name nobody thought of gets through, and the Designer's catalogue
// review is what catches that. It reads the style sheets with Node, so it lives beside the style
// check.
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
  "btn",
  "pill",
  "tag",
  "avatar",
  "dropdown",
  "modal",
  "popover",
  "tooltip",
  "accordion",
  "alert",
  "snackbar",
  "notification",
  "link",
]);

// Words of a class name: saveButton and save-button are both "save", "button".
function words(name) {
  return name
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .split(/[-_\s]+/)
    .map((word) => word.toLowerCase())
    .filter(Boolean);
}

const isLibraryName = (name) => words(name).some((word) => LIBRARY_NAMES.has(word));

// The shell's own navigation link is the one place a link is styled outside the library: the rail
// is a shell component, and its links are router links, not a library pattern.
// .withPanel only says the shell grid has a third column for the one right-hand panel.
const ALLOWED = new Set(["shell/Rail.module.css: .link", "shell/AppShell.module.css: .withPanel"]);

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
        const where = `${relative(src, file).split("\\").join("/")}: .${name}`;
        if (isLibraryName(name) && !ALLOWED.has(where)) offenders.push(where);
      }
    }
    expect(offenders).toEqual([]);
  });

  it("S-F8: no screen or shell style sheet makes something look clickable by hand", () => {
    const offenders = [];
    for (const file of feature) {
      const css = readFileSync(file, "utf8");
      if (/cursor\s*:\s*pointer/.test(css)) offenders.push(relative(src, file));
    }
    expect(offenders).toEqual([]);
  });

  it("the check can fail: planted copies of library patterns are caught, whatever they are called", () => {
    const planted =
      ".button { color: red; }\n.card:hover { x: y }\n.saveButton { a: b }\n.btn-primary { a: b }\n.fine { z: 1 }";
    const caught = classNames(planted).filter(isLibraryName);
    expect(caught).toEqual(["button", "card", "saveButton", "btn-primary"]);
  });
});
