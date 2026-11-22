// What the Discover screens show, derived from the stored state (spec 05 DIS-01 to DIS-08; M5 plan
// sections 2 and 4). Pure functions: no count is typed in by hand, and a blank is never made up. A
// value that is not recorded says "Not recorded" (FND-06). The backend's own texts for the Live AI
// guard are passed through exactly as they arrive and never reworded.
import type { StepNavStep } from "../../ui";
import { NOT_RECORDED } from "../../ui";
import type {
  DiscoverState,
  NotSuppliedItem,
  SourceItem,
  StaleView,
  UnreadView,
} from "../../api/discover";

/** The screens of the page. `run` is the staged card, with its failed and stopped states. */
export type DiscoverView = "collect" | "assess" | "run" | "findings";

/** A view the person chose with a finished step of the header. A running analysis ignores it. */
export type ChosenView = "assess" | "findings" | null;

const ENDED_WITHOUT_RESULT: readonly string[] = ["failed", "partial", "cancelled"];

/**
 * The screen to show. The state names the screen the work has reached; a finished step of the
 * header may take the person back to an earlier one, except while an analysis runs. A run that
 * ended without a process map (failed, or stopped by the person) keeps showing its card, with
 * Retry, until the person goes back to the sources.
 */
export function chooseView(
  state: DiscoverState,
  chosen: ChosenView,
  leftRunId: string | null,
): DiscoverView {
  if (state.screen === "running") return "run";
  if (chosen !== null) return chosen;
  if (
    state.screen === "assess" &&
    state.run !== null &&
    ENDED_WITHOUT_RESULT.includes(state.run.status) &&
    state.run.run_id !== leftRunId
  ) {
    return "run";
  }
  switch (state.screen) {
    case "collect":
      return "collect";
    case "assess":
      return "assess";
    case "process_map":
      return "findings";
  }
}

// The first step, Collect Evidence, is not shown in the header and opens nothing: files are added on
// the Assess screen, so there is no second place to go back to (Nethaji, 22 Nov 2026).
const VIEW_OF_STEP: readonly ChosenView[] = [null, "assess", "findings", null];

/** The view a finished step of the header goes back to, or null when it goes nowhere. */
export function viewOfStep(index: number): ChosenView {
  return VIEW_OF_STEP[index] ?? null;
}

export interface PhaseStepModel extends Pick<StepNavStep, "label" | "state"> {
  /** The view a click on this step opens, set only for a finished step. */
  opens: ChosenView;
}

/**
 * The steps of the phase header, from the state. The state holds four (the prototype's `mkStrip`);
 * the header shows three, without Collect Evidence. Adding the first file is the first thing done on
 * Assess, so while nothing is added the Assess step is the current one.
 */
export function phaseSteps(state: DiscoverState): PhaseStepModel[] {
  const collecting = state.phase.steps[0]?.state === "current";
  return state.phase.steps
    .map((step, index) => ({
      label: step.name,
      state: (step.state === "todo" ? "upcoming" : step.state) as PhaseStepModel["state"],
      opens: step.state === "done" ? viewOfStep(index) : null,
      index,
    }))
    .filter((step) => step.index > 0)
    .map(({ index, ...step }) => ({
      ...step,
      state: index === 1 && collecting ? "current" : step.state,
    }));
}

export const plural = (count: number, one: string, many: string): string =>
  `${count} ${count === 1 ? one : many}`;

/** How many pages cannot be read, over every source. */
export function unreadCount(unread: UnreadView): number {
  return unread.pages.reduce((sum, entry) => sum + entry.pages.length, 0);
}

/** Which pages cannot be read, by source: "Can't be read: S1 page 3; S2 pages 4, 9." */
export function acknowledgeUnreadWhere(unread: UnreadView): string {
  const parts = unread.pages.map(
    (entry) =>
      `${entry.source_id} ${entry.pages.length === 1 ? "page" : "pages"} ${entry.pages.join(", ")}`,
  );
  return `Can't be read: ${parts.join("; ")}.`;
}

/** The words of the acknowledgement tick box (DIS-06). */
export function acknowledgeLabel(count: number): string {
  return count === 1
    ? "I understand that 1 page can't be read and will be listed as an open item."
    : `I understand that ${count} pages can't be read and will be listed as open items.`;
}

/** The pages of a source: the counted number, else the figure as the reference file wrote it. */
export function pagesText(source: SourceItem): string {
  if (source.pages !== null) return String(source.pages);
  return source.pages_recorded ?? NOT_RECORDED;
}

/** "Mentioned, Not Supplied": Not recorded until the analysis found them, then how many. */
export function notSuppliedText(items: readonly NotSuppliedItem[] | null): string {
  if (items === null) return NOT_RECORDED;
  return items.length === 0 ? "None" : plural(items.length, "document", "documents");
}

/** The words of the amber note when Frame moved on after the links were made (R9). */
export function staleText(stale: StaleView): string {
  const made = stale.links_made_against ?? NOT_RECORDED;
  const current = stale.current_version ?? NOT_RECORDED;
  return `The links from steps to the capability map were made against map version ${made}. Frame now holds version ${current}, so they may be out of date.`;
}

export const NO_BASELINE_NOTE =
  "No capability map baseline is confirmed yet. Discover tests the map against your documents, so confirm it in Frame first.";

const ADD_EVIDENCE = "Add your as-is evidence to start the assessment.";
const NO_AS_IS = "Set at least one source to As-Is to start the assessment.";
const NO_BASELINE = "Confirm the capability map baseline in Frame to start the assessment.";
const UNREAD_FIRST = "Acknowledge the pages that can't be read to start the assessment.";

/**
 * Why Start is disabled, in the order the backend checks (As-Is source, Live AI guard, baseline,
 * unread pages), or null when it may start. The Live AI text is the backend's, exactly. A reason
 * the backend gives that this does not know (an analysis that already ran) is passed through.
 */
export function startBlock(state: DiscoverState): string | null {
  if (state.reference) return state.cannot_start_reason;
  if (state.sources.length === 0) return ADD_EVIDENCE;
  if (!state.sources.some((source) => source.role === "As-Is")) return NO_AS_IS;
  if (state.live_ai !== null && !state.live_ai.allowed) {
    return state.live_ai.reason ?? state.cannot_start_reason;
  }
  if (!state.baseline.confirmed) return NO_BASELINE;
  if (state.unread.has_unreadable && !state.unread.acknowledged) return UNREAD_FIRST;
  return state.can_start ? null : state.cannot_start_reason;
}

export interface FootModel {
  /** What the foot says at the left, one string per line. */
  lines: string[];
  /** The Live AI notice, as the backend wrote it, when it gave one. */
  notice: string | null;
  /** Start is offered: not on the reference initiative, and not once the analysis has run, where
   * the foot offers the way back to the findings instead. */
  startShown: boolean;
  startEnabled: boolean;
}

/** The foot of the Collect Evidence and Assess screens. */
export function footModel(state: DiscoverState): FootModel {
  const reason = startBlock(state);
  const notice = state.live_ai?.notice ?? null;
  if (state.reference) {
    return {
      lines: reason === null ? [] : [reason],
      notice: null,
      startShown: false,
      startEnabled: false,
    };
  }
  // The foot says only why Start is off. What the sources add up to is the Reading Coverage panel's
  // job, and with no source the empty zone above already says what to do.
  if (state.sources.length === 0) {
    return { lines: [], notice, startShown: true, startEnabled: false };
  }
  if (state.screen === "process_map") {
    return { lines: [], notice: null, startShown: false, startEnabled: false };
  }
  return {
    lines: reason === null ? [] : [reason],
    notice,
    startShown: true,
    startEnabled: reason === null,
  };
}

/**
 * A note the backend raises while the analysis goes on, in plain words that say it is still
 * running. The backend's text is a log line ("The reply for X-S1-096-100 was cut off at the output
 * limit. ..."); alone, on the card, it reads like a failure. A note this does not know is passed
 * through with "Still running." in front, never reworded.
 */
export function stillRunningText(note: string): string {
  const cut = /^The reply for X-(S\d+)-(\d+)-(\d+) was cut off at the output limit\./.exec(note);
  if (cut) {
    const [, source, first, last] = cut;
    const pages =
      first === last ? `page ${Number(first)}` : `pages ${Number(first)} to ${Number(last)}`;
    return `Still running. The answer for ${source} ${pages} was too long and was cut off, so ${
      first === last ? "that page is" : "those pages are"
    } being asked about again in smaller parts.`;
  }
  const again = /attempt (\d+) of (\d+)\)\.$/.exec(note);
  if (/^The reply for \S+ did not pass its checks/.test(note) && again) {
    return `Still running. One answer did not pass its checks, so it is being asked for again (attempt ${again[1]} of ${again[2]}).`;
  }
  const page = /^Page (.+?) of (S\d+) could not be transcribed/.exec(note);
  if (page) {
    return `Still running. Page ${page[1]} of ${page[2]} could not be read and is listed as Not Read. The other pages go on.`;
  }
  return `Still running. ${note}`;
}

export const RUN_TITLE = "Running the As-Is Assessment";
export const RUN_DETAIL = "Each step is checked against its source page.";

/** What a stopped run kept, in words (AIS-12); null when the backend did not say. */
export function keptText(kept: number | null): string | undefined {
  if (kept === null) return undefined;
  return kept === 1 ? "1 verified unit was kept." : `${kept} verified units were kept.`;
}

/** The tabs of the findings screen, in the prototype's order (spec 05 DIS-38). */
export const FINDINGS_TABS = [
  { id: "process", label: "Process Map" },
  { id: "roles", label: "Roles and RACI" },
  { id: "coverage", label: "Map vs Evidence" },
  { id: "gaps", label: "Gaps and Questions" },
] as const;
