// Where a menu's panel goes, relative to the window, so it is always whole and on screen (spec 01
// FND-17). It sits under the button; if there is no room below it goes above; it lines up with the
// button's right or left edge and is kept inside the window. Pure: numbers in, numbers out.

export interface Rect {
  top: number;
  left: number;
  right: number;
  bottom: number;
}

export interface Size {
  width: number;
  height: number;
}

export interface Placement {
  top: number;
  left: number;
}

/**
 * A panel beside its button instead of under it, for a button at the foot of a narrow rail (UIR-12):
 * to the right of it with the bottoms level, or to the left when the right has no room, and kept
 * inside the window.
 */
export function placeBeside(
  trigger: Rect,
  panel: Size,
  viewport: Size,
  gap: number,
  edge: number,
): Placement {
  const onTheRight = trigger.right + gap;
  const fitsRight = onTheRight + panel.width <= viewport.width - edge;
  const left = fitsRight ? onTheRight : Math.max(edge, trigger.left - gap - panel.width);
  const furthestDown = Math.max(edge, viewport.height - panel.height - edge);
  const top = Math.min(Math.max(trigger.bottom - panel.height, edge), furthestDown);
  return { top, left };
}

/**
 * `gap` is the space between the button and the panel; `edge` is the least space left between the
 * panel and the window's edge.
 */
export function placeMenu(
  trigger: Rect,
  panel: Size,
  viewport: Size,
  align: "start" | "end",
  gap: number,
  edge: number,
): Placement {
  const wanted = align === "end" ? trigger.right - panel.width : trigger.left;
  const furthestLeft = Math.max(edge, viewport.width - panel.width - edge);
  const left = Math.min(Math.max(wanted, edge), furthestLeft);

  const below = trigger.bottom + gap;
  const above = trigger.top - gap - panel.height;
  const fitsBelow = below + panel.height <= viewport.height - edge;
  const fitsAbove = above >= edge;
  const furthestDown = Math.max(edge, viewport.height - panel.height - edge);
  // With room neither way (a very short window) it is pulled up into view, not left half off.
  const top = fitsBelow ? below : fitsAbove ? above : Math.min(Math.max(below, edge), furthestDown);
  return { top, left };
}
