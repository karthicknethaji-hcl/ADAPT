// The swimlane layout engine (DIS-10, DIS-12; plan sections 2 R10, R13 and 4). Pure: steps, lanes,
// stages and flows go in, positions and routes come out. Nothing here draws.
//
// Geometry is the prototype's (its layout script): a label column, one column per stage, a card
// block of strip, box and source line, and a lane as tall as its tallest stack of cards. Flows are
// routed by the prototype's three cases, which do not avoid cards; where a line crosses a card is
// measured by measureLayout, not hidden here.

/** The prototype's fixed geometry, in pixels, in one place. The sizes the style sheets need are
 * also tokens (card-strip, card-box, card-foot, port); a test keeps the two in step. */
export const SWIMLANE_GEOMETRY = {
  /** Width of the column that holds each lane's name. */
  labelColumn: 120,
  /** Width of one stage's column. */
  stageColumn: 210,
  /** Width of a step card. */
  cardWidth: 178,
  /** Height of a step card block: the strip, the box and the source line (with 2 px to spare). */
  cardHeight: 104,
  /** Height of the strip above the box, where the id and the badges sit. */
  stripHeight: 20,
  /** Height of the box that holds the step's label. This is the label area of the C1 check. */
  boxHeight: 62,
  /** Space between two cards stacked in one cell. */
  gap: 8,
  /** Space above the first and below the last card of a lane. */
  lanePadding: 10,
  /** Height of the stage header for a name of one line. The header is one row at the top of the
   * whole map, not one in each band, and it grows to up to `headerMaxLines` lines. */
  headerHeight: 36,
  /** Height of one more line of a stage name, and how many lines the header may grow to. */
  headerLineHeight: 19,
  headerMaxLines: 3,
  /** About how many characters of a stage name fit on a line of a column (counted low on purpose,
   * so a name is given the room it needs rather than cut short). */
  headerCharsPerLine: 20,
  /** Height of the line that names a band's variant, when there is more than one band. */
  bandLabelHeight: 36,
  /** How far right of a card the same-stage elbow runs. */
  elbowOffset: 6,
  /** Length and half-width of an arrowhead. */
  arrowLength: 8,
  arrowHalfWidth: 4,
  /** How far below the lower of two cards a backward flow runs (inside the gap, so no card is hit). */
  backwardClearance: 4,
  /** Width and height of the hit area of a round button on the map (the 44 px control size). */
  hitArea: 44,
} as const;

export type SwimlaneMode = "union" | "bands" | "single";
export type SwimlaneShape = "start" | "normal" | "added";
export type FlowKind = "stated" | "added";

export interface SwimlaneStage {
  id: string;
  name: string;
}

export interface SwimlaneLane {
  id: string;
  name: string;
  /** The variant this lane belongs to. Absent or null: shared by every variant. */
  variant?: string | null;
}

export interface SwimlaneStep {
  id: string;
  label: string;
  /** Null: the source names no role. The step goes to the trailing lane "Role not stated". */
  laneId: string | null;
  /** Null: the source names no stage. The step goes to the trailing column "Stage not stated". */
  stageId: string | null;
  /** Null: the source names no variant. */
  variant: string | null;
  shape: SwimlaneShape;
}

export interface SwimlaneFlow {
  from: string;
  to: string;
  kind: FlowKind;
}

export interface SwimlaneInput {
  stages: readonly SwimlaneStage[];
  lanes: readonly SwimlaneLane[];
  steps: readonly SwimlaneStep[];
  flows: readonly SwimlaneFlow[];
  /**
   * union (A): every lane of every variant on one band, lanes of the same name merged.
   * bands (B): one band per variant, each with its own lanes under the one stage header.
   * single (C): one variant, one band (see `variant`). Without a variant it is the same as union.
   */
  mode: SwimlaneMode;
  /** Draw the flows that go back to an earlier stage. They are listed either way. */
  drawBackward: boolean;
  /** The variant shown in single mode. */
  variant?: string | null;
}

export const ROLE_NOT_STATED = "Role not stated";
export const STAGE_NOT_STATED = "Stage not stated";
export const ROLE_NOT_STATED_ID = "lane:not-stated";
export const STAGE_NOT_STATED_ID = "stage:not-stated";
export const VARIANT_NOT_NAMED = "Not named in source";

export interface Point {
  x: number;
  y: number;
}

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface StageColumn {
  id: string;
  name: string;
  /** Left edge of the column, from the left of the canvas. */
  left: number;
  width: number;
  /** True for the trailing "Stage not stated" column. */
  notStated: boolean;
}

export interface LaneRow {
  id: string;
  /** Every input lane merged into this row (more than one only in union mode). */
  laneIds: string[];
  name: string;
  variant: string | null;
  top: number;
  height: number;
  /** The most cards stacked in any one cell of this row. */
  stack: number;
  /** True for the trailing "Role not stated" row. */
  notStated: boolean;
}

export interface LayoutBand {
  id: string;
  /** The variant, or null for a band that holds all of them or the steps with no variant. */
  variant: string | null;
  /** The line above the band's header: the variant's name. Null when there is only one band. */
  label: string | null;
  top: number;
  height: number;
  labelHeight: number;
  headerTop: number;
  headerHeight: number;
  bodyTop: number;
  bodyHeight: number;
  lanes: LaneRow[];
}

export interface LayoutCard {
  stepId: string;
  label: string;
  bandId: string;
  laneId: string;
  laneName: string | null;
  stageId: string;
  stageName: string | null;
  variant: string | null;
  shape: SwimlaneShape;
  /** The lane or the stage is not stated in the source. */
  notStated: boolean;
  laneIndex: number;
  columnIndex: number;
  stackIndex: number;
  /** The whole card block: strip, box and source line. */
  x: number;
  y: number;
  width: number;
  height: number;
  /** The box that holds the label: what no line may cross (criterion C1). */
  box: Rect;
}

export type EdgeRoute = "vertical" | "same-stage" | "elbow" | "backward";

export interface LayoutEdge {
  key: string;
  from: string;
  to: string;
  kind: FlowKind;
  bandId: string;
  route: EdgeRoute;
  direction: "forward" | "backward";
  /** The corners of the line, from the first card to the second. */
  points: Point[];
  /** The line as an SVG path. */
  path: string;
  /** The arrowhead: three corners and the same as an SVG path. Filled for a forward flow, hollow
   * for a backward one. */
  head: { points: Point[]; path: string; filled: boolean };
  /** Where the remove button sits: the middle of the line's longest bend. */
  mid: Point;
}

export interface BackwardFlow {
  from: string;
  to: string;
  kind: FlowKind;
  fromStage: string | null;
  toStage: string | null;
  /** Whether the layout draws it (the drawBackward switch). It is listed either way. */
  drawn: boolean;
}

export interface UndrawnFlow {
  from: string;
  to: string;
  kind: FlowKind;
  reason: string;
}

export interface SwimlaneLayout {
  mode: SwimlaneMode;
  drawBackward: boolean;
  width: number;
  height: number;
  /** The one stage header at the top of the map, in pixels. */
  headerHeight: number;
  stageColumns: StageColumn[];
  bands: LayoutBand[];
  /** Reading order: band, lane, stage, stack position. */
  cards: LayoutCard[];
  /** Forward flows always; backward flows only when drawBackward. */
  edges: LayoutEdge[];
  /** Every flow that goes back to an earlier stage, drawn or not. */
  backward: BackwardFlow[];
  /** Every flow the layout could not place, with the reason. Nothing is dropped silently. */
  undrawn: UndrawnFlow[];
}

const G = SWIMLANE_GEOMETRY;

/** The height of the stage header: one line for short names, up to three for long ones. A name
 * longer than three lines is cut with an ellipsis, and the full name is the cell's title. */
export function stageHeaderHeight(names: readonly string[]): number {
  const longest = names.reduce((most, name) => Math.max(most, name.length), 0);
  const lines = Math.min(G.headerMaxLines, Math.max(1, Math.ceil(longest / G.headerCharsPerLine)));
  return G.headerHeight + (lines - 1) * G.headerLineHeight;
}

const normalise = (name: string): string => name.trim().replace(/\s+/g, " ").toLowerCase();

interface BandPlan {
  variant: string | null;
  label: string | null;
  steps: SwimlaneStep[];
  /** Lanes that are always listed in this band. */
  fixedLanes: SwimlaneLane[];
  mergeByName: boolean;
}

/** The variants in the order they first appear, lanes first, then steps. Null is not a variant. */
function variantsInOrder(input: SwimlaneInput): string[] {
  const seen: string[] = [];
  const add = (variant: string | null | undefined) => {
    if (variant !== null && variant !== undefined && !seen.includes(variant)) seen.push(variant);
  };
  input.lanes.forEach((lane) => add(lane.variant));
  input.steps.forEach((step) => add(step.variant));
  return seen;
}

function planBands(input: SwimlaneInput): BandPlan[] {
  if (input.mode === "union" || (input.mode === "single" && input.variant === undefined)) {
    return [
      {
        variant: null,
        label: null,
        steps: [...input.steps],
        fixedLanes: [...input.lanes],
        mergeByName: true,
      },
    ];
  }
  if (input.mode === "single") {
    const variant = input.variant ?? null;
    return [
      {
        variant,
        label: null,
        steps: input.steps.filter((step) => step.variant === variant),
        fixedLanes: input.lanes.filter(
          (lane) => (lane.variant ?? null) === variant && variant !== null,
        ),
        mergeByName: false,
      },
    ];
  }
  const named = variantsInOrder(input);
  const plans: BandPlan[] = named.map((variant) => ({
    variant,
    label: variant,
    steps: input.steps.filter((step) => step.variant === variant),
    fixedLanes: input.lanes.filter((lane) => lane.variant === variant),
    mergeByName: false,
  }));
  const unnamed = input.steps.filter((step) => step.variant === null);
  if (unnamed.length > 0 || named.length === 0) {
    plans.push({
      variant: null,
      label: VARIANT_NOT_NAMED,
      steps: unnamed,
      fixedLanes: [],
      mergeByName: false,
    });
  }
  // One band needs no header.
  if (plans.length === 1 && plans[0]) plans[0].label = null;
  return plans;
}

interface PlacedStep {
  step: SwimlaneStep;
  rowKey: string;
  columnIndex: number;
}

function arrowHead(tip: Point, dx: number, dy: number): { points: Point[]; path: string } {
  // (dx, dy) is the direction the arrow points. The base is arrowLength behind the tip.
  const bx = tip.x - dx * G.arrowLength;
  const by = tip.y - dy * G.arrowLength;
  const px = -dy * G.arrowHalfWidth;
  const py = dx * G.arrowHalfWidth;
  const points = [tip, { x: bx + px, y: by + py }, { x: bx - px, y: by - py }];
  const path = `M${points[0]?.x} ${points[0]?.y} L${points[1]?.x} ${points[1]?.y} L${points[2]?.x} ${points[2]?.y} Z`;
  return { points, path };
}

function linePath(points: Point[]): string {
  return points.map((p, index) => `${index === 0 ? "M" : "L"}${p.x} ${p.y}`).join(" ");
}

/** The columns a card occupies, in x, y (the prototype's script, kept as it is). */
function routeForward(
  a: LayoutCard,
  b: LayoutCard,
): Omit<LayoutEdge, "key" | "from" | "to" | "kind" | "bandId"> {
  const ar = a.x + G.cardWidth;
  const ay = a.y + G.stripHeight + G.boxHeight / 2;
  const br = b.x + G.cardWidth;
  const by = b.y + G.stripHeight + G.boxHeight / 2;
  if (a.columnIndex === b.columnIndex && a.laneIndex === b.laneIndex && b.y > a.y) {
    // Same cell: straight down from the bottom of the box to the top of the next box.
    const x = a.x + G.cardWidth / 2;
    const y1 = a.y + G.stripHeight + G.boxHeight;
    const y2 = b.y + G.stripHeight;
    const points = [
      { x, y: y1 },
      { x, y: y2 },
    ];
    return {
      route: "vertical",
      direction: "forward",
      points,
      path: linePath(points),
      head: { ...arrowHead({ x, y: y2 }, 0, 1), filled: true },
      mid: { x, y: (y1 + y2) / 2 },
    };
  }
  if (a.columnIndex === b.columnIndex) {
    // Same stage, another cell: out of the right side, along the gap, back into the right side.
    const x = ar + G.elbowOffset;
    const points = [
      { x: ar, y: ay },
      { x, y: ay },
      { x, y: by },
      { x: br, y: by },
    ];
    return {
      route: "same-stage",
      direction: "forward",
      points,
      path: linePath(points),
      head: { ...arrowHead({ x: br, y: by }, -1, 0), filled: true },
      mid: { x, y: (ay + by) / 2 },
    };
  }
  // Another stage: along to the middle between the two cards, then up or down, then into the left.
  const xm = ar + (b.x - ar) / 2;
  const points = [
    { x: ar, y: ay },
    { x: xm, y: ay },
    { x: xm, y: by },
    { x: b.x, y: by },
  ];
  return {
    route: "elbow",
    direction: "forward",
    points,
    path: linePath(points),
    head: { ...arrowHead({ x: b.x, y: by }, 1, 0), filled: true },
    mid: { x: xm, y: (ay + by) / 2 },
  };
}

/** A flow that goes back to an earlier stage: out of the bottom of the box, along under both
 * cards, up into the bottom of the other box. */
function routeBackward(
  a: LayoutCard,
  b: LayoutCard,
): Omit<LayoutEdge, "key" | "from" | "to" | "kind" | "bandId"> {
  const ax = a.x + G.cardWidth / 2;
  const bx = b.x + G.cardWidth / 2;
  const ay = a.y + G.stripHeight + G.boxHeight;
  const by = b.y + G.stripHeight + G.boxHeight;
  const run = Math.max(a.y, b.y) + G.cardHeight + G.backwardClearance;
  const points = [
    { x: ax, y: ay },
    { x: ax, y: run },
    { x: bx, y: run },
    { x: bx, y: by },
  ];
  return {
    route: "backward",
    direction: "backward",
    points,
    path: linePath(points),
    head: { ...arrowHead({ x: bx, y: by }, 0, -1), filled: false },
    mid: { x: (ax + bx) / 2, y: run },
  };
}

export function layoutSwimlane(input: SwimlaneInput): SwimlaneLayout {
  const plans = planBands(input);
  const laneById = new Map(input.lanes.map((lane) => [lane.id, lane]));
  const stageIndexById = new Map(input.stages.map((stage, index) => [stage.id, index]));
  const inLayoutSteps = plans.flatMap((plan) => plan.steps);

  // Columns are the same in every band: one per stage, and a trailing one when any step has none.
  const stageOf = (step: SwimlaneStep): number | null =>
    step.stageId === null ? null : (stageIndexById.get(step.stageId) ?? null);
  const needsStageColumn = inLayoutSteps.some((step) => stageOf(step) === null);
  const stageColumns: StageColumn[] = input.stages.map((stage, index) => ({
    id: stage.id,
    name: stage.name,
    left: G.labelColumn + index * G.stageColumn,
    width: G.stageColumn,
    notStated: false,
  }));
  if (needsStageColumn) {
    stageColumns.push({
      id: STAGE_NOT_STATED_ID,
      name: STAGE_NOT_STATED,
      left: G.labelColumn + input.stages.length * G.stageColumn,
      width: G.stageColumn,
      notStated: true,
    });
  }
  const width = G.labelColumn + stageColumns.length * G.stageColumn;
  const manyBands = plans.length > 1;

  const bands: LayoutBand[] = [];
  const cards: LayoutCard[] = [];
  const headerHeight = stageHeaderHeight(stageColumns.map((column) => column.name));
  let top = headerHeight;

  plans.forEach((plan, bandIndex) => {
    const bandId = `band-${bandIndex + 1}`;
    const labelHeight = manyBands ? G.bandLabelHeight : 0;
    const headerTop = top + labelHeight;
    const bodyTop = headerTop; // the stage header is above the first band, once

    // Lane rows: the lanes this band always lists, then any lane its steps use that is not listed.
    const rowKeyOfLane = (lane: SwimlaneLane): string =>
      plan.mergeByName ? `name:${normalise(lane.name)}` : `id:${lane.id}`;
    const rows: { key: string; lane: SwimlaneLane | null; laneIds: string[] }[] = [];
    const rowByKey = new Map<string, (typeof rows)[number]>();
    const addRow = (key: string, lane: SwimlaneLane | null, laneId: string | null) => {
      const existing = rowByKey.get(key);
      if (existing) {
        if (laneId !== null && !existing.laneIds.includes(laneId)) existing.laneIds.push(laneId);
        return existing;
      }
      const row = { key, lane, laneIds: laneId === null ? [] : [laneId] };
      rows.push(row);
      rowByKey.set(key, row);
      return row;
    };
    plan.fixedLanes.forEach((lane) => addRow(rowKeyOfLane(lane), lane, lane.id));
    const placed: PlacedStep[] = [];
    let needsNotStatedRow = false;
    for (const step of plan.steps) {
      const lane = step.laneId === null ? undefined : laneById.get(step.laneId);
      let rowKey: string;
      if (!lane) {
        needsNotStatedRow = true;
        rowKey = ROLE_NOT_STATED_ID;
      } else {
        rowKey = rowKeyOfLane(lane);
        addRow(rowKey, lane, lane.id);
      }
      const stage = stageOf(step);
      placed.push({ step, rowKey, columnIndex: stage ?? input.stages.length });
    }
    if (needsNotStatedRow) addRow(ROLE_NOT_STATED_ID, null, null);
    // The trailing row stays last whatever order it was found in.
    rows.sort(
      (a, b) => Number(a.key === ROLE_NOT_STATED_ID) - Number(b.key === ROLE_NOT_STATED_ID),
    );

    // Stack the cards of each cell in input order; a lane is as tall as its tallest cell.
    const stackOf = new Map<string, number>();
    const stackIndexOf = new Map<PlacedStep, number>();
    const rowStack = new Map<string, number>();
    for (const item of placed) {
      const cell = `${item.rowKey}|${item.columnIndex}`;
      const index = stackOf.get(cell) ?? 0;
      stackOf.set(cell, index + 1);
      stackIndexOf.set(item, index);
      rowStack.set(item.rowKey, Math.max(rowStack.get(item.rowKey) ?? 0, index + 1));
    }

    const lanes: LaneRow[] = [];
    let laneTop = bodyTop;
    rows.forEach((row) => {
      const stack = rowStack.get(row.key) ?? 0;
      const slots = Math.max(stack, 1);
      const height = G.lanePadding * 2 + slots * G.cardHeight + (slots - 1) * G.gap;
      const notStated = row.key === ROLE_NOT_STATED_ID;
      lanes.push({
        id: notStated ? ROLE_NOT_STATED_ID : (row.lane?.id ?? row.key),
        laneIds: row.laneIds,
        name: notStated ? ROLE_NOT_STATED : (row.lane?.name ?? ""),
        variant: row.lane?.variant ?? null,
        top: laneTop,
        height,
        stack,
        notStated,
      });
      laneTop += height;
    });
    const rowIndexByKey = new Map(rows.map((row, index) => [row.key, index]));
    const bodyHeight = laneTop - bodyTop;

    placed.forEach((item) => {
      const laneIndex = rowIndexByKey.get(item.rowKey) ?? 0;
      const lane = lanes[laneIndex];
      if (!lane) return;
      const stackIndex = stackIndexOf.get(item) ?? 0;
      const column = stageColumns[item.columnIndex];
      const x =
        G.labelColumn + item.columnIndex * G.stageColumn + (G.stageColumn - G.cardWidth) / 2;
      const y = lane.top + G.lanePadding + stackIndex * (G.cardHeight + G.gap);
      const stageNotStated = column?.notStated ?? true;
      cards.push({
        stepId: item.step.id,
        label: item.step.label,
        bandId,
        laneId: lane.id,
        laneName: lane.notStated ? null : lane.name,
        stageId: column?.id ?? STAGE_NOT_STATED_ID,
        stageName: stageNotStated ? null : (column?.name ?? null),
        variant: item.step.variant,
        shape: item.step.shape,
        notStated: lane.notStated || stageNotStated,
        laneIndex,
        columnIndex: item.columnIndex,
        stackIndex,
        x,
        y,
        width: G.cardWidth,
        height: G.cardHeight,
        box: { x, y: y + G.stripHeight, width: G.cardWidth, height: G.boxHeight },
      });
    });

    const height = labelHeight + bodyHeight;
    bands.push({
      id: bandId,
      variant: plan.variant,
      label: plan.label,
      top,
      height,
      labelHeight,
      headerTop,
      headerHeight: 0,
      bodyTop,
      bodyHeight,
      lanes,
    });
    top += height;
  });

  // Reading order: band, lane, stage, stack position.
  cards.sort(
    (a, b) =>
      a.bandId.localeCompare(b.bandId, undefined, { numeric: true }) ||
      a.laneIndex - b.laneIndex ||
      a.columnIndex - b.columnIndex ||
      a.stackIndex - b.stackIndex,
  );

  // Flows.
  const cardByStep = new Map(cards.map((card) => [card.stepId, card]));
  const knownSteps = new Set(input.steps.map((step) => step.id));
  const edges: LayoutEdge[] = [];
  const backward: BackwardFlow[] = [];
  const undrawn: UndrawnFlow[] = [];
  const seen = new Set<string>();
  for (const flow of input.flows) {
    const key = `${flow.from}>${flow.to}`;
    const refuse = (reason: string) =>
      undrawn.push({ from: flow.from, to: flow.to, kind: flow.kind, reason });
    if (flow.from === flow.to) {
      refuse("The flow runs from a step to itself.");
      continue;
    }
    if (seen.has(key)) {
      refuse("The same flow is listed twice; the first is drawn.");
      continue;
    }
    const ends: [string, string][] = [
      ["from", flow.from],
      ["to", flow.to],
    ];
    const missing = ends.find(([, id]) => !cardByStep.has(id));
    if (missing) {
      const [end, id] = missing;
      refuse(
        knownSteps.has(id)
          ? `The ${end} step ${id} is not in this view (it is in another variant).`
          : `The ${end} step ${id} is not a step of this process.`,
      );
      continue;
    }
    const a = cardByStep.get(flow.from);
    const b = cardByStep.get(flow.to);
    if (!a || !b) continue;
    if (a.bandId !== b.bandId) {
      refuse("The two steps are in different variants, so the flow cannot be drawn between them.");
      continue;
    }
    seen.add(key);
    const goesBack = b.columnIndex < a.columnIndex;
    if (goesBack) {
      backward.push({
        from: flow.from,
        to: flow.to,
        kind: flow.kind,
        fromStage: a.stageName,
        toStage: b.stageName,
        drawn: input.drawBackward,
      });
      if (!input.drawBackward) continue;
    }
    const route = goesBack ? routeBackward(a, b) : routeForward(a, b);
    edges.push({ key, from: flow.from, to: flow.to, kind: flow.kind, bandId: a.bandId, ...route });
  }

  return {
    mode: input.mode,
    drawBackward: input.drawBackward,
    width,
    height: top,
    headerHeight,
    stageColumns,
    bands,
    cards,
    edges,
    backward,
    undrawn,
  };
}
