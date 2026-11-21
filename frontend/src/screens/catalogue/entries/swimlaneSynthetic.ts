// Synthetic data for the swimlane catalogue entry and the V7 checkpoint (plan section 7). Seeded and
// deterministic. It is NOT BASF data and not BASF-shaped: the wording is an invented loan procedure,
// the topology is a random walk over a seeded generator, and a pass on it shows how the layout
// engine behaves on synthetic data, nothing more (A6).
import type { StepBadgeSpec } from "../../../ui/StepBadge/StepBadge";
import type {
  SwimlaneFlow,
  SwimlaneLane,
  SwimlaneStage,
  SwimlaneStep,
} from "../../../ui/Swimlane/layoutSwimlane";
import type { SwimlaneStepInfo } from "../../../ui/Swimlane/Swimlane";

export type SyntheticShape = "one-band" | "three-bands";

export interface SyntheticSwimlane {
  stages: SwimlaneStage[];
  lanes: SwimlaneLane[];
  steps: SwimlaneStep[];
  flows: SwimlaneFlow[];
  /** What each card shows besides its label: source line and badges. */
  info: Record<string, SwimlaneStepInfo>;
  /** How many flows were made to point back to an earlier stage. */
  backwardMade: number;
}

export const SYNTHETIC_SEED = 20261121;

/** A small seeded generator (mulberry32). The same seed always gives the same data. */
function seeded(seed: number): { next: () => number; int: (below: number) => number } {
  let state = seed >>> 0;
  const next = (): number => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  return { next, int: (below) => Math.floor(next() * below) };
}

const STAGE_NAMES = ["Apply", "Check", "Assess", "Approve", "Release", "Close"];

const ROLE_NAMES = [
  "Applicant",
  "Front desk clerk",
  "Loan officer",
  "Credit analyst",
  "Risk reviewer",
  "Branch manager",
  "Legal clerk",
  "Valuer",
  "Insurance agent",
  "Records clerk",
  "Cashier",
  "Compliance officer",
  "Equipment supplier",
  "Guarantor",
  "Underwriter",
  "Collections clerk",
  "Finance controller",
  "Customer care agent",
  "Document scanner",
  "Audit clerk",
  "Treasury clerk",
  "Regional director",
  "Notary",
  "Systems clerk",
];

const VERBS = [
  "Receive",
  "Check",
  "Record",
  "Review",
  "Approve",
  "Sign",
  "Send",
  "File",
  "Confirm",
  "Update",
  "Schedule",
  "Issue",
];

const OBJECTS = [
  "the loan application",
  "the identity papers",
  "the credit report",
  "the equipment request",
  "the signed agreement",
  "the payment schedule",
  "the guarantor form",
  "the collateral valuation",
  "the disbursement note",
  "the closing letter",
];

const TAILS = [
  "",
  "",
  "",
  " and tell the applicant",
  " before the next review",
  " against the price list",
];

const VARIANT_NAMES = ["Small loan", "Equipment loan", "Renewal"];

const SOURCES = ["S1", "S2", "S3", "S4"];

/** The stage of step i of n: non-decreasing, so only the flows made to go back ever go back. */
function stageOf(i: number, n: number, shift: number): number {
  return Math.min(
    STAGE_NAMES.length - 1,
    Math.floor(((i + shift) * STAGE_NAMES.length) / (n + shift)),
  );
}

function labelOf(i: number, random: { int: (below: number) => number }): string {
  const verb = VERBS[random.int(VERBS.length)] ?? "Check";
  const object = OBJECTS[random.int(OBJECTS.length)] ?? "the loan application";
  const tail = TAILS[random.int(TAILS.length)] ?? "";
  return `${verb} ${object}${tail} (${i + 1})`;
}

/**
 * One group of steps: n steps in order, one flow from each step (to its successor, and every tenth
 * flow back to a step of an earlier stage). The flow of the last step is a flow back when n is a
 * multiple of ten, and absent otherwise.
 */
function group(
  prefix: string,
  n: number,
  shift: number,
  lanes: SwimlaneLane[],
  variant: string | null,
  random: ReturnType<typeof seeded>,
): {
  steps: SwimlaneStep[];
  flows: SwimlaneFlow[];
  info: Record<string, SwimlaneStepInfo>;
  back: number;
} {
  const steps: SwimlaneStep[] = [];
  const info: Record<string, SwimlaneStepInfo> = {};
  const stages = Array.from({ length: n }, (_, i) => stageOf(i, n, shift));
  for (let i = 0; i < n; i += 1) {
    const id = `${prefix}${String(i + 1).padStart(2, "0")}`;
    const lane = lanes[random.int(lanes.length)];
    steps.push({
      id,
      label: labelOf(i, random),
      laneId: lane?.id ?? null,
      stageId: `s-${(stages[i] ?? 0) + 1}`,
      variant,
      shape: i === 0 ? "start" : i % 23 === 22 ? "added" : "normal",
    });
  }
  const flows: SwimlaneFlow[] = [];
  let back = 0;
  for (let k = 1; k <= n; k += 1) {
    const from = steps[k - 1];
    if (!from) continue;
    const fromStage = stages[k - 1] ?? 0;
    if (k % 10 === 0 && fromStage > 0) {
      const earlier = steps.filter((_, j) => (stages[j] ?? 0) < fromStage);
      const target = earlier[random.int(earlier.length)];
      if (target) {
        flows.push({ from: from.id, to: target.id, kind: k % 20 === 0 ? "added" : "stated" });
        back += 1;
      }
    } else if (k < n) {
      const to = steps[k];
      if (to) flows.push({ from: from.id, to: to.id, kind: k % 17 === 0 ? "added" : "stated" });
    }
  }
  // Badges and source lines. A handover is a flow between two different roles.
  const laneOf = new Map(steps.map((step) => [step.id, step.laneId]));
  let handover = 0;
  let open = 0;
  steps.forEach((step, i) => {
    const badges: StepBadgeSpec[] = [];
    const out = flows.find((flow) => flow.from === step.id);
    if (out && laneOf.get(out.to) !== step.laneId) {
      handover += 1;
      badges.push({ kind: "handover", label: `H${handover}` });
    }
    if (i % 13 === 5) {
      open += 1;
      badges.push({ kind: "open-item", id: `U-${String(open).padStart(2, "0")}` });
    }
    if (i % 9 === 4) badges.push({ kind: "review" });
    if (i % 17 === 8) badges.push({ kind: "edited" });
    if (i % 19 === 11) badges.push({ kind: "to-check" });
    info[step.id] = {
      source:
        step.shape === "added"
          ? null
          : `${SOURCES[i % SOURCES.length]}, page ${1 + ((i * 7) % 40)}`,
      badges,
    };
  });
  return { steps, flows, info, back };
}

/**
 * ONE band: 90 steps, 24 lanes, 6 stages, one flow per step in order, 9 of them back to an earlier
 * stage. THREE bands: 3 variants of 30 steps each, 8 lanes each, 3 flows back in each, so 9 in all.
 * Step ids are SY-01 and so on, never ST-, so no one mistakes them for recorded steps.
 */
export function syntheticSwimlane(shape: SyntheticShape, seed = SYNTHETIC_SEED): SyntheticSwimlane {
  const random = seeded(seed);
  const stages: SwimlaneStage[] = STAGE_NAMES.map((name, index) => ({
    id: `s-${index + 1}`,
    name: `Stage ${index + 1}: ${name}`,
  }));
  if (shape === "one-band") {
    const lanes: SwimlaneLane[] = ROLE_NAMES.map((name, index) => ({
      id: `l-${index + 1}`,
      name,
    }));
    const made = group("SY-", 90, 8, lanes, null, random);
    return {
      stages,
      lanes,
      steps: made.steps,
      flows: made.flows,
      info: made.info,
      backwardMade: made.back,
    };
  }
  const lanes: SwimlaneLane[] = [];
  const steps: SwimlaneStep[] = [];
  const flows: SwimlaneFlow[] = [];
  const info: Record<string, SwimlaneStepInfo> = {};
  let backwardMade = 0;
  VARIANT_NAMES.forEach((variant, v) => {
    const own: SwimlaneLane[] = ROLE_NAMES.slice(v * 8, v * 8 + 8).map((name, index) => ({
      id: `l-${v + 1}-${index + 1}`,
      name,
      variant,
    }));
    lanes.push(...own);
    const made = group(`SY${v + 1}-`, 30, 0, own, variant, random);
    steps.push(...made.steps);
    flows.push(...made.flows);
    Object.assign(info, made.info);
    backwardMade += made.back;
  });
  return { stages, lanes, steps, flows, info, backwardMade };
}
