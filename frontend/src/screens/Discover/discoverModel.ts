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
  Totals,
  UnreadView,
} from "../../api/discover";

/** The screens of the page. `run` is the staged card, with its failed and stopped states. */
export type DiscoverView = "collect" | "assess" | "run" | "findings";

/** A view the person chose with a finished step of the header. A running analysis ignores it. */
export type ChosenView = "collect" | "assess" | "findings" | null;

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

const VIEW_OF_STEP: readonly ChosenView[] = ["collect", "assess", "findings", null];

/** The view a finished step of the header goes back to, or null when it goes nowhere. */
export function viewOfStep(index: number): ChosenView {
  return VIEW_OF_STEP[index] ?? null;
}

export interface PhaseStepModel extends Pick<StepNavStep, "label" | "state"> {
  /** The view a click on this step opens, set only for a finished step. */
  opens: ChosenView;
}

/** The four steps of the phase header, from the state (the prototype's `mkStrip`). */
export function phaseSteps(state: DiscoverState): PhaseStepModel[] {
  return state.phase.steps.map((step, index) => ({
    label: step.name,
    state: step.state === "todo" ? "upcoming" : step.state,
    opens: step.state === "done" ? viewOfStep(index) : null,
  }));
}

export const plural = (count: number, one: string, many: string): string =>
  `${count} ${count === 1 ? one : many}`;

/**
 * The first part of the foot on the sources screen, in the prototype's shape: "4 sources, 78
 * pages. 5 pages will need a spot-check, and 1 can't be read and will be listed as an open item."
 * A clause whose count is 0 is left out, never printed as a claim, and a count that is not
 * recorded is not printed at all.
 */
export function coverageLine(totals: Totals): string {
  const head =
    totals.pages === null
      ? `${plural(totals.sources, "source", "sources")}.`
      : `${plural(totals.sources, "source", "sources")}, ${plural(totals.pages, "page", "pages")}.`;
  const images = totals.read_from_images ?? 0;
  const unread = totals.cannot_be_read ?? 0;
  const imageClause = `${plural(images, "page", "pages")} will need a spot-check`;
  if (images > 0 && unread > 0) {
    return `${head} ${imageClause}, and ${unread} can't be read and will be listed as an open item.`;
  }
  if (images > 0) return `${head} ${imageClause}.`;
  if (unread > 0) {
    return `${head} ${plural(unread, "page", "pages")} can't be read and will be listed as an open item.`;
  }
  return head;
}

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
  if (state.sources.length === 0) {
    return { lines: [ADD_EVIDENCE], notice, startShown: true, startEnabled: false };
  }
  if (state.screen === "process_map") {
    return {
      lines: [coverageLine(state.totals)],
      notice: null,
      startShown: false,
      startEnabled: false,
    };
  }
  const lines = [coverageLine(state.totals)];
  if (reason !== null) lines.push(reason);
  return { lines, notice, startShown: true, startEnabled: reason === null };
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
  { id: "options", label: "Solution Options" },
] as const;
