// The filtering and grouping of the Deliverables list (spec 07 DLV-02): a search over name,
// description and kind, a phase filter, and the rows grouped by phase with the phase's own line.
import type { DeliverableRow } from "../../api/deliverables";
import type { TableGroup } from "../../ui";

export const PHASES = [
  { name: "Frame", line: "Capability Map Creation" },
  { name: "Discover", line: "As-Is Assessment" },
  { name: "Design and Validate", line: "Future-State Assessment" },
  { name: "Decide", line: "Business Case Establishment" },
  { name: "Deliver", line: "Roadmap and Features" },
] as const;

export const ALL_PHASES = "all";

export const PHASE_OPTIONS = [
  { value: ALL_PHASES, label: "All Phases" },
  ...PHASES.map((phase, index) => ({ value: String(index), label: phase.name })),
];

export function matches(row: DeliverableRow, search: string, phase: string): boolean {
  if (phase !== ALL_PHASES && String(row.phase) !== phase) return false;
  const needle = search.trim().toLowerCase();
  if (needle === "") return true;
  return `${row.name} ${row.description} ${row.kind}`.toLowerCase().includes(needle);
}

export function groupRows(
  rows: readonly DeliverableRow[],
  search: string,
  phase: string,
): TableGroup<DeliverableRow>[] {
  return PHASES.map((entry, index) => ({
    key: entry.name,
    title: entry.name,
    line: entry.line,
    rows: rows.filter((row) => row.phase === index && matches(row, search, phase)),
  }));
}

/** "14 of 14 deliverables, 11 ready": what the filter shows and how many can be downloaded. */
export function summaryText(rows: readonly DeliverableRow[], shown: number): string {
  const ready = rows.filter((row) => row.ready).length;
  return `${shown} of ${rows.length} deliverables, ${ready} ready`;
}

/** Download All needs at least one deliverable that is ready and has a format to download. */
export function downloadable(rows: readonly DeliverableRow[]): DeliverableRow[] {
  return rows.filter((row) => row.ready && row.formats.length > 0);
}
