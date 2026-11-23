// The words of a bulk review: what the dialog says before anything is written and what the toast
// says after (BRV-04, BRV-05, BRV-13). The counts come from the server, read again from the stored
// data; nothing here counts anything.
import type { BulkReviewResult } from "../../../api/discoverFindings";

const plural = (count: number, one: string, many: string): string =>
  `${count} ${count === 1 ? one : many}`;

/** What a bulk review of the letters of the rows shown would do, one sentence for each thing that
 * is not zero, in the order a person reads them: what happens, then what is left alone. */
export function letterLines(result: BulkReviewResult): string[] {
  const lines = [
    `Will accept ${plural(result.changed, "letter", "letters")} that passed every check.`,
  ];
  if (result.skipped_low > 0) {
    lines.push(
      `${plural(result.skipped_low, "inferred letter", "inferred letters")} with Low confidence ` +
        `will be skipped: read ${result.skipped_low === 1 ? "it" : "them"} with Review Next.`,
    );
  }
  if (result.skipped_pending > 0) {
    lines.push(
      `${plural(result.skipped_pending, "letter", "letters")} rest${result.skipped_pending === 1 ? "s" : ""} ` +
        "on a page read from an image that nobody has checked, and will be skipped.",
    );
  }
  if (result.skipped_other > 0) {
    lines.push(
      `${plural(result.skipped_other, "letter", "letters")} that a check or a person rejected will be left as ${result.skipped_other === 1 ? "it is" : "they are"}.`,
    );
  }
  if (result.already > 0) {
    lines.push(
      `${plural(result.already, "letter", "letters")} already reviewed will be left as ${result.already === 1 ? "it is" : "they are"}.`,
    );
  }
  if (result.rows_left_flagged !== null && result.rows_left_flagged > 0) {
    lines.push(
      `${plural(result.rows_left_flagged, "row", "rows")} flagged No A, Joint A or No Role ` +
        `stay${result.rows_left_flagged === 1 ? "s" : ""} flagged and open: this does not mark a row reviewed.`,
    );
  }
  return lines;
}

/** The same for roles and rules (BRV-13): what is marked, and what is left alone and why. */
export function markLines(result: BulkReviewResult, noun: "role" | "rule"): string[] {
  const many = `${noun}s`;
  const lines = [`Will mark ${plural(result.changed, noun, many)} as reviewed.`];
  if (result.skipped_pending > 0) {
    lines.push(
      `${plural(result.skipped_pending, noun, many)} rest${result.skipped_pending === 1 ? "s" : ""} on a page read from an image that nobody has checked, and will be skipped.`,
    );
  }
  if (result.skipped_other > 0) {
    lines.push(
      `${plural(result.skipped_other, noun, many)} that a check or a person rejected will be left as ${result.skipped_other === 1 ? "it is" : "they are"}.`,
    );
  }
  if (result.already > 0) {
    lines.push(
      `${plural(result.already, noun, many)} already reviewed will be left as ${result.already === 1 ? "it is" : "they are"}.`,
    );
  }
  lines.push(`The ${noun} is marked and nothing it rests on or leads to is changed.`);
  return lines;
}

export const nothingToAccept = (result: BulkReviewResult): string => {
  const left = result.skipped_low + result.skipped_pending + result.skipped_other + result.already;
  return left > 0
    ? `Nothing in these rows can be accepted without a look: ${left} ${left === 1 ? "letter was" : "letters were"} skipped or already reviewed.`
    : "These rows hold no letter to accept.";
};

/** Taking the mark back (BRV-12): only what a person marked goes back; the rest is left as it is. */
export function resetLines(result: BulkReviewResult, noun: "role" | "rule"): string[] {
  const lines = [`Will put ${plural(result.changed, noun, `${noun}s`)} back as not reviewed.`];
  if (result.skipped_other > 0) {
    lines.push(
      `${plural(result.skipped_other, noun, `${noun}s`)} not marked as reviewed will be left as ${result.skipped_other === 1 ? "it is" : "they are"}.`,
    );
  }
  return lines;
}

export const nothingToMark = (result: BulkReviewResult, noun: "role" | "rule"): string => {
  const left = result.skipped_pending + result.skipped_other + result.already;
  return left > 0
    ? `Nothing here can be marked as reviewed: ${left} ${left === 1 ? noun : `${noun}s`} ${left === 1 ? "is" : "are"} waiting for a page check, rejected or already reviewed.`
    : `No ${noun} is selected.`;
};
