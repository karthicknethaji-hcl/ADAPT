// DIS-10, FND-18: the swimlane's geometry lives in one object in code and the sizes the style sheets
// need live in tokens.json. They are written twice, so a test keeps them equal.
import { describe, expect, it } from "vitest";
import tokens from "../tokens/tokens.json";
import { SWIMLANE_GEOMETRY as G } from "./layoutSwimlane";

const px = (value: string): number => parseFloat(value);

describe("DIS-10: the swimlane geometry and the tokens agree", () => {
  it("DIS-10: the strip, the box and the source line of a card are the tokens the style sheet uses", () => {
    expect(px(tokens.size["card-strip"].value)).toBe(G.stripHeight);
    expect(px(tokens.size["card-box"].value)).toBe(G.boxHeight);
    expect(px(tokens.size["card-foot"].value)).toBe(20);
    expect(G.stripHeight + G.boxHeight + px(tokens.size["card-foot"].value)).toBeLessThanOrEqual(
      G.cardHeight,
    );
  });

  it("DIS-10: the hit area of the round buttons is the 44 px control size, around a 24 px circle", () => {
    expect(px(tokens.size["control-min"].value)).toBe(G.hitArea);
    expect(px(tokens.size.port.value)).toBe(24);
  });

  it("DIS-10: the heavier edges of a selected card and a target card are the prototype's 2.5 and 2 px", () => {
    expect(tokens["border-width"].selected.value).toBe("2.5px");
    expect(tokens["border-width"].target.value).toBe("2px");
  });
});
