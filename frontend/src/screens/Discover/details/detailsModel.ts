// The words of the step Details panel (spec 05 DIS-15 to DIS-18; M5 plan section 4). Pure: each text
// comes from what the backend recorded, and a blank says "Not recorded" (FND-06).
import type { ControlPointDetail, StepDetails } from "../../../api/discoverMap";
import { NOT_RECORDED } from "../../../ui";
import { plural } from "../discoverModel";

/** "High", or "High (set by a rule)" when a rule derived it rather than the model stating it. */
export const confidenceText = (details: StepDetails): string =>
  details.confidence_source === "rule"
    ? `${details.confidence} (set by a rule)`
    : details.confidence;

/** The control point line (R11): a person's answer with their reason, a recorded control path, or
 * Not recorded. */
export function controlPointText(control: ControlPointDetail): string {
  if (control.value === null) return NOT_RECORDED;
  const word = control.value ? "Yes" : "No";
  if (control.set_by_person) {
    return control.reason === null || control.reason.trim() === ""
      ? `${word} (set by you)`
      : `${word} (set by you; reason: ${control.reason})`;
  }
  if (control.value && control.path_names.length > 0) {
    return `${word} (recorded control path: ${control.path_names.join(", ")})`;
  }
  return word;
}

/** What the Capability row says: every path, or Outside the Map, or Not recorded. */
export function capabilityLines(details: StepDetails): string[] {
  if (details.capability_paths.length > 0) return details.capability_paths;
  if (details.outside_the_map === true) return ["Outside the Map"];
  return [NOT_RECORDED];
}

/** The author of a comment: the one local person is "You". */
export const authorOf = (actor: string): string => (actor === "local" ? "You" : actor);

export interface PageCheckWords {
  title: string;
  effect: string;
}

/** The dialog of Mark This Page as Checked: it says how many units, whose page, what the person is
 * confirming, and what stays rejected. The numbers come from the backend's count (confirm false). */
export function pageCheckWords(
  source: string,
  page: number,
  affected: number,
  rejected: number,
): PageCheckWords {
  const failed =
    rejected > 0
      ? ` ${rejected} ${rejected === 1 ? "unit" : "units"} on this page failed a check and ${
          rejected === 1 ? "stays" : "stay"
        } rejected.`
      : "";
  return {
    title: `Mark ${plural(affected, "unit", "units")} on page ${page} of ${source} as checked by you?`,
    effect: `You are confirming the page image matches what was read.${failed}`,
  };
}

/** The note beside a disabled edit once the baseline is approved; the next version follows the
 * current one, so it is a function of it, never a fixed "0.2". */
export function notEditableWhenFrozen(nextVersionLabel: string): string {
  return `The Process Map baseline is approved. Open version ${nextVersionLabel} to change it.`;
}

export const CLOSING_NOTE =
  "Step IDs, stage numbers and summaries are the product\u2019s. The source text and evidence are quoted from the document.";

/** The line under the flags of a step a person rejected. */
export const REJECTED_NOTE =
  "Rejected by you. It stays visible but no longer counts toward coverage or handovers.";
