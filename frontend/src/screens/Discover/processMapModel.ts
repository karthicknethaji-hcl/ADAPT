// What the Process Map shows, derived from the stored findings (spec 05 DIS-10 to DIS-19; M5 plan
// sections 2 and 4). Pure functions: no count, handover or flag is worked out here that the backend
// already worked out, and a blank is never made up ("Not recorded", FND-06). Layout is the layout
// engine's; this only feeds it and words what comes out.
import type { ApprovalView, DiscoverState } from "../../api/discover";
import type {
  DiscoverFindings,
  MapFlow,
  MapHandover,
  MapStep,
  OpenItem,
} from "../../api/discoverMap";
import {
  NOT_RECORDED,
  ROLE_NOT_STATED,
  STAGE_NOT_STATED,
  VARIANT_NOT_NAMED,
  type StepBadgeSpec,
  type SwimlaneFlow,
  type SwimlaneInput,
  type SwimlaneLayout,
  type SwimlaneStep,
  type SwimlaneStepInfo,
} from "../../ui";
import { nextVersion } from "../Frame/frameModel";
import { plural } from "./discoverModel";

export type ProcessView = "swim" | "control" | "hand";

export const PROCESS_VIEWS = [
  { value: "swim", label: "Swimlane" },
  { value: "control", label: "Control Points" },
  { value: "hand", label: "Handovers" },
] as const satisfies readonly { value: ProcessView; label: string }[];

// --- the variant select ---------------------------------------------------------------------

/** The value of the "All variants" option, and of the option for steps that name no variant. */
export const ALL_VARIANTS = "all";
export const NOT_NAMED_VARIANT = "none";
const VARIANT_PREFIX = "v:";

export const variantValue = (variant: string): string => `${VARIANT_PREFIX}${variant}`;

/** The variant a select value stands for: undefined for "All variants", null for no variant named. */
export function variantOfValue(value: string): string | null | undefined {
  if (value === ALL_VARIANTS) return undefined;
  if (value === NOT_NAMED_VARIANT) return null;
  return value.startsWith(VARIANT_PREFIX) ? value.slice(VARIANT_PREFIX.length) : undefined;
}

/** The options of the Variant select: "All variants", each variant as recorded (a code such as CW is
 * never given a name), and "Not named in source" when some steps name none while others do. */
export function variantOptions(findings: DiscoverFindings): { value: string; label: string }[] {
  const options = [{ value: ALL_VARIANTS, label: "All variants" }];
  for (const variant of findings.variants) {
    options.push({ value: variantValue(variant), label: variant });
  }
  if (findings.variants.length > 0 && findings.steps.some((step) => step.variant === null)) {
    options.push({ value: NOT_NAMED_VARIANT, label: VARIANT_NOT_NAMED });
  }
  return options;
}

// --- feeding the layout engine --------------------------------------------------------------

/** A step is on the map's flows unless it is rejected (a rejected step takes no flow). */
const flowsOn = (findings: DiscoverFindings): MapFlow[] => {
  const rejected = new Set(findings.steps.filter((step) => step.rejected).map((step) => step.id));
  return findings.flows.filter(
    (flow) => !flow.removed && !rejected.has(flow.from_id) && !rejected.has(flow.to_id),
  );
};

/**
 * The ids of the steps that begin a sequence: not added by a person, not rejected, with no flow
 * coming in and at least one going out. They are drawn as a pill (the prototype's start step). [P]
 * The state does not say which step starts a flow, so this is read from the flows.
 */
export function startIds(findings: DiscoverFindings): ReadonlySet<string> {
  const flows = flowsOn(findings);
  const incoming = new Set(flows.map((flow) => flow.to_id));
  const outgoing = new Set(flows.map((flow) => flow.from_id));
  return new Set(
    findings.steps
      .filter(
        (step) =>
          !step.added_by_person &&
          !step.rejected &&
          !incoming.has(step.id) &&
          outgoing.has(step.id),
      )
      .map((step) => step.id),
  );
}

/** What `layoutSwimlane` needs, for All variants (one band per variant) or for one variant. Backward
 * flows are not drawn in this version: they are counted in the legend and listed in Details (R13). */
export function layoutInput(
  findings: DiscoverFindings,
  variant: string | null | undefined,
): SwimlaneInput {
  const starts = startIds(findings);
  const steps: SwimlaneStep[] = findings.steps.map((step) => ({
    id: step.id,
    label: step.label,
    laneId: step.lane_id,
    stageId: step.stage_id,
    variant: step.variant,
    shape: step.added_by_person ? "added" : starts.has(step.id) ? "start" : "normal",
  }));
  const flows: SwimlaneFlow[] = flowsOn(findings).map((flow) => ({
    from: flow.from_id,
    to: flow.to_id,
    kind: flow.kind === "added" ? "added" : "stated",
  }));
  return {
    stages: findings.stages,
    lanes: findings.lanes.map((lane) => ({ id: lane.id, name: lane.name, variant: lane.variant })),
    steps,
    flows,
    mode: variant === undefined ? "bands" : "single",
    variant,
    drawBackward: false,
  };
}

/** The badges on a step's card, in the prototype's order: open item, handover, Review, Edited. A
 * rejected step gets its Rejected badge from the card itself. */
export function badgesOf(step: MapStep): StepBadgeSpec[] {
  const badges: StepBadgeSpec[] = [];
  const openItem = step.open_item_ids[0];
  if (openItem !== undefined) badges.push({ kind: "open-item", id: openItem });
  if (step.handover !== null) badges.push({ kind: "handover", label: step.handover });
  if (step.needs_review && !step.rejected) badges.push({ kind: "review" });
  if (step.edited && !step.rejected) badges.push({ kind: "edited" });
  return badges;
}

export function stepInfo(findings: DiscoverFindings): Record<string, SwimlaneStepInfo> {
  const info: Record<string, SwimlaneStepInfo> = {};
  for (const step of findings.steps) {
    info[step.id] = { source: step.source_line, badges: badgesOf(step) };
  }
  return info;
}

export const rejectedIds = (findings: DiscoverFindings): ReadonlySet<string> =>
  new Set(findings.steps.filter((step) => step.rejected).map((step) => step.id));

/** The steps a person should look at, in reading order (band, lane, stage, stack). */
export function reviewOrder(layout: SwimlaneLayout, findings: DiscoverFindings): string[] {
  const needing = new Set(
    findings.steps.filter((step) => step.needs_review && !step.rejected).map((step) => step.id),
  );
  return layout.cards.filter((card) => needing.has(card.stepId)).map((card) => card.stepId);
}

/** The step Review Next goes to: the one after the selected step in the order, wrapping to the
 * first; the first when none is selected or the selected one needs no review. Null when none. */
export function nextToReview(order: readonly string[], selectedId: string | null): string | null {
  if (order.length === 0) return null;
  const at = selectedId === null ? -1 : order.indexOf(selectedId);
  return order[(at + 1) % order.length] ?? null;
}

// --- the legend -----------------------------------------------------------------------------

/** "Showing all variants. Variants found: CW, HW." or, with none named, "No variant is named in the
 * sources." The names come from the data and nothing here invents one. */
export function legendLead(findings: DiscoverFindings, variant: string | null | undefined): string {
  const shown =
    variant === undefined
      ? "Showing all variants."
      : variant === null
        ? `Showing the steps with ${VARIANT_NOT_NAMED.toLowerCase()}.`
        : `Showing the variant ${variant}.`;
  const found =
    findings.variants.length === 0
      ? "No variant is named in the sources."
      : `Variants found: ${findings.variants.join(", ")}.`;
  return `${shown} ${found}`;
}

/** The sentences after the arrow kinds: how to connect, what the badges mean, and what the map could
 * not place, so nothing is dropped silently. */
export function legendTail(findings: DiscoverFindings, layout: SwimlaneLayout): string {
  const parts = [
    "Hover a step and use its round buttons to connect it to a next or previous step.",
    "Amber badge: an open item. Purple badge: a handover to another role.",
    "“Review”: a step that needs your attention.",
  ];
  if (layout.undrawn.length > 0) {
    parts.push(`${plural(layout.undrawn.length, "flow", "flows")} could not be placed on the map.`);
  }
  if (findings.unresolved_flows > 0) {
    parts.push(
      `${plural(findings.unresolved_flows, "flow", "flows")} join steps the map cannot place together.`,
    );
  }
  return parts.join(" ");
}

// --- the tables -----------------------------------------------------------------------------

export const laneName = (findings: DiscoverFindings, laneId: string | null): string =>
  laneId === null
    ? ROLE_NOT_STATED
    : (findings.lanes.find((lane) => lane.id === laneId)?.name ?? NOT_RECORDED);

export const stageName = (findings: DiscoverFindings, stageId: string | null): string =>
  stageId === null
    ? STAGE_NOT_STATED
    : (findings.stages.find((stage) => stage.id === stageId)?.name ?? NOT_RECORDED);

const stepOf = (findings: DiscoverFindings, id: string): MapStep | undefined =>
  findings.steps.find((step) => step.id === id);

const inVariant = (variant: string | null, chosen: string | null | undefined): boolean =>
  chosen === undefined || variant === chosen;

export interface ControlRow {
  id: string;
  /** The step's description. */
  label: string;
  role: string;
  stage: string;
  source: string;
  /** The recorded control paths that list this step, when there are any. */
  paths: string[];
}

/** The Control Points table: each step recorded or confirmed as a control point, as the state gives
 * them. A person's No removes a step from the list; the state already reflects that. */
export function controlRows(
  findings: DiscoverFindings,
  variant: string | null | undefined,
): ControlRow[] {
  const rows: ControlRow[] = [];
  for (const point of findings.control_points) {
    if (!inVariant(point.variant, variant)) continue;
    const step = stepOf(findings, point.step_id);
    if (step === undefined) continue;
    rows.push({
      id: step.id,
      label: step.label,
      role: laneName(findings, step.lane_id),
      stage: stageName(findings, step.stage_id),
      source: step.source_line,
      paths: point.path_names,
    });
  }
  return rows;
}

export interface HandoverRow {
  key: string;
  /** H1, H2: they restart for each variant. */
  id: string;
  variant: string;
  fromRole: string;
  toRole: string;
  /** "ST-02 Identify hazards, then ST-03 Review the plan". */
  steps: string;
  /** The step the row selects: the one the handover starts from. */
  stepId: string;
  source: string;
  backward: boolean;
}

function handoverRow(findings: DiscoverFindings, handover: MapHandover): HandoverRow {
  const from = stepOf(findings, handover.from_step);
  const to = stepOf(findings, handover.to_step);
  const text = (id: string, step: MapStep | undefined) =>
    step === undefined ? id : `${id} ${step.label}`;
  return {
    key: `${handover.variant ?? ""}|${handover.id}|${handover.from_step}|${handover.to_step}`,
    id: handover.id,
    variant: handover.variant ?? VARIANT_NOT_NAMED,
    fromRole: laneName(findings, handover.from_lane),
    toRole: laneName(findings, handover.to_lane),
    steps: `${text(handover.from_step, from)}, then ${text(handover.to_step, to)}`,
    stepId: handover.from_step,
    source: from?.source_line ?? NOT_RECORDED,
    backward: handover.backward,
  };
}

/** The Handovers table, from the computed handovers (R3). Numbers restart per variant. */
export function handoverRows(
  findings: DiscoverFindings,
  variant: string | null | undefined,
): HandoverRow[] {
  return findings.handovers
    .filter((handover) => inVariant(handover.variant, variant))
    .map((handover) => handoverRow(findings, handover));
}

// --- approval (R6) --------------------------------------------------------------------------

/** Beside the Variant list while no source names a variant: the list has nothing to choose from,
 * so it is off and says why (M5 end-to-end check, O8). */
export const NO_VARIANT_NAMED = "No variant is named in the sources.";

export const APPROVE_LABEL = "Approve Process Map Baseline";

/** The one sentence for a change to an approved Process Map: the backend's own, shown beside every
 * control that is off and in every refusal, so the screen never words it a second way (M5
 * end-to-end check, O7). */
export const frozenReason = (version: string): string =>
  `Process Map baseline approved. Version ${version} is frozen. Open version ${nextVersion(version)} to change it.`;

export interface ProcessFootModel {
  /** What the foot says at the left. */
  hint: string;
  /** Approve is offered at all (not while the baseline is frozen). */
  approveShown: boolean;
  approveEnabled: boolean;
}

/** The foot of the findings screen. Approve waits for the backend's say (every image-read step
 * checked, a map, a baseline: `can_approve`), and the foot says what is waiting: how many image-read
 * steps need a spot-check, with the word on the card, "Review", or the backend's own reason. After
 * approval the foot says what is frozen and offers nothing; it never says Discover is approved. */
export function processFoot(state: DiscoverState): ProcessFootModel {
  const { approval, approval_blockers: blockers } = state;
  if (state.phase.approved) {
    return {
      hint:
        approval.footer ??
        `Process Map baseline approved. Version ${state.phase.version} is frozen.`,
      approveShown: false,
      approveEnabled: false,
    };
  }
  const clauses: string[] = [];
  if (approval.draft && approval.footer !== null) clauses.push(approval.footer);
  if (blockers.other !== null) {
    clauses.push(blockers.other);
  } else if (blockers.unchecked_image_steps > 0) {
    clauses.push(
      `${plural(blockers.unchecked_image_steps, "image-read step needs", "image-read steps need")} a spot-check before approval. Select a step marked “Review”.`,
    );
  } else if (!approval.draft) {
    clauses.push(`Approving freezes version ${state.phase.version} of the Process Map.`);
  }
  return { hint: clauses.join(" "), approveShown: true, approveEnabled: state.can_approve };
}

const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);

/** The note that says what the approval froze and what this version does not hold. */
export function frozenText(approval: ApprovalView): string {
  const head = `Version ${approval.version} of the Process Map is frozen.`;
  const frozen = approval.frozen.length > 0 ? ` Frozen: ${approval.frozen.join("; ")}.` : "";
  const notBuilt =
    approval.not_built.length > 0
      ? ` ${capital(approval.not_built_text)}: ${approval.not_built.join(", ")}.`
      : "";
  return `${head}${frozen}${notBuilt}`;
}

/** The dialog before Approve (M5 end-to-end check, O6): what is frozen, what is not built in this
 * version, that a later change opens the next version, and that the approval cannot be undone. It
 * is worded from the backend's own lists and never says Discover is approved. The dialog adds "This
 * cannot be undone." after this effect. */
export function approveWords(approval: ApprovalView): { title: string; effect: string } {
  const version = approval.version;
  const frozen =
    approval.frozen.length > 0 ? ` What is frozen: ${approval.frozen.join("; ")}.` : "";
  const notBuilt =
    approval.not_built.length > 0
      ? ` ${capital(approval.not_built_text)}: ${approval.not_built.join(", ")}.`
      : "";
  return {
    title: `Approve version ${version} of the Process Map?`,
    effect: `Approving freezes version ${version} of the Process Map.${frozen}${notBuilt} A later change opens version ${nextVersion(version)}, and version ${version} stays as it is. Opening version ${nextVersion(version)} is the only way to change what is frozen.`,
  };
}

/** The open items of one step, for its Details. */
export const openItemsOf = (findings: DiscoverFindings, stepId: string): OpenItem[] =>
  findings.open_items.filter((item) => item.step_id === stepId);

/** The tables' empty words: plain words, never 0. */
export const NONE_FOUND = "None found";
