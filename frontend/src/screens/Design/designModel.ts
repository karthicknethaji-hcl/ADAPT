// What the Design and validate screens decide from the state the backend sends (spec 06). Nothing here
// adds anything up that the backend counts: the chip counts, the "10 requirements, 4 with a
// disposition" line, the gate and the Stale reasons are the backend's. What is worked out here is
// which step is open, what the filters show, how a stage is told to the person and the wording of
// the foot. A blank is null and reads "Not recorded" (non-negotiable 1).
import { ApiError } from "../../api/client";
import type {
  DesignLine,
  DesignRun,
  DesignState,
  StageKey,
  StageTiming,
  TargetProfile,
} from "../../api/design";
import { NOT_RECORDED, type ChipVariant } from "../../ui";
import type { StepNavStep } from "../../ui";

// --- the three steps ----------------------------------------------------------------------------

export type DesignStep = 1 | 2 | 3;

export const STEP_LABELS = [
  "Target Solution",
  "Target Documents",
  "Fit-Gap and Requirements",
] as const;

/** A run that is going now. */
export function isRunning(state: DesignState): boolean {
  return state.run?.status === "running" || state.run?.status === "cancelling";
}

/** The step the screen opens on: no target, the target choice; a target and no fit-gap, the target
 * documents; a fit-gap made (or a fit-gap run on its way, or one that ended without a result), the
 * fit-gap itself. */
export function defaultStep(state: DesignState): DesignStep {
  if (state.run_kind === "fitgap" && state.run !== null) return 3;
  if (state.generated !== null || state.lines.some((line) => line.disposition !== null)) return 3;
  if (state.target !== null) return 2;
  return 1;
}

/** The steps of the header. A step before the open one is done, and so are the later ones once the
 * fit-gap was made; a done step is a button back to its screen. The one open is current. */
export function phaseSteps(
  state: DesignState,
  current: DesignStep,
  onOpen: (step: DesignStep) => void,
  disabled: boolean,
): StepNavStep[] {
  return STEP_LABELS.map((label, index) => {
    const step = (index + 1) as DesignStep;
    if (step === current) return { label, state: "current", disabled };
    const done = step < current || (step > 1 && state.generated !== null);
    return {
      label,
      state: done ? "done" : "upcoming",
      onSelect: done ? () => onOpen(step) : undefined,
      disabled,
    };
  });
}

export const statusWords = (state: DesignState): string =>
  state.phase.chip.trim() === "" ? "In Progress" : state.phase.chip;

/** The Stale sentence: the backend's reasons, as written. */
export const staleText = (reasons: readonly string[]): string =>
  reasons.length === 0 ? "Something this fit-gap rests on has changed." : reasons.join(" ");

// --- step 1 -------------------------------------------------------------------------------------

export const DEPLOYMENTS = ["Not Decided", "Cloud", "On-Premises", "Hybrid"] as const;
export const STANDS = ["Already in Use", "Selected", "Shortlisted"] as const;

export const NOT_NAMED_NOTE =
  "A kind of solution, not a named product. Use Yes, I Have One to describe a product.";

export type TargetChoice = "have" | "suggest";

export function choiceOf(target: TargetProfile | null): TargetChoice | null {
  if (target === null) return null;
  return target.chosen_from === "suggestion" ? "suggest" : "have";
}

/** The suggested product the saved target came from, as its pick id, when it can be found. */
export function pickedOf(state: DesignState): string | null {
  const { target, suggestions } = state;
  if (target === null || target.chosen_from !== "suggestion" || suggestions === null) return null;
  for (const category of suggestions.categories) {
    if (target.category !== null && category.category !== target.category) continue;
    for (const product of category.products) {
      if (product.vendor === target.vendor && product.product === target.product) {
        return product.pick_id;
      }
    }
  }
  return null;
}

/** "Vendor Product", as the prototype writes the target in its foot; null until both are given. */
export function typedLabel(vendor: string, product: string): string | null {
  const words = [vendor.trim(), product.trim()];
  return words[0] === "" || words[1] === "" ? null : words.join(" ");
}

/** "Fieldgate Systems, Cloud (a product)": who sells it, how it is deployed, what kind it is. */
export function productAside(product: {
  vendor: string | null;
  deployment: string;
  solution_kind: string;
}): string {
  return [product.vendor, product.deployment]
    .filter((part): part is string => part !== null && part.trim() !== "")
    .join(", ")
    .concat(product.solution_kind.trim() === "" ? "" : ` (${product.solution_kind})`);
}

// --- step 2 -------------------------------------------------------------------------------------

export const plural = (count: number, one: string, many: string): string =>
  `${count} ${count === 1 ? one : many}`;

export const NO_DOCUMENTS_HINT = "No target documents added. Every line will read “Not Evidenced”.";

export function documentsHint(state: DesignState): string {
  if (state.cannot_run_reason !== null) return state.cannot_run_reason;
  return state.documents.length === 0
    ? NO_DOCUMENTS_HINT
    : `${plural(state.documents.length, "target document", "target documents")} added.`;
}

// --- step 3: filters ----------------------------------------------------------------------------

export const DISPOSITIONS = [
  "Standard Fit",
  "Configurable",
  "Local Process Change",
  "Unsupported",
  "Not Evidenced",
] as const;
export const GAP_TYPES = [
  "Process",
  "Compliance or Control",
  "Feature",
  "Migration Blocker",
  "None",
] as const;
/** The dispositions that cite target units and the exact words that show them (DSV-22). */
export const CITING: readonly string[] = [
  "Standard Fit",
  "Configurable",
  "Local Process Change",
  "Unsupported",
];

export const DISPOSITION_VARIANT: Record<string, ChipVariant> = {
  "Standard Fit": "green",
  Configurable: "green",
  "Local Process Change": "amber",
  Unsupported: "red",
  "Not Evidenced": "neutral",
};

export const dispositionVariant = (word: string | null): ChipVariant =>
  word === null ? "neutral" : (DISPOSITION_VARIANT[word] ?? "neutral");

/** The value of the chip that filters to lines with no recorded disposition. */
export const NO_DISPOSITION = "Not Recorded";
export const ALL_GAP_TYPES = "all";
export const ALL_REQUIREMENTS = "all";

export interface LineFilters {
  query: string;
  dispositions: readonly string[];
  gapType: string;
}

export const NO_FILTERS: LineFilters = { query: "", dispositions: [], gapType: ALL_GAP_TYPES };

export function filtersOn(filters: LineFilters): boolean {
  return (
    filters.query.trim() !== "" ||
    filters.dispositions.length > 0 ||
    filters.gapType !== ALL_GAP_TYPES
  );
}

const matches = (haystack: readonly (string | null)[], query: string): boolean => {
  const needle = query.trim().toLowerCase();
  return needle === "" || haystack.some((part) => (part ?? "").toLowerCase().includes(needle));
};

export function linesShown(lines: readonly DesignLine[], filters: LineFilters): DesignLine[] {
  return lines.filter((line) => {
    if (
      !matches(
        [
          line.fg_id,
          line.req_id,
          line.description,
          line.disposition,
          line.gap_type,
          line.target_source,
        ],
        filters.query,
      )
    ) {
      return false;
    }
    if (filters.dispositions.length > 0) {
      const word = line.disposition ?? NO_DISPOSITION;
      if (!filters.dispositions.includes(word)) return false;
    }
    if (filters.gapType !== ALL_GAP_TYPES && (line.gap_type ?? NOT_RECORDED) !== filters.gapType) {
      return false;
    }
    return true;
  });
}

export interface RequirementFilters {
  query: string;
  mustHave: string;
}

export const NO_REQUIREMENT_FILTERS: RequirementFilters = {
  query: "",
  mustHave: ALL_REQUIREMENTS,
};

export const requirementFiltersOn = (filters: RequirementFilters): boolean =>
  filters.query.trim() !== "" || filters.mustHave !== ALL_REQUIREMENTS;

export const isMustHave = (line: DesignLine): boolean => line.must_have === "proposed_yes";

export function requirementsShown(
  lines: readonly DesignLine[],
  filters: RequirementFilters,
): DesignLine[] {
  return lines.filter((line) => {
    if (!matches([line.req_id, line.description, line.today, line.needed], filters.query)) {
      return false;
    }
    if (filters.mustHave === "yes") return isMustHave(line);
    if (filters.mustHave === "no") return !isMustHave(line);
    return true;
  });
}

/** How many lines are shown, as the filter bar says it ("16 of 16 lines"). */
export const linesSummary = (shown: number, all: number): string => `${shown} of ${all} lines`;

/** "10 requirements, 4 with a disposition": the two counts apart (DSV-16). When a filter hides some,
 * how many are shown is said first. */
export function requirementsSummary(shown: number, requirements: number, withDisposition: number) {
  const counts = `${plural(requirements, "requirement", "requirements")}, ${withDisposition} with a disposition`;
  return shown === requirements ? counts : `${shown} of ${counts}`;
}

// --- step 3: the notes and the foot -------------------------------------------------------------

export const PARTIAL_SEARCH_NOTE =
  "The search of the target documents was partial, so a Not Evidenced line does not mean the documents are silent.";

export function fitgapNote(state: DesignState): string {
  const label = state.target?.label ?? "the target (not recorded)";
  return `Fit-gap for ${label}. Where the target documents are silent the line reads “Not Evidenced”. “Unsupported” appears only with a quote.`;
}

export const NO_REQUIREMENTS_TEXT =
  "No requirements yet. Requirements are made from rules: open Roles and RACI in Discover, choose a rule and select Send to Requirements.";

export const MUST_HAVE_NOTE = "Must-have is proposed until the client defines it.";

/** The foot's hint: the backend's footer once the fit-gap is confirmed; before that the number of
 * lines and, when the gate is blocked, why. */
export function fitgapHint(state: DesignState): string {
  if (state.phase.footer !== null && state.phase.approved) return state.phase.footer;
  const drafted = `Fit-gap drafted: ${plural(state.lines.length, "line", "lines")}.`;
  return state.gate.blocker === null ? drafted : `${drafted} ${state.gate.blocker}`;
}

export function sampleText(state: DesignState): string | null {
  if (state.sample === null) return null;
  return `Sampled review: ${state.sample.read} of ${plural(state.sample.line_ids.length, "line", "lines")} read. Reviewer agreement: ${state.sample.agreement}.`;
}

export const SAMPLE_NOTE = "Selected by code";

export const confirmedToast = (version: string): string =>
  `Fit-gap confirmed. Version ${version} is frozen.`;

/** The version after a confirmed one: 0.1 gives 0.2. */
export function nextVersion(version: string): string {
  const parts = version.split(".");
  const last = Number(parts.at(-1));
  if (parts.length < 2 || !Number.isInteger(last)) return version;
  return [...parts.slice(0, -1), String(last + 1)].join(".");
}

// --- runs ---------------------------------------------------------------------------------------

export const FITGAP_RUN_TITLE = "Running the Fit-Gap";
export const FITGAP_RUN_DETAIL = "Each requirement is checked against the target documents.";
export const SUGGEST_RUN_TITLE = "Suggesting Options";
export const SUGGEST_RUN_DETAIL =
  "The model names example solutions from general knowledge. They are not checked against anything.";

const STAGE_KEYS: readonly StageKey[] = ["reading", "drafting", "classifying"];

/** The key that Retry from this stage sends, from the stage's place among the three the fit-gap run
 * has (reading, drafting, classifying), or from its name when the run names its stages so. */
export function stageKey(run: DesignRun, index: number): StageKey | null {
  const stage = run.stages[index];
  if (stage === undefined) return null;
  const named = STAGE_KEYS.find((key) => stage.name.trim().toLowerCase() === key);
  if (named !== undefined) return named;
  return run.stages.length === STAGE_KEYS.length ? (STAGE_KEYS[index] ?? null) : null;
}

/** The measured time of a stage, "12.3 s", or "Not recorded" when it was not measured. */
export function timingWords(
  run: DesignRun,
  index: number,
  timings: readonly StageTiming[],
): string {
  const stage = run.stages[index];
  const key = stageKey(run, index);
  const found = timings.find((timing) => {
    const name = timing.stage.trim().toLowerCase();
    return name === key || (stage !== undefined && name === stage.name.trim().toLowerCase());
  });
  if (found === undefined) return NOT_RECORDED;
  const time = `${found.seconds.toFixed(1)} s`;
  if (found.status === "skipped") return found.reason ? `Skipped: ${found.reason}` : "Skipped";
  return found.status === "done" ? time : `${time}, ${found.status}`;
}

export const reasonOf = (error: unknown, fallback: string): string => {
  if (error instanceof ApiError) return error.detail ?? error.message;
  return error instanceof Error ? error.message : fallback;
};

/** The Must-Have choice a select shows for a line. */
export function mustHaveChoice(line: DesignLine): "yes" | "no" | "not_recorded" {
  if (line.must_have === "proposed_yes") return "yes";
  if (line.must_have === "proposed_no") return "no";
  return "not_recorded";
}

const ACTION_WORDS: Record<string, string> = {
  accept: "Accepted",
  edit: "Edited",
  reject: "Rejected",
  restore: "Restored",
  reset: "Reset",
  comment: "Comment",
  page_checked: "Page checked",
};

/** The words of a history entry's action, as a person would say it. */
export function actionWords(action: string): string {
  return ACTION_WORDS[action] ?? "Changed";
}

const FIELD_WORDS: Record<string, string> = {
  description: "Requirement",
  must_have: "Must-Have",
  fit_gap: "Fit-gap line",
};

export const fieldWords = (field: string): string => FIELD_WORDS[field] ?? field;

/** What a stopped run kept, in words (AIS-12); undefined when the backend did not say. */
export function keptWords(kept: number | null): string | undefined {
  if (kept === null) return undefined;
  return kept === 1 ? "1 verified unit was kept." : `${kept} verified units were kept.`;
}
