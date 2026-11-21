// The look the Designer asked for on 21 Nov, held in place by reading the style sheets (jsdom loads
// no CSS, so a component test cannot see these). Each case is a statement of the prototype:
//   the top bar is solid navy with white text and no divider;
//   page titles are 22 px, sections 16 and sub-sections 14;
//   the content area and the Help panel show no focus outline when code places focus there.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const src = join(dirname(fileURLToPath(import.meta.url)), "..", "src");
// Comments are dropped, or a comment above a rule would be read as part of its selector.
const read = (rel) =>
  readFileSync(join(src, rel), "utf8")
    .replace(/\r\n/g, "\n")
    .replace(/\/\*[\s\S]*?\*\//g, "");

/** The declarations of the first rule whose selector is exactly `selector`. */
function rule(css, selector) {
  for (const match of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (match[1].trim() === selector) return match[2];
  }
  throw new Error(`no rule for ${selector}`);
}

describe("the look of the shell (prototype, review of 21 Nov)", () => {
  it("the top bar is solid navy with white text and no divider line", () => {
    const bar = rule(read("shell/TopBar.module.css"), ".bar");
    expect(bar).toMatch(/background:\s*var\(--color-navy\)/);
    expect(bar).toMatch(/color:\s*var\(--color-white\)/);
    expect(bar).not.toMatch(/border/);
  });

  it("nothing on the top bar is dark text on navy: every colour in its sheet is white", () => {
    const css = read("shell/TopBar.module.css");
    const colours = [...css.matchAll(/(?:^|[;{\s])color:\s*(var\(--color-[a-z-]+\))/g)].map(
      (m) => m[1],
    );
    expect(new Set(colours)).toEqual(new Set(["var(--color-white)"]));
  });

  it("the page title is navy; sections and sub-sections keep the ordinary text colour", () => {
    const css = read("ui/Heading/Heading.module.css");
    expect(rule(css, ".h1")).toMatch(/color:\s*var\(--color-navy\)/);
    for (const level of [".h2", ".h3", ".h4"]) expect(rule(css, level)).not.toMatch(/color/);
    expect(rule(css, ".heading")).toMatch(/color:\s*var\(--color-text\)/);
  });

  it("the page title is 22 px, a section 16 and a sub-section 14", () => {
    const css = read("ui/Heading/Heading.module.css");
    expect(rule(css, ".h1")).toMatch(/var\(--font-size-xl\)/);
    expect(rule(css, ".h2")).toMatch(/var\(--font-size-md\)/);
    expect(rule(css, ".h3")).toMatch(/var\(--font-size-sm\)/);
    const tokens = JSON.parse(read("ui/tokens/tokens.json"));
    expect(tokens["font-size"].xl.value).toBe("22px");
    expect(tokens["font-size"].md.value).toBe("16px");
    expect(tokens["font-size"].sm.value).toBe("14px");
  });

  it("only the content area and the Help panel lose their focus outline, and no control does", () => {
    const css = read("ui/global.css");
    expect(rule(css, "main:focus-visible,\naside:focus-visible")).toMatch(/outline:\s*none/);
    // every other rule that removes an outline would hide the ring from a keyboard user
    const removers = [...css.matchAll(/([^{}]+)\{[^{}]*outline:\s*none[^{}]*\}/g)].map((m) =>
      m[1].replace(/\s+/g, " ").trim(),
    );
    expect(removers).toEqual(["main:focus-visible, aside:focus-visible"]);
  });
});

describe("the look of the buttons (prototype, DR-7 of 21 Nov)", () => {
  const css = read("ui/Button/Button.module.css");

  it("S-F8: every button is bold, as the prototype's 700", () => {
    expect(rule(css, ".button")).toMatch(/font-weight:\s*var\(--font-weight-bold\)/);
    const tokens = JSON.parse(read("ui/tokens/tokens.json"));
    expect(tokens["font-weight"].bold.value).toBe("700");
    // no variant sets a lighter weight of its own
    expect(css).not.toMatch(/font-weight:\s*var\(--font-weight-(regular|medium)\)/);
  });

  it("S-F8: the secondary button has deep purple text, the purple edge and a white fill", () => {
    const secondary = rule(css, ".secondary");
    expect(secondary).toMatch(/(^|[;\s])color:\s*var\(--color-deep-purple\)/);
    expect(secondary).toMatch(/background:\s*var\(--color-white\)/);
    expect(secondary).toMatch(/border:[^;]*var\(--color-purple\)/);
    const tokens = JSON.parse(read("ui/tokens/tokens.json"));
    expect(tokens.color["deep-purple"].value).toBe("#411482");
  });

  it("S-F8: the radius stays at 8, the nearest step to the prototype's 6", () => {
    expect(rule(css, ".button")).toMatch(/border-radius:\s*var\(--radius-md\)/);
    const tokens = JSON.parse(read("ui/tokens/tokens.json"));
    expect(tokens.radius.md.value).toBe("8px");
  });
});
