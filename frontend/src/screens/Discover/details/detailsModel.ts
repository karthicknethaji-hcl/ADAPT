// The words of the step Details panel (spec 05 DIS-15 to DIS-18; M5 plan section 4). Pure: each text
// comes from what the backend recorded, and a blank says "Not recorded" (FND-06).
import type { ControlPointDetail, HistoryItem, StepDetails } from "../../../api/discoverMap";
import { NOT_RECORDED, type HistoryChange, type HistoryListItem } from "../../../ui";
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

export const CLOSING_NOTE =
  "Step IDs, stage numbers and summaries are the product\u2019s. The source text and evidence are quoted from the document.";

/** The line under the flags of a step a person rejected. */
export const REJECTED_NOTE =
  "Rejected by you. It stays visible but no longer counts toward coverage or handovers.";

// --- history (M5 end-to-end check, O4) ----------------------------------------------------------

/** What each stored action is called on screen. */
const ACTION_WORDS: Readonly<Record<string, string>> = {
  accept: "Accepted",
  edit: "Edited",
  reject: "Rejected",
  restore: "Restored",
  reset: "Reset",
  comment: "Comment",
  page_checked: "Page checked",
};

/** The fields of an edit that a person can read, in the words of the Details rows. The ids the
 * backend stores beside a name are not shown. */
const FIELD_WORDS: Readonly<Record<string, string>> = {
  label: "Description",
  lane: "Role",
  stage: "Stage",
  is_control: "Control point",
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "22 Nov 2026, 14:05 UTC" from a stored UTC timestamp; the stored text itself when it cannot be
 * read (never a made-up time). [P] The app shows no other time; this is the form the project's own
 * notes use for dates. */
export function whenText(iso: string): string {
  const time = Date.parse(iso);
  if (Number.isNaN(time)) return iso;
  const date = new Date(time);
  const two = (value: number): string => String(value).padStart(2, "0");
  return `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}, ${two(date.getUTCHours())}:${two(date.getUTCMinutes())} UTC`;
}

function valueText(field: string, value: unknown): string {
  if (field === "is_control") {
    return value === true ? "Yes" : value === false ? "No" : NOT_RECORDED;
  }
  if (typeof value === "string" && value.trim() !== "") {
    return field === "label" ? `“${value}”` : value;
  }
  return NOT_RECORDED;
}

/** Each changed field of an edit, before and after. A field with no value before reads Not
 * recorded. */
export function changesOf(entry: HistoryItem): HistoryChange[] {
  const after = entry.after ?? {};
  const before = entry.before ?? {};
  return Object.keys(FIELD_WORDS)
    .filter((field) => field in after)
    .map((field) => ({
      field: FIELD_WORDS[field] ?? field,
      before: valueText(field, before[field]),
      after: valueText(field, after[field]),
    }));
}

/** The History list of a step: every stored entry, oldest first, in plain words. */
export function historyItems(history: readonly HistoryItem[]): HistoryListItem[] {
  return history.map((entry) => ({
    action: ACTION_WORDS[entry.action] ?? "Changed",
    who: authorOf(entry.actor),
    when: whenText(entry.at),
    at: entry.at,
    note: entry.note,
    noteLabel: entry.action === "edit" || entry.action === "reject" ? "Reason" : "Note",
    changes: entry.action === "edit" ? changesOf(entry) : [],
  }));
}
