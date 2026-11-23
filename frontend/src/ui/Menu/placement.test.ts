// FND-17, HOM-07: where a menu's panel goes. The List view's menu was cut off and made the table
// scroll; the panel is now placed on the page, under its button, or above it when there is no room.
import { describe, expect, it } from "vitest";
import { placeBeside, placeMenu } from "./placement";

const WINDOW = { width: 1000, height: 800 };
const PANEL = { width: 160, height: 90 };
const GAP = 4;
const EDGE = 8;
const button = (top: number, left: number) => ({ top, left, bottom: top + 44, right: left + 44 });

describe("placeMenu", () => {
  it("sits under the button with its right edge on the button's right edge", () => {
    const placed = placeMenu(button(100, 300), PANEL, WINDOW, "end", GAP, EDGE);
    expect(placed).toEqual({ top: 148, left: 184 });
  });

  it("lines up with the button's left edge when asked to start there", () => {
    expect(placeMenu(button(100, 300), PANEL, WINDOW, "start", GAP, EDGE).left).toBe(300);
  });

  it("goes above the button when there is no room below, so it is whole", () => {
    const placed = placeMenu(button(740, 300), PANEL, WINDOW, "end", GAP, EDGE);
    expect(placed.top).toBe(740 - GAP - PANEL.height);
    expect(placed.top + PANEL.height).toBeLessThanOrEqual(740);
  });

  it("is kept inside the window at the left and at the right", () => {
    expect(placeMenu(button(100, 0), PANEL, WINDOW, "end", GAP, EDGE).left).toBe(EDGE);
    expect(placeMenu(button(100, 980), PANEL, WINDOW, "start", GAP, EDGE).left).toBe(
      WINDOW.width - PANEL.width - EDGE,
    );
  });

  it("is pulled up into view when there is room neither below nor above", () => {
    const short = { width: 1000, height: 120 };
    const placed = placeMenu(button(40, 300), { width: 160, height: 100 }, short, "end", GAP, EDGE);
    expect(placed.top).toBe(12);
    expect(placed.top + 100).toBeLessThanOrEqual(short.height - EDGE);
  });
});

describe("placeBeside (UIR-12)", () => {
  it("sits to the right of the button with the bottoms level", () => {
    const placed = placeBeside(button(700, 6), PANEL, WINDOW, GAP, EDGE);
    expect(placed.left).toBe(6 + 44 + GAP);
    expect(placed.top + PANEL.height).toBe(700 + 44);
  });

  it("goes to the left of the button when there is no room on the right", () => {
    const placed = placeBeside(button(300, 900), PANEL, WINDOW, GAP, EDGE);
    expect(placed.left).toBe(900 - GAP - PANEL.width);
  });

  it("is kept inside the window at the top and at the bottom", () => {
    expect(placeBeside(button(10, 6), PANEL, WINDOW, GAP, EDGE).top).toBe(EDGE);
    const low = placeBeside(button(790, 6), PANEL, WINDOW, GAP, EDGE);
    expect(low.top + PANEL.height).toBeLessThanOrEqual(WINDOW.height - EDGE);
  });
});
