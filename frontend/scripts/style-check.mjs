// The style check (spec 01 FND-19, FND-24, FND-25, FND-16, story S-F8 scenario 1; condition 7 of
// the M1 approval). It fails the build when feature code carries a raw value that belongs in the
// tokens file, and it names the file, the line and the token to use.
//
// What it checks, in src (not tests, not src/ui/tokens):
//   CSS    raw colours, raw sizes (px, rem, em, pt), font sizes, radii, font families, shadows and
//          z-indexes that are not tokens; unknown tokens; external URLs and @import; and colour
//          PAIRS: every rule that sets a background must also set the text colour, and each
//          text-on-background or border-on-background pair must be in allowedPairs in tokens.json.
//   TS/TSX raw colours; an inline style outside src/ui/layout; an inline <svg> outside the Icon
//          component; external URLs.
//   HTML   external URLs in index.html.
//   Also   tokens.css must match tokens.json.
//
// Run: npm run style
import { readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { loadTokens, readOrEmpty, renderCss, valueOf } from "./build-tokens.mjs";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

const COLOUR_PROPERTY =
  /^(color|background(-color)?|border(-(top|right|bottom|left))?(-color)?|outline(-color)?|fill|stroke|text-decoration(-color)?|caret-color|accent-color|column-rule(-color)?)$/;
const BORDER_PROPERTY = /^(border(-(top|right|bottom|left))?(-color)?|outline(-color)?)$/;
const RADIUS_PROPERTY = /^border(-(top|bottom)-(left|right))?-radius$/;
const KEYWORD = /^(inherit|initial|unset|currentcolor|transparent|none)$/i;
const NAMED_COLOURS = new Set(
  (
    "white black red green blue gray grey orange yellow purple pink brown navy teal silver gold " +
    "maroon lime aqua cyan magenta olive fuchsia indigo violet crimson coral tomato salmon " +
    "khaki beige ivory lavender plum orchid turquoise"
  ).split(" "),
);
const HEX = /#[0-9a-fA-F]{3,8}\b/g;
const FUNCTION_COLOUR = /\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(/i;
const RAW_SIZE = /(?<![\w.-])(\d*\.?\d+)(px|rem|em|pt)\b/g;
const EXTERNAL_URL = /(?:https?:)?\/\/[a-z0-9.-]+\.[a-z]{2,}|@import\b/i;

/** Blank out comments but keep every newline, so offsets still map to line numbers. */
function blankComments(text, pattern) {
  return text.replace(pattern, (match) => match.replace(/[^\n]/g, " "));
}

const lineAt = (text, offset) => text.slice(0, offset).split("\n").length;

function hexToRgb(hex) {
  const digits = hex.slice(1);
  const full = digits.length <= 4 ? [...digits].map((c) => c + c).join("") : digits;
  const n = parseInt(full.slice(0, 6), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function nearestColour(hex, tokens) {
  const target = hexToRgb(hex);
  let best = null;
  for (const [name, entry] of Object.entries(tokens.color)) {
    const value = valueOf(entry);
    if (!/^#[0-9a-fA-F]{6}$/.test(value)) continue;
    const rgb = hexToRgb(value);
    const distance = Math.hypot(...rgb.map((v, i) => v - target[i]));
    if (best === null || distance < best.distance) best = { name, value, distance };
  }
  return best;
}

function colourHint(hex, tokens) {
  const best = nearestColour(hex, tokens);
  if (best === null) return "use a colour token from tokens.json";
  return best.distance === 0
    ? `use var(--color-${best.name})`
    : `no token has this value; the nearest is var(--color-${best.name}) (${best.value})`;
}

function sizeHint(property, rawPx, tokens) {
  const group = RADIUS_PROPERTY.test(property)
    ? "radius"
    : property === "font-size"
      ? "font-size"
      : /^(padding|margin|gap|row-gap|column-gap|top|right|bottom|left|inset)/.test(property)
        ? "space"
        : /border-width|outline|^border/.test(property)
          ? "border-width"
          : "size";
  let best = null;
  for (const [name, entry] of Object.entries(tokens[group])) {
    const px = parseFloat(valueOf(entry));
    if (Number.isNaN(px)) continue;
    const distance = Math.abs(px - rawPx);
    if (best === null || distance < best.distance) best = { name, px, distance };
  }
  return best === null
    ? `use a ${group} token from tokens.json`
    : `use var(--${group}-${best.name}) (${best.px}px)`;
}

function pairSets(tokens) {
  const pair = ([foreground, background]) => `${foreground}|${background}`;
  const { text, decorative, ...rest } = tokens.allowedPairs;
  const borderKinds = [...rest["control-border"], ...decorative];
  return {
    textPairs: new Set(text.map(pair)),
    textForegrounds: new Set(text.map(([foreground]) => foreground)),
    anyPairs: new Set([...text, ...borderKinds].map(pair)),
    borderForegrounds: new Set(borderKinds.map(([foreground]) => foreground)),
  };
}

const colourTokensIn = (value) =>
  [...value.matchAll(/var\(--color-([a-z0-9-]+)\)/g)].map((m) => m[1]);

/** The innermost { } blocks of a stylesheet, with the offset where each body starts. */
function* cssRules(css) {
  for (const match of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    yield {
      selector: match[1].trim(),
      body: match[2],
      bodyOffset: match.index + match[0].indexOf("{") + 1,
    };
  }
}

function checkCss(file, css, tokens, sets) {
  const found = [];
  const clean = blankComments(css, /\/\*[\s\S]*?\*\//g);
  const add = (offset, rule, message) =>
    found.push({ file, line: lineAt(clean, offset), rule, message });
  if (EXTERNAL_URL.test(clean)) {
    const at = clean.search(EXTERNAL_URL);
    add(
      at,
      "external-url",
      "no network address or @import in CSS: fonts and icons load from the app (FND-16)",
    );
  }
  const groupNames = Object.keys(tokens).filter((name) => typeof tokens[name] === "object");
  // A backdrop colour that only dims what is behind it. It carries no text, so it takes no pair.
  const overlays = new Set(tokens.overlay ?? []);
  for (const { selector, body, bodyOffset } of cssRules(clean)) {
    if (selector.startsWith("@")) continue;
    const background = [];
    const foreground = [];
    const borders = [];
    let ruleOffset = bodyOffset;
    for (const declaration of body.matchAll(/([a-zA-Z-]+)\s*:\s*([^;]+);?/g)) {
      const property = declaration[1].toLowerCase();
      const value = declaration[2].trim();
      const offset = bodyOffset + declaration.index;
      ruleOffset = offset;
      // Unknown tokens: every var(--x) must name a token that tokens.json defines.
      for (const use of value.matchAll(/var\(--([a-z0-9-]+)\)/g)) {
        const group = groupNames.find((g) => use[1].startsWith(`${g}-`));
        const known = group && use[1].slice(group.length + 1) in tokens[group];
        if (!known) add(offset, "unknown-token", `var(--${use[1]}) is not a token in tokens.json`);
      }
      const withoutVars = value.replace(/var\([^)]*\)/g, " ");
      let flagged = false;
      if (COLOUR_PROPERTY.test(property)) {
        const words = withoutVars.split(/[\s,/]+/).filter(Boolean);
        for (const hex of withoutVars.match(HEX) ?? []) {
          add(offset, "raw-colour", `${hex} in ${property}: ${colourHint(hex, tokens)}`);
          flagged = true;
        }
        if (FUNCTION_COLOUR.test(withoutVars)) {
          add(offset, "raw-colour", `a colour function in ${property}: use a colour token`);
          flagged = true;
        }
        for (const word of words) {
          if (NAMED_COLOURS.has(word.toLowerCase()) && !KEYWORD.test(word)) {
            add(offset, "raw-colour", `the colour name ${word} in ${property}: use a colour token`);
            flagged = true;
          }
        }
        const names = colourTokensIn(value);
        if (property === "color") foreground.push(...names);
        else if (property === "background" || property === "background-color")
          background.push(...names.filter((name) => !overlays.has(name)));
        else if (BORDER_PROPERTY.test(property)) borders.push(...names);
      }
      if (property === "font-size" && !/^(var\(--font-size-[a-z0-9-]+\)|inherit)$/.test(value)) {
        const px = parseFloat(value);
        add(
          offset,
          "raw-font-size",
          `font-size ${value}: ${Number.isNaN(px) ? "use a font-size token" : sizeHint(property, px, tokens)}`,
        );
        flagged = true;
      }
      if (RADIUS_PROPERTY.test(property)) {
        for (const part of value.split(/\s+/)) {
          if (!/^(var\(--radius-[a-z0-9-]+\)|0|inherit)$/.test(part)) {
            const px = parseFloat(part);
            add(
              offset,
              "raw-radius",
              `${property} ${part}: ${part.endsWith("%") ? "use var(--radius-full)" : Number.isNaN(px) ? "use a radius token" : sizeHint(property, px, tokens)}`,
            );
            flagged = true;
          }
        }
      }
      if (
        property === "font-family" &&
        !/^(var\(--font-family-[a-z0-9-]+\)|inherit)$/.test(value)
      ) {
        add(offset, "raw-font-family", "font-family must be var(--font-family-base)");
        flagged = true;
      }
      if (property === "box-shadow" && !/^(none|inherit|var\(--shadow-[a-z0-9-]+\))$/.test(value)) {
        add(offset, "raw-shadow", "box-shadow must be none or a shadow token");
        flagged = true;
      }
      if (property === "z-index" && !/^(auto|-?[01]|inherit|var\(--z-[a-z0-9-]+\))$/.test(value)) {
        add(offset, "raw-z-index", "z-index must be a z token");
        flagged = true;
      }
      if (!flagged) {
        for (const size of withoutVars.matchAll(RAW_SIZE)) {
          const px = size[2] === "px" ? parseFloat(size[1]) : parseFloat(size[1]) * 16;
          if (parseFloat(size[1]) === 0) continue;
          add(offset, "raw-size", `${size[0]} in ${property}: ${sizeHint(property, px, tokens)}`);
        }
      }
    }
    // Colour pairs: the text colour and background of one rule must be an allowed pair.
    if (background.length > 0 && foreground.length === 0) {
      add(
        ruleOffset,
        "colour-pair",
        `${selector} sets a background but no text colour, so the pair cannot be checked: add color`,
      );
    }
    for (const text of foreground) {
      if (!sets.textForegrounds.has(text)) {
        add(
          ruleOffset,
          "colour-pair",
          `${selector}: --color-${text} is not an allowed text colour (amber and decorative borders never carry text)`,
        );
        continue;
      }
      for (const bg of background) {
        if (!sets.textPairs.has(`${text}|${bg}`)) {
          add(
            ruleOffset,
            "colour-pair",
            `${selector}: text --color-${text} on --color-${bg} is not in allowedPairs (tokens.json)`,
          );
        }
      }
    }
    for (const border of borders) {
      if (background.length > 0) {
        for (const bg of background) {
          if (border !== bg && !sets.anyPairs.has(`${border}|${bg}`)) {
            add(
              ruleOffset,
              "colour-pair",
              `${selector}: border --color-${border} on --color-${bg} is not in allowedPairs (tokens.json)`,
            );
          }
        }
      } else if (!sets.borderForegrounds.has(border)) {
        add(
          ruleOffset,
          "colour-pair",
          `${selector}: --color-${border} is not an allowed border colour`,
        );
      }
    }
  }
  return found;
}

function checkScript(file, source) {
  const found = [];
  const clean = blankComments(source, /\/\*[\s\S]*?\*\/|(?<![:"'`])\/\/[^\n]*/g);
  const add = (offset, rule, message) =>
    found.push({ file, line: lineAt(clean, offset), rule, message });
  for (const match of clean.matchAll(HEX)) {
    add(match.index, "raw-colour", `${match[0]} in code: use a token through a CSS class`);
  }
  for (const match of clean.matchAll(/\b(rgba?|hsla?)\(/g)) {
    add(match.index, "raw-colour", "a colour function in code: use a token through a CSS class");
  }
  if (!file.startsWith("src/ui/layout/")) {
    for (const match of clean.matchAll(/\bstyle\s*=\s*[{"']/g)) {
      add(
        match.index,
        "inline-style",
        "inline style is only allowed in src/ui/layout components, as layout props (FND-24)",
      );
    }
  }
  if (!file.startsWith("src/ui/Icon/")) {
    for (const match of clean.matchAll(/<svg\b/g)) {
      add(match.index, "inline-svg", "icons come from the Icon component (FND-25)");
    }
  }
  for (const match of clean.matchAll(/https?:\/\/[a-z0-9.-]+\.[a-z]{2,}/gi)) {
    add(
      match.index,
      "external-url",
      "no network address in code: fonts and icons load from the app (FND-16)",
    );
  }
  return found;
}

function checkHtml(file, html) {
  const clean = blankComments(html, /<!--[\s\S]*?-->/g);
  const found = [];
  for (const match of clean.matchAll(/https?:\/\/[a-z0-9.-]+\.[a-z]{2,}/gi)) {
    found.push({
      file,
      line: lineAt(clean, match.index),
      rule: "external-url",
      message: "no network address in HTML (FND-16)",
    });
  }
  return found;
}

/** Check one file's text. `file` is a posix path relative to the frontend folder. */
export function checkSource({ file, content, tokens }) {
  if (file.endsWith(".css")) return checkCss(file, content, tokens, pairSets(tokens));
  if (file.endsWith(".html")) return checkHtml(file, content);
  if (/\.(ts|tsx)$/.test(file)) return checkScript(file, content);
  return [];
}

const SKIPPED = [/\.test\.(ts|tsx)$/, /\.d\.ts$/, /^src\/test\//, /^src\/ui\/tokens\//];

export function filesToCheck(frontend = root) {
  const found = [];
  const walk = (directory) => {
    for (const name of readdirSync(directory)) {
      const path = join(directory, name);
      if (statSync(path).isDirectory()) walk(path);
      else {
        const rel = relative(frontend, path).split("\\").join("/");
        if (/\.(css|ts|tsx)$/.test(rel) && !SKIPPED.some((pattern) => pattern.test(rel)))
          found.push(rel);
      }
    }
  };
  walk(join(frontend, "src"));
  return [...found, "index.html"].sort();
}

export function checkProject(frontend = root) {
  const tokens = loadTokens(join(frontend, "src/ui/tokens/tokens.json"));
  const violations = [];
  for (const file of filesToCheck(frontend)) {
    const content = readFileSync(join(frontend, file), "utf8").replace(/\r\n/g, "\n");
    violations.push(...checkSource({ file, content, tokens }));
  }
  const generated = readOrEmpty(join(frontend, "src/ui/tokens/tokens.css")).replace(/\r\n/g, "\n");
  if (generated !== renderCss(tokens)) {
    violations.push({
      file: "src/ui/tokens/tokens.css",
      line: 1,
      rule: "tokens-sync",
      message: "out of date with tokens.json. Run: npm run tokens",
    });
  }
  return violations;
}

function main() {
  const violations = checkProject();
  for (const v of violations) console.error(`${v.file}:${v.line}  [${v.rule}] ${v.message}`);
  if (violations.length > 0) {
    console.error(`\nStyle check failed: ${violations.length} problem(s).`);
    process.exit(1);
  }
  console.log(`Style check passed (${filesToCheck().length} files; tokens.css is in sync).`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main();
