// Contrast is proven from the token values, because jsdom has no layout and axe cannot compute it
// (src/test/axe.ts). Spec 01 FND-17, section 5.2; condition 7 of the M1 approval.
import { describe, expect, it } from "vitest";
import tokens from "./tokens.json";

type Pair = [string, string];
const colours = tokens.color as Record<string, { value: string; status?: string }>;
const pairs = tokens.allowedPairs as unknown as Record<
  "text" | "control-border" | "decorative",
  Pair[]
>;

function channel(value: number): number {
  const v = value / 255;
  return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
}

function luminance(hex: string): number {
  const n = parseInt(hex.slice(1), 16);
  return (
    0.2126 * channel((n >> 16) & 255) + 0.7152 * channel((n >> 8) & 255) + 0.0722 * channel(n & 255)
  );
}

function ratio(foreground: string, background: string): number {
  const fg = colours[foreground];
  const bg = colours[background];
  if (!fg || !bg) throw new Error(`unknown colour in a pair: ${foreground} on ${background}`);
  const [a, b] = [luminance(fg.value), luminance(bg.value)];
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

describe("every allowed colour pair meets its minimum contrast", () => {
  it.each(pairs.text)("text %s on %s is at least 4.5:1", (foreground, background) => {
    expect(ratio(foreground, background)).toBeGreaterThanOrEqual(4.5);
  });

  it.each(pairs["control-border"])(
    "control border %s on %s is at least 3:1",
    (foreground, background) => {
      expect(ratio(foreground, background)).toBeGreaterThanOrEqual(3);
    },
  );

  it.each(pairs.decorative)(
    "decorative border %s on %s names real colours",
    (foreground, background) => {
      expect(ratio(foreground, background)).toBeGreaterThan(1);
    },
  );
});

describe("spec 01 section 5.2", () => {
  it("amber never carries text: it is in no text pair", () => {
    expect(pairs.text.some(([foreground]) => foreground === "amber")).toBe(false);
    expect(ratio("amber", "white")).toBeLessThan(4.5); // the reason it is border only
  });

  it("the decorative panel border is below 3:1 and is not in any text or control pair", () => {
    expect(ratio("border-panel", "white")).toBeLessThan(3);
    const used = [...pairs.text, ...pairs["control-border"]].flat();
    expect(used.includes("border-panel")).toBe(false);
  });

  it.each([
    ["text", "white", 10.9],
    ["muted", "white", 5.35],
    ["muted", "surface", 4.94],
    ["navy", "white", 11.85],
    ["purple", "white", 8.69],
    ["deep-purple", "tint", 11.04],
    ["blue", "white", 5.69],
    ["red", "white", 7.07],
    ["teal", "white", 5.34],
    ["amber", "white", 3.03],
    ["border-panel", "white", 1.46],
    ["control-border", "white", 5.35],
  ] as const)("%s on %s is the %s the spec records", (foreground, background, expected) => {
    expect(ratio(foreground, background)).toBeCloseTo(expected, 1);
  });

  it("every colour named in a pair exists", () => {
    for (const [foreground, background] of Object.values(pairs)
      .flat()
      .filter(Array.isArray) as Pair[]) {
      expect(colours[foreground], foreground).toBeDefined();
      expect(colours[background], background).toBeDefined();
    }
  });
});

describe("tokens that are not in spec 01 are marked proposed until the Designer confirms", () => {
  it.each(["amber-tint", "green-tint", "purple-border"])("%s is proposed", (name) => {
    expect(colours[name]?.status).toBe("proposed");
  });

  it("the sizes, layers and motion that neither spec 01 nor the prototype gives are marked proposed", () => {
    const sizes = tokens.size as Record<string, { status?: string }>;
    const fixedBySpec = ["rail", "rail-mini", "side-panel", "control-min"];
    for (const [name, entry] of Object.entries(sizes)) {
      if (!fixedBySpec.includes(name)) expect(entry.status, `size ${name}`).toBe("proposed");
    }
    const layers = tokens.z as Record<string, { status?: string }>;
    for (const [name, entry] of Object.entries(layers))
      expect(entry.status, `z ${name}`).toBe("proposed");
    const motion = tokens.motion as Record<string, { status?: string }>;
    for (const [name, entry] of Object.entries(motion))
      expect(entry.status, `motion ${name}`).toBe("proposed");
  });

  it("the scales the spec fixes are exactly the spec's", () => {
    const sizes = Object.values(tokens["font-size"]).map((entry) => entry.value);
    expect(sizes).toEqual(["12px", "14px", "16px", "18px", "22px", "26px"]);
    const radii = Object.values(tokens.radius).map((entry) => entry.value);
    expect(radii.slice(0, 3)).toEqual(["4px", "8px", "12px"]);
    expect(tokens.size["control-min"].value).toBe("44px");
    expect(tokens.size.rail.value).toBe("232px");
    expect(tokens.size["rail-mini"].value).toBe("56px");
    expect(tokens.size["side-panel"].value).toBe("380px");
  });
});

describe("values written twice outside the colour list stay in step with it", () => {
  it("FND-18: the pressed shadow draws the purple token", () => {
    const shadow = (tokens.shadow as Record<string, { value: string }>).pressed?.value ?? "";
    expect(shadow.toUpperCase()).toContain((colours.purple?.value ?? "none").toUpperCase());
  });
});

describe("R13: a dimmed step card is told by tokens, and its words stay readable", () => {
  // The dimmed card, its id, its source line and its badges all use these pairs: muted text on the
  // surface fill, with the panel border as the neutral edge. Opacity is never used (R13).
  const dimmedText: Pair[] = [["muted", "surface"]];
  const dimmedBorders: Pair[] = [["border-panel", "surface"]];

  it.each(dimmedText)(
    "R13: dimmed text %s on %s is at least 4.5:1 and is an allowed pair",
    (foreground, background) => {
      expect(ratio(foreground, background)).toBeGreaterThanOrEqual(4.5);
      expect(pairs.text.some(([f, b]) => f === foreground && b === background)).toBe(true);
    },
  );

  it.each(dimmedBorders)(
    "R13: the dimmed border %s on %s is an allowed decorative pair",
    (foreground, background) => {
      expect(pairs.decorative.some(([f, b]) => f === foreground && b === background)).toBe(true);
    },
  );

  it("R13: muted on the surface tint is the 4.94:1 spec 01 section 5.2 records", () => {
    expect(ratio("muted", "surface")).toBeCloseTo(4.94, 2);
  });

  it("R14: the badges of a step card, filled with text on them, are all pairs of at least 4.5:1", () => {
    // open item, review and to check; handover; edited; rejected; and the connect target card
    const badgePairs: Pair[] = [
      ["text", "amber-tint"],
      ["white", "purple"],
      ["deep-purple", "tint"],
      ["white", "red"],
      ["text", "tint"],
      ["blue", "white"],
      ["blue", "surface"],
    ];
    for (const [foreground, background] of badgePairs) {
      expect(
        ratio(foreground, background),
        `${foreground} on ${background}`,
      ).toBeGreaterThanOrEqual(4.5);
      expect(pairs.text.some(([f, b]) => f === foreground && b === background)).toBe(true);
    }
  });
});
