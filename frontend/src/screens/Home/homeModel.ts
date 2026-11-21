// What Home does with the list the API gives it (spec 03 HOM-03, HOM-05, HOM-09; M2 change request
// gap 15). Pure and deterministic: no clock of its own, no network, no state. A value the API sends
// as null is not recorded, and nothing here turns it into 0.
import type { HomeEntry } from "../../api/client";
import { PHASE_NAMES, currentPhase, type PhaseStates } from "../../ui";

export type PhaseName = (typeof PHASE_NAMES)[number];
export type PhaseFilter = "all" | PhaseName;
export type SortKey = "updated" | "name" | "furthest";
export type ViewKey = "cards" | "list";

export const PHASE_FILTER_OPTIONS: { value: PhaseFilter; label: string }[] = [
  { value: "all", label: "All Phases" },
  ...PHASE_NAMES.map((name) => ({ value: name, label: name })),
];

export const SORT_OPTIONS: { value: SortKey; label: string }[] = [
  { value: "updated", label: "Recently Updated" },
  { value: "name", label: "Name" },
  { value: "furthest", label: "Furthest Along" },
];

export interface Query {
  search: string;
  phase: PhaseFilter;
  sort: SortKey;
}

/** The five phase states as the tuple the card takes. The API guarantees exactly five. */
export function phaseStates(entry: HomeEntry): PhaseStates {
  const [frame, discover, design, decide, deliver] = entry.phases;
  if (!frame || !discover || !design || !decide || !deliver) {
    throw new Error("An initiative must have exactly five phases.");
  }
  return [frame, discover, design, decide, deliver];
}

/** The phase an initiative is in: the first marked current, else the furthest done (spec 03). */
export function currentPhaseName(entry: HomeEntry): PhaseName | null {
  const name = currentPhase(phaseStates(entry));
  return PHASE_NAMES.find((candidate) => candidate === name) ?? null;
}

function matchesSearch(entry: HomeEntry, needle: string): boolean {
  // Name and industry (spec 03 section 2, decided).
  return (
    entry.name.toLowerCase().includes(needle) ||
    (entry.industry ?? "").toLowerCase().includes(needle)
  );
}

function furthestKey(entry: HomeEntry): [number, number] {
  const name = currentPhaseName(entry);
  const phaseIndex = name === null ? -1 : PHASE_NAMES.indexOf(name);
  // Spec 03 says "then by progress within the phase". Nothing stored in M2 says how far through a
  // phase an initiative is, so the tie-break is how many phases are finished or supplied.
  const finished = entry.phases.filter((state) => state === "done" || state === "supplied").length;
  return [phaseIndex, finished];
}

const byName = (a: HomeEntry, b: HomeEntry): number =>
  a.name.localeCompare(b.name, undefined, { sensitivity: "base" }) || a.id.localeCompare(b.id);

/** The initiatives to show: searched, filtered by phase and sorted (HOM-05). Returns a new list. */
export function visibleInitiatives(entries: readonly HomeEntry[], query: Query): HomeEntry[] {
  const needle = query.search.trim().toLowerCase();
  const shown = entries.filter(
    (entry) =>
      (needle === "" || matchesSearch(entry, needle)) &&
      (query.phase === "all" || currentPhaseName(entry) === query.phase),
  );
  switch (query.sort) {
    case "name":
      return shown.sort(byName);
    case "furthest":
      return shown.sort((a, b) => {
        const [phaseA, doneA] = furthestKey(a);
        const [phaseB, doneB] = furthestKey(b);
        return phaseB - phaseA || doneB - doneA || byName(a, b);
      });
    case "updated":
      // ISO UTC times sort as text. Newest first; the same time falls back to the name.
      return shown.sort((a, b) => b.updated_at.localeCompare(a.updated_at) || byName(a, b));
  }
}

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

const plural = (count: number, unit: string): string => `${count} ${unit}${count === 1 ? "" : "s"}`;

/**
 * "Updated just now", "Updated 2 days ago" and so on (spec 03 section 5.2). The ladder is mine
 * because the spec gives none: under a minute, minutes, hours, days to a week, "last week", weeks to
 * five, months, years. null when the time cannot be read, which the card words "Not recorded".
 */
export function updatedText(iso: string, now: Date): string | null {
  const then = Date.parse(iso);
  if (Number.isNaN(then)) return null;
  const elapsed = Math.max(0, now.getTime() - then); // a clock a little behind is "just now"
  if (elapsed < MINUTE) return "Updated just now";
  if (elapsed < HOUR) return `Updated ${plural(Math.floor(elapsed / MINUTE), "minute")} ago`;
  if (elapsed < DAY) return `Updated ${plural(Math.floor(elapsed / HOUR), "hour")} ago`;
  const days = Math.floor(elapsed / DAY);
  if (days < 7) return `Updated ${plural(days, "day")} ago`;
  if (days < 14) return "Updated last week";
  if (days < 35) return `Updated ${plural(Math.floor(days / 7), "week")} ago`;
  if (days < 365) return `Updated ${plural(Math.max(1, Math.floor(days / 30)), "month")} ago`;
  return `Updated ${plural(Math.floor(days / 365), "year")} ago`;
}

export interface Total {
  /** The sum of the counts that are recorded, or null when none is. */
  value: number | null;
  recorded: number;
  of: number;
}

function total(counts: (number | null)[]): Total {
  const recorded = counts.filter((count): count is number => count !== null);
  return {
    value: recorded.length === 0 ? null : recorded.reduce((sum, count) => sum + count, 0),
    recorded: recorded.length,
    of: counts.length,
  };
}

export interface Totals {
  initiatives: number;
  openItems: Total;
  /** The computed open items (M5 R12), kept apart from the recorded ones. */
  computedOpenItems: Total;
  deliverables: Total;
}

/** The three counts of HOM-03. A total never hides an initiative whose count is not recorded: it
 * says how many it is made from (M2 change request, gap 15). */
export function totals(entries: readonly HomeEntry[]): Totals {
  return {
    initiatives: entries.length,
    openItems: total(entries.map((entry) => entry.open_items)),
    computedOpenItems: total(entries.map((entry) => entry.computed_open_items)),
    deliverables: total(entries.map((entry) => entry.deliverables)),
  };
}

/**
 * The computed open items beside the recorded ones (M5 R12): "3 computed", "computed: None" for a
 * computed zero, "computed: Not recorded" before the sources were analysed. The words never add the
 * computed count into the recorded one.
 */
export function computedText(count: number | null): string {
  if (count === null) return "computed: Not recorded";
  return count === 0 ? "computed: None" : `${count} computed`;
}

/**
 * The Open Items cell of the List view, worded as the card words it (M5 R12): the recorded count
 * labelled as recorded and the computed one beside it, "49 recorded, 3 computed", "2 recorded,
 * computed: None", "2 recorded, computed: Not recorded". With neither recorded nor computed it says
 * only "Not recorded". The computed count is never added into the recorded one.
 */
export function openItemsText(recorded: number | null, computed: number | null): string {
  if (recorded === null && computed === null) return "Not recorded";
  const first = recorded === null ? "Not recorded" : `${recorded} recorded`;
  return `${first}, ${computedText(computed)}`;
}

/** Under the Open Items tile: the sum of the computed counts, "plus 3 computed", and what it is made
 * from when some initiative has none yet. */
export function computedNote(sum: Total): string {
  if (sum.value === null) return computedText(null);
  const made = sum.recorded < sum.of ? ` (from ${sum.recorded} of ${sum.of} initiatives)` : "";
  return sum.value === 0 ? `computed: None${made}` : `plus ${sum.value} computed${made}`;
}

/** The label of a tile whose total is made from fewer initiatives than there are. */
export function tileLabel(label: string, sum: Total): string {
  return sum.value !== null && sum.recorded < sum.of
    ? `${label} (from ${sum.recorded} of ${sum.of} initiatives)`
    : label;
}

export interface WhereTheyAre {
  /** How many initiatives are currently in each phase, in phase order. */
  perPhase: { name: PhaseName; count: number }[];
  /** Initiatives that have a current phase. */
  inProgress: number;
  /** Initiatives with no current phase recorded (spec 03 line 159 leaves that case open). */
  unplaced: number;
}

export function whereTheyAre(entries: readonly HomeEntry[]): WhereTheyAre {
  const counts = new Map<PhaseName, number>(PHASE_NAMES.map((name) => [name, 0]));
  let unplaced = 0;
  for (const entry of entries) {
    const name = currentPhaseName(entry);
    if (name === null) unplaced += 1;
    else counts.set(name, (counts.get(name) ?? 0) + 1);
  }
  return {
    perPhase: PHASE_NAMES.map((name) => ({ name, count: counts.get(name) ?? 0 })),
    inProgress: entries.length - unplaced,
    unplaced,
  };
}

export interface AttentionItem {
  id: string;
  name: string;
  /** What is needed, named (spec 03 HOM-04). */
  action: string;
}

/** The initiatives in Needs Your Attention. The API decides which: this only lists them. */
export function attentionItems(entries: readonly HomeEntry[]): AttentionItem[] {
  return entries.flatMap((entry) =>
    entry.attention === null ? [] : [{ id: entry.id, name: entry.name, action: entry.attention }],
  );
}

/** Where opening an initiative goes (HOM-09): the form if no map is stored, otherwise Overview. */
export function openPath(entry: HomeEntry): string {
  const id = encodeURIComponent(entry.id);
  return entry.has_map ? `/initiatives/${id}/overview` : `/initiatives/${id}/frame`;
}
