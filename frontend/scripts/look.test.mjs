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

describe("the look of the step card on the process map (plan R13, M5 slice 5)", () => {
  const card = read("ui/StepCard/StepCard.module.css");
  const badge = read("ui/StepBadge/StepBadge.module.css");

  it("R13: a dimmed step is muted text on the surface fill with a neutral border", () => {
    const dimmed = rule(card, ".dimmed,\n.dimmed:hover");
    expect(dimmed).toMatch(/(^|[;\s])color:\s*var\(--color-muted\)/);
    expect(dimmed).toMatch(/background:\s*var\(--color-surface\)/);
    expect(dimmed).toMatch(/border:[^;]*var\(--color-border-panel\)/);
  });

  it("R13: the dimmed id, source line and badge are muted too", () => {
    expect(rule(card, ".fadedStrip .id")).toMatch(/color:\s*var\(--color-muted\)/);
    expect(rule(card, ".fadedFoot")).toMatch(/color:\s*var\(--color-muted\)/);
    const dimmedBadge = rule(badge, ".dimmed");
    expect(dimmedBadge).toMatch(/(^|[;\s])color:\s*var\(--color-muted\)/);
    expect(dimmedBadge).toMatch(/background:\s*var\(--color-surface\)/);
  });

  it("R13: nothing dims a card, its text or its badges by opacity", () => {
    // The one opacity in the card's sheet is the connect buttons' hidden state: they hold no text.
    const withoutPorts = card.replace(/\.block[^{}]*\[data-connect-port\][^{}]*\{[^{}]*\}/g, "");
    expect(withoutPorts).not.toMatch(/opacity/);
    expect(badge).not.toMatch(/opacity/);
  });

  it("R14: the connect buttons are hidden by opacity and the pointer, never display:none or visibility, so they stay in the focus order", () => {
    const ports = read("ui/StepCard/ConnectPort.module.css");
    expect(rule(ports, ".prev,\n.next")).toMatch(/opacity:\s*0/);
    expect(rule(ports, ".prev,\n.next")).toMatch(/pointer-events:\s*none/);
    expect(ports).not.toMatch(/display:\s*none|visibility:\s*hidden/);
    expect(card).toMatch(/\.block:focus-within \[data-connect-port\]/);
    expect(card).toMatch(/\.block:hover \[data-connect-port\]/);
  });

  it("R14: the connect and remove buttons are 44 px around a 24 px circle", () => {
    const ports = read("ui/StepCard/ConnectPort.module.css");
    expect(rule(ports, ".prev,\n.next")).toMatch(/width:\s*var\(--size-control-min\)/);
    expect(rule(ports, ".dot")).toMatch(/width:\s*var\(--size-port\)/);
    const swim = read("ui/Swimlane/Swimlane.module.css");
    expect(rule(swim, ".removeDot")).toMatch(/width:\s*var\(--size-port\)/);
  });
});

describe("the Process Map and the sources table at real sizes (the M5 end-to-end check, 22 Nov)", () => {
  it("DIS-03: a table column that is not fit-to-content breaks a long word, so a file name written with underscores does not give the Assess table a scroll bar of its own", () => {
    const css = read("ui/DataTable/DataTable.module.css");
    expect(rule(css, ".cell:not(.fit)")).toMatch(/overflow-wrap:\s*anywhere/);
  });

  it("DIS-10: the least height of the Process Map's content is below the body of the screen at 1525 x 792 (551 px measured with the Refine bar), so the body does not scroll by itself", () => {
    const tokens = JSON.parse(readFileSync(join(src, "ui/tokens/tokens.json"), "utf8"));
    const floor = Number.parseInt(tokens.size["fill-min"].value, 10);
    expect(floor).toBeLessThanOrEqual(551);
  });
});
