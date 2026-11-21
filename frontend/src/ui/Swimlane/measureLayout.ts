// What a swimlane layout measures to (plan section 7, the V7 checkpoint). Everything here is
// counted from the geometry, as it is: no threshold is applied and nothing is judged.
import type { LayoutEdge, Point, Rect, SwimlaneLayout } from "./layoutSwimlane";

export interface LayoutMeasure {
  /** The size of the canvas the layout needs, in pixels. */
  canvas: { width: number; height: number };
  /** Every lane row of every band, with its height. */
  laneHeights: { bandId: string; laneId: string; name: string; height: number }[];
  cards: number;
  /** Criterion C1: how many cards have a line or an arrowhead through their label area (the box). */
  cardsWithLabelIntersections: number;
  /** For each such card, the edges that pass through it. */
  labelIntersections: { stepId: string; edges: string[] }[];
  /** How many times one edge crosses another. */
  edgeCrossings: number;
  edgesDrawn: number;
  /** Flows that go back to an earlier stage: drawn, and listed (drawn or not). */
  backwardDrawn: number;
  backwardListed: number;
  /** Flows that could not be placed. */
  undrawn: number;
}

type Segment = [Point, Point];

function segmentsOf(points: readonly Point[], closed = false): Segment[] {
  const out: Segment[] = [];
  for (let index = 0; index + 1 < points.length; index += 1) {
    const a = points[index];
    const b = points[index + 1];
    if (a && b) out.push([a, b]);
  }
  const first = points[0];
  const last = points[points.length - 1];
  if (closed && first && last) out.push([last, first]);
  return out;
}

/** A segment passes through the inside of a rectangle (Liang-Barsky, then the clipped part's
 * middle must be strictly inside). Touching an edge or a corner, or running along an edge, is not
 * passing through. */
export function segmentCrossesRectInterior([p, q]: Segment, rect: Rect): boolean {
  const dx = q.x - p.x;
  const dy = q.y - p.y;
  let t0 = 0;
  let t1 = 1;
  const clip = (direction: number, distance: number): boolean => {
    if (direction === 0) return distance >= 0;
    const t = distance / direction;
    if (direction < 0) {
      if (t > t1) return false;
      if (t > t0) t0 = t;
    } else {
      if (t < t0) return false;
      if (t < t1) t1 = t;
    }
    return true;
  };
  const inside =
    clip(-dx, p.x - rect.x) &&
    clip(dx, rect.x + rect.width - p.x) &&
    clip(-dy, p.y - rect.y) &&
    clip(dy, rect.y + rect.height - p.y);
  if (!inside || t1 - t0 <= 0) return false;
  const t = (t0 + t1) / 2;
  const x = p.x + dx * t;
  const y = p.y + dy * t;
  return x > rect.x && x < rect.x + rect.width && y > rect.y && y < rect.y + rect.height;
}

/** Two segments cross at one point that is inside both (not parallel, not touching at an end). */
export function segmentsCross([a, b]: Segment, [c, d]: Segment): boolean {
  const r = { x: b.x - a.x, y: b.y - a.y };
  const s = { x: d.x - c.x, y: d.y - c.y };
  const denominator = r.x * s.y - r.y * s.x;
  if (denominator === 0) return false;
  const t = ((c.x - a.x) * s.y - (c.y - a.y) * s.x) / denominator;
  const u = ((c.x - a.x) * r.y - (c.y - a.y) * r.x) / denominator;
  return t > 0 && t < 1 && u > 0 && u < 1;
}

function edgeSegments(edge: LayoutEdge): { line: Segment[]; head: Segment[] } {
  return { line: segmentsOf(edge.points), head: segmentsOf(edge.head.points, true) };
}

export function measureLayout(layout: SwimlaneLayout): LayoutMeasure {
  const geometry = layout.edges.map((edge) => ({ edge, ...edgeSegments(edge) }));

  const labelIntersections: { stepId: string; edges: string[] }[] = [];
  for (const card of layout.cards) {
    const hit: string[] = [];
    for (const { edge, line, head } of geometry) {
      if ([...line, ...head].some((segment) => segmentCrossesRectInterior(segment, card.box))) {
        hit.push(edge.key);
      }
    }
    if (hit.length > 0) labelIntersections.push({ stepId: card.stepId, edges: hit });
  }

  // Edge-edge: only lines (not arrowheads), only within a band, each pair of edges once.
  let edgeCrossings = 0;
  for (let i = 0; i < geometry.length; i += 1) {
    for (let j = i + 1; j < geometry.length; j += 1) {
      const first = geometry[i];
      const second = geometry[j];
      if (!first || !second || first.edge.bandId !== second.edge.bandId) continue;
      for (const a of first.line) {
        for (const b of second.line) {
          if (segmentsCross(a, b)) edgeCrossings += 1;
        }
      }
    }
  }

  return {
    canvas: { width: layout.width, height: layout.height },
    laneHeights: layout.bands.flatMap((band) =>
      band.lanes.map((lane) => ({
        bandId: band.id,
        laneId: lane.id,
        name: lane.name,
        height: lane.height,
      })),
    ),
    cards: layout.cards.length,
    cardsWithLabelIntersections: labelIntersections.length,
    labelIntersections,
    edgeCrossings,
    edgesDrawn: layout.edges.length,
    backwardDrawn: layout.edges.filter((edge) => edge.direction === "backward").length,
    backwardListed: layout.backward.length,
    undrawn: layout.undrawn.length,
  };
}
