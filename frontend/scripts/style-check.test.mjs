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

  it("fails a raw colour in code", () => {
    expect(rules(script("const color = '#5F1EBE';"))).toEqual(["raw-colour"]);
    expect(rules(script("const color = 'rgb(1,2,3)';"))).toEqual(["raw-colour"]);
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
