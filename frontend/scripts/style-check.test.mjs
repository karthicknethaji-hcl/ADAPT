// Story S-F8 scenario 1 (FND-19, FND-24, FND-25, FND-16): "Given a developer adds a raw hex colour to
// feature code, when the style check runs, then it fails and names the file and the token to use."
// Every case below plants a fault in synthetic text and checks the check catches it.
import { describe, expect, it } from "vitest";
import { checkProject, checkSource, filesToCheck } from "./style-check.mjs";
import { loadTokens } from "./build-tokens.mjs";

const tokens = loadTokens();
const css = (content, file = "src/ui/Widget/Widget.module.css") =>
  checkSource({ file, content, tokens });
const script = (content, file = "src/screens/Thing.tsx") => checkSource({ file, content, tokens });
const rules = (violations) => violations.map((violation) => violation.rule);

describe("S-F8 a fill-only colour is exempt from the text-pair rule in its own stylesheet only", () => {
  const FILL = ".swatch { width: var(--size-swatch); background: var(--color-purple-border); }";

  it("S-F8: the phase bar's stylesheet may fill a shape with a colour that carries no text", () => {
    expect(rules(css(FILL, "src/ui/PhaseBar/PhaseBar.module.css"))).toEqual([]);
  });

  it("S-F8: the same fill anywhere else still needs a text colour and an allowed pair", () => {
    expect(rules(css(FILL, "src/ui/Other/Other.module.css"))).toEqual(["colour-pair"]);
  });

  it("S-F8: in the phase bar's stylesheet a colour that is not listed is still checked", () => {
    const unlisted = ".x { background: var(--color-amber-tint); }";
    expect(rules(css(unlisted, "src/ui/PhaseBar/PhaseBar.module.css"))).toEqual(["colour-pair"]);
  });
});

describe("S-F8 the style check names the file and the token", () => {
  it("S-F8: a raw hex colour fails and names the file, the line and the exact token", () => {
    const found = css(".a {\n  color: #5F1EBE;\n}\n");
    expect(found).toHaveLength(1);
    expect(found[0]).toMatchObject({
      file: "src/ui/Widget/Widget.module.css",
      line: 2,
      rule: "raw-colour",
    });
    expect(found[0].message).toContain("var(--color-purple)");
  });

  it("S-F8: a hex that is no token's value names the nearest token and says so", () => {
    const [found] = css(".a { background: #5F1EBF; color: var(--color-white); }");
    expect(found.rule).toBe("raw-colour");
    expect(found.message).toContain("no token has this value");
    expect(found.message).toContain("var(--color-purple)");
  });

  it("S-F8: short hex, colour functions and colour names are all raw colours", () => {
    expect(rules(css(".a { color: #fff; }"))).toEqual(["raw-colour"]);
    expect(rules(css(".a { color: rgb(1, 2, 3); }"))).toEqual(["raw-colour"]);
    expect(rules(css(".a { border: 1px solid red; }"))).toContain("raw-colour");
    expect(rules(css(".a { color: var(--color-text); background: transparent; }"))).toEqual([]);
  });

  it("S-F8: a raw font size, radius and size name the nearest token", () => {
    expect(css(".a { font-size: 13px; }")[0].message).toMatch(/var\(--font-size-(xs|sm)\)/);
    expect(css(".a { border-radius: 5px; }")[0].message).toContain("var(--radius-sm)");
    expect(css(".a { border-radius: 50%; }")[0].message).toContain("var(--radius-full)");
    expect(css(".a { padding: 10px; }")[0].message).toMatch(/var\(--space-[23]\)/);
    expect(css(".a { min-height: 44px; }")[0].message).toContain("var(--size-control-min)");
    expect(css(".a { outline: 2px solid var(--color-purple); }")[0].message).toContain(
      "border-width",
    );
  });

  it("S-F8: tokens are accepted and zero is not a raw size", () => {
    const ok = [
      ".a { font-size: var(--font-size-sm); border-radius: var(--radius-md); padding: 0; }",
      ".a { padding: var(--space-2) var(--space-4); margin: 0px; gap: var(--space-3); }",
      ".a { box-shadow: var(--shadow-raised); z-index: var(--z-menu); font-family: var(--font-family-base); }",
      ".a { width: calc(100% - var(--size-rail)); min-height: var(--size-control-min); }",
    ];
    for (const text of ok) expect(css(text)).toEqual([]);
  });

  it("S-F8: a raw shadow, z-index and font family fail", () => {
    expect(rules(css(".a { box-shadow: 0 1px 2px black; }"))).toContain("raw-shadow");
    expect(rules(css(".a { z-index: 999; }"))).toEqual(["raw-z-index"]);
    expect(rules(css(".a { font-family: Arial; }"))).toEqual(["raw-font-family"]);
  });

  it("S-F8: an unknown token is a typo and fails", () => {
    const [found] = css(".a { color: var(--color-nonsense); }");
    expect(found.rule).toBe("unknown-token");
    expect(css(".a { padding: var(--space-99); }")[0].rule).toBe("unknown-token");
  });

  it("FND-16: an external address or an @import fails, in CSS, code and HTML", () => {
    expect(rules(css("@import 'x.css';\n.a { color: var(--color-text); }"))).toContain(
      "external-url",
    );
    expect(rules(css(".a { background: url(https://example.com/a.png); }"))).toContain(
      "external-url",
    );
    expect(rules(script("const url = 'https://fonts.example.com/x';"))).toEqual(["external-url"]);
    expect(
      rules(
        checkSource({
          file: "index.html",
          content: '<link href="https://x.example.org/a.css">',
          tokens,
        }),
      ),
    ).toEqual(["external-url"]);
    expect(script("// see https://example.com in a comment\nconst a = 1;")).toEqual([]);
  });
});

describe("condition 7: the allowed colour pairs", () => {
  it("fails a text colour on a background that is not an allowed pair", () => {
    const [found] = css(".a { color: var(--color-text); background: var(--color-purple); }");
    expect(found.rule).toBe("colour-pair");
    expect(found.message).toContain("--color-text on --color-purple");
  });

  it("fails amber as a text colour and names the rule", () => {
    const found = css(".a { color: var(--color-amber); background: var(--color-white); }");
    expect(found.map((v) => v.rule)).toEqual(["colour-pair"]);
    expect(found[0].message).toContain("amber");
  });

  it("fails a background with no text colour, because the pair cannot be checked", () => {
    const [found] = css(".a { background: var(--color-purple); }");
    expect(found.rule).toBe("colour-pair");
    expect(found.message).toContain("no text colour");
  });

  it("fails a border colour on a background that is not an allowed pair", () => {
    const [found] = css(
      ".a { color: var(--color-text); background: var(--color-tint); border: var(--border-width-hairline) solid var(--color-amber); }",
    );
    expect(found.message).toContain("border --color-amber on --color-tint");
  });

  it("accepts every allowed pair, a border the same colour as its fill, and an allowed hover", () => {
    const ok = [
      ".a { color: var(--color-white); background: var(--color-purple); border: var(--border-width-hairline) solid var(--color-purple); }",
      ".a:hover { color: var(--color-deep-purple); background: var(--color-tint); }",
      ".a { color: var(--color-text); background: var(--color-white); border: var(--border-width-hairline) solid var(--color-control-border); }",
      ".a { color: var(--color-text); background: var(--color-amber-tint); border: var(--border-width-chip) solid var(--color-amber); }",
    ];
    for (const text of ok) expect(css(text)).toEqual([]);
  });

  it("fails a text colour that no allowed pair uses", () => {
    expect(rules(css(".a { color: var(--color-border-panel); }"))).toEqual(["colour-pair"]);
  });
});

describe("FND-24 and FND-25: inline styles and inline icons", () => {
  it("S-F8: an inline style fails outside the layout components", () => {
    expect(rules(script("const a = <div style={{ gap: 8 }} />;"))).toEqual(["inline-style"]);
    expect(rules(script('const a = <div style="x" />;'))).toEqual(["inline-style"]);
  });

  it("allows an inline style inside src/ui/layout, as a layout prop", () => {
    expect(
      script("const a = <div style={{ gap: 'var(--space-2)' }} />;", "src/ui/layout/Stack.tsx"),
    ).toEqual([]);
  });

  it("fails an inline svg outside the Icon component and allows it inside", () => {
    expect(rules(script("const a = <svg />;"))).toEqual(["inline-svg"]);
    expect(script("const a = <svg />;", "src/ui/Icon/Icon.tsx")).toEqual([]);
  });

  it("DIS-10: a diagram's drawing layer may be an svg in the layout helpers and nowhere else in src/ui", () => {
    expect(script("const a = <svg />;", "src/ui/layout/Drawing.tsx")).toEqual([]);
    expect(rules(script("const a = <svg />;", "src/ui/Swimlane/Swimlane.tsx"))).toEqual([
      "inline-svg",
    ]);
  });

  it("fails a raw colour in code", () => {
    expect(rules(script("const color = '#5F1EBE';"))).toEqual(["raw-colour"]);
    expect(rules(script("const color = 'rgb(1,2,3)';"))).toEqual(["raw-colour"]);
  });
});

describe("S-F8 the forms a first version of the check let through (frontend review, Major 1)", () => {
  it("a negative length is a raw size", () => {
    expect(rules(css(".a { margin: -4px; }"))).toEqual(["raw-size"]);
    expect(rules(css(".a { top: -7px; }"))).toEqual(["raw-size"]);
    expect(rules(css(".a { transform: translateY(-13px); }"))).toEqual(["raw-size"]);
  });

  it("a var() fallback is refused, and what it holds is checked", () => {
    expect(rules(css(".a { color: var(--color-text, #ff0000); }"))).toEqual([
      "var-fallback",
      "raw-colour",
    ]);
    expect(rules(css(".a { padding: var(--space-2, 13px); }"))).toEqual([
      "var-fallback",
      "raw-size",
    ]);
  });

  it("a custom property declared in a component stylesheet is refused", () => {
    expect(rules(css(".a { --color-text: #ff0000; }"))).toEqual(["custom-property"]);
  });

  it("a raw colour is a fault in any property, not only the usual ones", () => {
    expect(rules(css(".a { background-image: linear-gradient(#fff, #000); }"))).toEqual([
      "raw-colour",
      "raw-colour",
    ]);
    expect(rules(css(".a { text-shadow: 0 0 #f00; }"))).toEqual(["raw-colour"]);
    expect(rules(css(".a { border-inline-start: 1px solid #f00; }"))).toContain("raw-colour");
    expect(rules(css(".a { filter: drop-shadow(0 0 rgb(1, 2, 3)); }"))).toEqual(["raw-colour"]);
  });

  it("any colour name is refused, not only the ones on a short list", () => {
    for (const name of ["darkblue", "lightgray", "gainsboro", "dimgray", "rebeccapurple"]) {
      expect(rules(css(`.a { color: ${name}; }`)), name).toEqual(["raw-colour"]);
    }
    expect(
      css(".a { border: var(--border-width-hairline) solid var(--color-border-panel); }"),
    ).toEqual([]);
  });

  it("a rule nested in a rule is refused, so it cannot hide its outer declarations", () => {
    const found = css(".a { color: #f00; &:hover { color: var(--color-text); } }");
    expect(rules(found)).toContain("nested-rule");
    expect(
      rules(css("@media (prefers-reduced-motion: reduce) { .a { animation: none; } }")),
    ).toEqual([]);
  });

  it("a unitless line-height or font-weight, a raw duration and the font shorthand are refused", () => {
    expect(rules(css(".a { line-height: 1.5; }"))).toEqual(["raw-line-height"]);
    expect(rules(css(".a { font-weight: 700; }"))).toEqual(["raw-font-weight"]);
    expect(rules(css(".a { transition: color 200ms ease; }"))).toEqual(["raw-duration"]);
    expect(rules(css(".a { font: 12px Arial; }"))).toEqual(["raw-font"]);
    const ok = [
      ".a { line-height: var(--line-height-body); font-weight: var(--font-weight-bold); }",
      ".a { transition: color var(--motion-fast) ease; }",
      ".a { transition: none; animation: none; }",
      ".a { font-size: var(--font-size-sm) !important; }",
    ];
    for (const text of ok) expect(css(text), text).toEqual([]);
  });

  it("a control's border must be a control-border colour, not a decorative one", () => {
    const decorative =
      ".input { border: var(--border-width-hairline) solid var(--color-border-panel); background: var(--color-white); color: var(--color-text); }";
    expect(rules(css(decorative))).toEqual(["colour-pair"]);
    const control =
      ".input { border: var(--border-width-hairline) solid var(--color-control-border); background: var(--color-white); color: var(--color-text); }";
    expect(css(control)).toEqual([]);
  });

  it("a protocol-relative, localhost or IP address is a network address", () => {
    expect(rules(css('.a { background: url("//cdn.example.com/x.png"); }'))).toContain(
      "external-url",
    );
    expect(rules(script("const a = '//cdn.example.com/x.js';"))).toEqual(["external-url"]);
    expect(rules(script("const a = 'http://localhost:8000/api';"))).toEqual(["external-url"]);
    expect(rules(script("const a = 'http://127.0.0.1:8000';"))).toEqual(["external-url"]);
    expect(
      checkSource({
        file: "index.html",
        content: '<script src="//cdn.example.com/x.js"></script>',
        tokens,
      }),
    ).toHaveLength(1);
  });

  it("styles set from code are refused, and a raw length string is refused even in a layout file", () => {
    expect(rules(script("element.style.color = 'x';"))).toEqual(["inline-style"]);
    expect(rules(script("element.style['top'] = 'x';"))).toEqual(["inline-style"]);
    expect(rules(script("element.setAttribute('style', 'x');"))).toEqual(["inline-style"]);
    expect(rules(script("const props = { style: { top: 1 } };"))).toEqual(["inline-style"]);
    expect(
      rules(script("const a = <div style={{ gap: '13px' }} />;", "src/ui/layout/Stack.tsx")),
    ).toEqual(["raw-size"]);
  });

  it("an identifier or a key that is merely called style is not an inline style", () => {
    expect(script("const a = { style: 'danger' };")).toEqual([]);
    expect(script("const style = pick(kind);")).toEqual([]);
  });

  it("text that merely contains a # is not a colour", () => {
    for (const text of ["'QA#120'", "'Rule #404 failed'", "<p>Question #1001</p>", "`#${index}`"]) {
      expect(script(`const a = ${text};`), text).toEqual([]);
    }
    expect(rules(script("const a = '#fff';"))).toEqual(["raw-colour"]);
  });
});

describe("S-F8 media queries", () => {
  it("a media width must be a breakpoint in tokens.json, because a media query cannot use a variable", () => {
    const ok = "@media (max-width: 800px) { .a { padding: var(--space-2); } }";
    expect(css(ok)).toEqual([]);
    expect(rules(css("@media (max-width: 777px) { .a { padding: var(--space-2); } }"))).toEqual([
      "raw-breakpoint",
    ]);
    expect(rules(css("@media (min-width: 40em) { .a { padding: var(--space-2); } }"))).toEqual([
      "raw-breakpoint",
    ]);
    expect(css("@media (prefers-reduced-motion: reduce) { .a { animation: none; } }")).toEqual([]);
  });
});

describe("the project itself", () => {
  it("S-F8: the real source tree passes", () => {
    expect(checkProject()).toEqual([]);
  });

  it("does not scan tests, declaration files or the tokens folder, but does scan index.html", () => {
    const files = filesToCheck();
    expect(files).toContain("index.html");
    expect(
      files.some((file) => file.endsWith(".test.tsx") || file.startsWith("src/ui/tokens/")),
    ).toBe(false);
  });
});
