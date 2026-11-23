// What the Frame screens show, derived from the stored state (spec 04; M4 plan sections 3 and 4).
// Pure functions: nothing here is typed in by hand as a count, and a blank is never made up. A
// reason that is not recorded says "Not recorded" (FND-06).
import type { FrameState, MapNode, MapView } from "../../api/frame";
import { NOT_RECORDED } from "../../ui";

export type ChipKind = "blue" | "plain" | "purple" | "amber" | "green";

export interface ChipSpec {
  variant: ChipKind;
  label: string;
}

/**
 * The chips of a node (DR-6). The first comes from where the node came from, never from its basis:
 * "Hypothesis" for a generated node, "Supplied" for a supplied one, none for a node a person added.
 * A second purple chip says "Refined" or "Edited" and an amber one "Stale" when the status is that.
 * A confirmed node shows no extra chip: the banner and the phase header say so.
 */
export function chipsFor(node: MapNode): ChipSpec[] {
  const chips: ChipSpec[] = [];
  if (node.origin === "generated") chips.push({ variant: "blue", label: "Hypothesis" });
  if (node.origin === "supplied") chips.push({ variant: "plain", label: "Supplied" });
  if (node.status === "refined") chips.push({ variant: "purple", label: "Refined" });
  if (node.status === "edited") chips.push({ variant: "purple", label: "Edited" });
  if (node.status === "stale") chips.push({ variant: "amber", label: "Stale" });
  return chips;
}

/** The node's status as the Details panel words it. */
export function statusChip(node: MapNode): ChipSpec {
  switch (node.status) {
    case "proposed":
      return { variant: "blue", label: "Hypothesis" };
    case "supplied":
      return { variant: "plain", label: "Supplied" };
    case "refined":
      return { variant: "purple", label: "Refined" };
    case "edited":
      return { variant: "purple", label: "Edited" };
    case "confirmed":
      return { variant: "green", label: "Confirmed" };
    case "stale":
      return { variant: "amber", label: "Stale" };
  }
}

/** Where the node's content comes from, in words (the prototype's Basis row). A node that was
 * changed after it came says so, so the words never claim more than the model or the file said. */
export function basisText(node: MapNode): string {
  const changed =
    node.status === "refined"
      ? ", then refined with AI"
      : node.provenance === "Edited"
        ? ", then edited by you"
        : "";
  switch (node.origin) {
    case "generated":
      return `Inferred from industry knowledge${changed}. Not from your documents.`;
    case "supplied":
      return `Stated in the supplied model${changed}.`;
    case "added":
      return "Added by you. Not from your documents.";
  }
}

export function whyText(node: MapNode): string {
  return node.why !== null && node.why.trim() !== "" ? node.why : NOT_RECORDED;
}

const LEVEL_WORDS: Record<number, string> = {
  1: "top level",
  2: "group",
  3: "capability",
  4: "sub-capability",
};

export const levelWord = (level: number): string => LEVEL_WORDS[level] ?? `level ${level}`;

function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

/** "5 groups, 15 capabilities, 33 sub-capabilities" (FRM-14, counts per level). The single top level
 * has no row and no name of its own on the screen, so it is not counted in the line; the screen's
 * title for the whole is "Capability Map". */
export function countsLine(counts: Record<string, number>): string {
  const at = (level: string) => counts[level] ?? 0;
  return [
    plural(at("2"), "group", "groups"),
    plural(at("3"), "capability", "capabilities"),
    plural(at("4"), "sub-capability", "sub-capabilities"),
  ].join(", ");
}

const byId = (nodes: readonly MapNode[]): Map<string, MapNode> =>
  new Map(nodes.map((node) => [node.id, node]));

/** "Level 3, capability. Permit to work / 1.1 Plan the work / 1.1.1 Define the job" (Where It Sits).
 * The root is named without its number, as the prototype does. */
export function pathText(nodes: readonly MapNode[], id: string): string {
  const lookup = byId(nodes);
  const chain: MapNode[] = [];
  let current = lookup.get(id);
  while (current) {
    chain.unshift(current);
    current = current.parent_id === null ? undefined : lookup.get(current.parent_id);
  }
  const target = lookup.get(id);
  if (!target) return NOT_RECORDED;
  const path = chain.map((node) => (node.level === 1 ? node.name : `${node.id} ${node.name}`));
  return `Level ${target.level}, ${levelWord(target.level)}. ${path.join(" / ")}`;
}

export interface TreeItem {
  id: string;
  name: string;
  level: 2 | 3 | 4;
  summary?: string;
  chips: ChipSpec[];
  children: TreeItem[];
}

/** The map's groups with what is under them. The root has no row (as the prototype): it appears in
 * the Details path and the counts. Siblings keep the stored order. */
export function buildTree(nodes: readonly MapNode[]): TreeItem[] {
  const children = new Map<string | null, MapNode[]>();
  for (const node of nodes) {
    const list = children.get(node.parent_id) ?? [];
    list.push(node);
    children.set(node.parent_id, list);
  }
  const item = (node: MapNode): TreeItem => {
    const below = (children.get(node.id) ?? []).map(item);
    const level = node.level as 2 | 3 | 4;
    const summary =
      level === 2
        ? plural(below.length, "capability", "capabilities")
        : level === 3
          ? plural(below.length, "sub-capability", "sub-capabilities")
          : undefined;
    return { id: node.id, name: node.name, level, summary, chips: chipsFor(node), children: below };
  };
  const roots = nodes.filter((node) => node.level === 1);
  return roots.flatMap((root) => (children.get(root.id) ?? []).map(item));
}

/** Every id that has children, for Expand All. */
export function expandableIds(items: readonly TreeItem[]): string[] {
  return items.flatMap((entry) =>
    entry.children.length > 0 ? [entry.id, ...expandableIds(entry.children)] : [],
  );
}

export interface PhaseHeaderModel {
  status: string;
  steps: { label: string; state: "done" | "current" | "upcoming" }[];
}

const STEP_LABELS = ["Describe", "Generate", "Review and Confirm"] as const;

function steps(current: 0 | 1 | 2 | 3): PhaseHeaderModel["steps"] {
  return STEP_LABELS.map((label, index) => ({
    label,
    state: index < current ? "done" : index === current ? "current" : "upcoming",
  }));
}

/** The chip word (drawn beside the Capability Map heading, UIR-04) and the phase header's steps. */
export function phaseHeader(state: FrameState): PhaseHeaderModel {
  const map = state.map;
  switch (state.stage) {
    case "describe":
      return { status: "In Progress", steps: steps(0) };
    case "generating":
    case "failed":
      return { status: "In Progress", steps: steps(1) };
    case "review":
      if (map?.from_baseline) {
        return {
          status: `Version ${map.version ?? ""}, Draft`.replace(" ,", ","),
          steps: steps(2),
        };
      }
      return { status: "Map to Confirm", steps: steps(2) };
    case "confirmed":
      return { status: `Baseline Version ${map?.version ?? ""}`.trim(), steps: steps(3) };
  }
}

export interface NoteModel {
  lead: string;
  text: string;
  /** FRM-22: the framework line, only for a generated map. */
  framework: string | null;
  tone: "warning" | "success";
}

/** The amber note over the map, in the three situations (M4 plan 3.4 and 3.5). */
export function noteFor(map: MapView, refineAvailable: boolean): NoteModel {
  const confirmed = map.state === "confirmed";
  if (map.mode === "generated") {
    const framework =
      map.framework === null
        ? null
        : map.framework.name === null
          ? "No recognised framework used."
          : `Structured using ${map.framework.name}: general knowledge, verify externally.${
              map.framework.why.trim() === "" ? "" : ` ${map.framework.why.trim()}`
            }`;
    if (confirmed) {
      // UIR-02: "Baseline confirmed." is said once, in a toast, and by the chip. What stays is the
      // standing caution that the map is a hypothesis.
      return {
        lead: "This map is a hypothesis.",
        text: "It comes from industry knowledge, not from evidence. Discover tests it against your documents.",
        framework,
        tone: "warning",
      };
    }
    return {
      lead: "This map is a hypothesis.",
      text: refineAvailable
        ? "It comes from industry knowledge, not from evidence. Review it, refine it with AI, then confirm it as the baseline. Discover tests it against your documents."
        : "It comes from industry knowledge, not from evidence. Review it, then confirm it as the baseline. Discover tests it against your documents.",
      framework,
      tone: "warning",
    };
  }
  if (confirmed) {
    return {
      lead: "Supplied model, imported as given.",
      text: "Discover tests it against your documents.",
      framework: null,
      tone: "warning",
    };
  }
  return {
    lead: "Supplied model, imported as given.",
    text: "Review it, then confirm it as the baseline. Discover tests it against your documents.",
    framework: null,
    tone: "warning",
  };
}

/** The footer hint of the dock. */
export function footHint(map: MapView, refineAvailable: boolean): string {
  if (map.state === "confirmed")
    return `Baseline version ${map.version ?? ""} is frozen.`.replace("  ", " ");
  if (map.from_baseline) {
    return `Version ${map.version ?? ""} is a draft. Review the changes, then confirm it.`;
  }
  return refineAvailable
    ? "Review the map, refine it if needed, then confirm it as the baseline."
    : "Review the map, then confirm it as the baseline.";
}

/** The header of the form before anything exists (the New Initiative page). */
export const DESCRIBE_HEADER: PhaseHeaderModel = { status: "In Progress", steps: steps(0) };

/** The label of the version after this one: 0.1 gives 0.2 (FRM-19). */
export function nextVersion(version: string | null): string {
  const current = Number((version ?? "0.0").split(".")[1] ?? 0);
  return `0.${Number.isFinite(current) ? current + 1 : 1}`;
}
