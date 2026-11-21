// KPI names, not figures (spec 04 FRM-04, M4 plan DR-4). This is the same heuristic as the backend's
// `frame/inputs.py`, so the person is told as they type; the backend decides and the two share one
// test table. A KPI is refused when it holds a percent sign, a currency symbol or code beside a
// number, a comparator beside a number, or a number attached to a time unit or a magnitude suffix.
// An identifier or a bare number inside a name is accepted: "ISO 45001 compliance", "Tier 1 supplier
// lead time", "24/7 coverage", "5S audit". It is a heuristic and the Help text says so.

export const KPI_MESSAGE =
  "KPIs are names only. Remove the figure and add the name, for example Permit turnaround.";

const NUMBER = String.raw`[0-9]+(?:[.,][0-9]+)*`;
const TIME_UNITS =
  "seconds?|secs?|minutes?|mins?|hours?|hrs?|h|days?|d|weeks?|wks?|months?|years?|yrs?";
const MAGNITUDES = "k|m|bn|million|billion";
const CURRENCY_CODES = "USD|EUR|GBP|INR|MYR";

const FIGURE_PATTERNS: readonly RegExp[] = [
  /%|\bper\s*cent\b|\bpercent\b/i,
  new RegExp(String.raw`[$€£¥₹]\s*${NUMBER}|${NUMBER}\s*[$€£¥₹]`),
  new RegExp(
    String.raw`\b(?:${CURRENCY_CODES})\b\s*${NUMBER}|${NUMBER}\s*\b(?:${CURRENCY_CODES})\b`,
    "i",
  ),
  new RegExp(String.raw`[<>≤≥=~]\s*${NUMBER}|${NUMBER}\s*[<>≤≥=~]`),
  new RegExp(String.raw`${NUMBER}\s*(?:${TIME_UNITS}|${MAGNITUDES})\b`, "i"),
];

/** The message to show when the text looks like a figure, else null. */
export function kpiRefusal(text: string): string | null {
  return FIGURE_PATTERNS.some((pattern) => pattern.test(text)) ? KPI_MESSAGE : null;
}
