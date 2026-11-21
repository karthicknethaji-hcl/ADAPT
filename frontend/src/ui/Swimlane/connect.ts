// Which steps a person may connect to while connect mode is on (DIS-13, R14). The rule is the
// prototype's: flows run left to right, a step cannot be joined to itself, an existing flow is not
// made twice, and a rejected step takes no flow. Every refusal has a reason, in words, so a person
// who cannot see the outline can still be told why a step is unavailable.
import type { SwimlaneFlow, SwimlaneLayout } from "./layoutSwimlane";

export type ConnectDirection = "next" | "prev";

export interface ConnectState {
  /** The step the person started from. */
  sourceId: string;
  /** next: choose the step that follows the source. prev: choose the one that comes before it. */
  direction: ConnectDirection;
  /** The steps that can be chosen. */
  targets: ReadonlySet<string>;
  /** Why each other step cannot be chosen, in words. */
  unavailable: Readonly<Record<string, string>>;
}

export const CONNECT_REASONS = {
  self: "This is the step you started from.",
  rejected: "A rejected step cannot take a flow.",
  exists: "A flow between these two steps already exists.",
  order: "Flows run left to right: a flow cannot go back to an earlier stage.",
} as const;

/** The sentence in the connect bar (the prototype's). */
export function connectText(sourceId: string, direction: ConnectDirection): string {
  return direction === "next"
    ? `Choose the step that follows ${sourceId}.`
    : `Choose the step that comes before ${sourceId}.`;
}

/**
 * Works out the targets and the reasons for the rest. Steps that are not on the map are not listed.
 * `rejectedIds` are steps that stay on the map but take no flow.
 */
export function connectTargets(
  layout: SwimlaneLayout,
  flows: readonly SwimlaneFlow[],
  sourceId: string,
  direction: ConnectDirection,
  rejectedIds: ReadonlySet<string> = new Set(),
): ConnectState {
  const column = new Map(layout.cards.map((card) => [card.stepId, card.columnIndex]));
  const existing = new Set(flows.map((flow) => `${flow.from}>${flow.to}`));
  const sourceColumn = column.get(sourceId);
  const targets = new Set<string>();
  const unavailable: Record<string, string> = {};
  for (const card of layout.cards) {
    const id = card.stepId;
    const [from, to] = direction === "next" ? [sourceId, id] : [id, sourceId];
    const fromColumn = column.get(from);
    const toColumn = column.get(to);
    let reason: string | null = null;
    if (id === sourceId) reason = CONNECT_REASONS.self;
    else if (rejectedIds.has(id)) reason = CONNECT_REASONS.rejected;
    else if (existing.has(`${from}>${to}`)) reason = CONNECT_REASONS.exists;
    else if (
      sourceColumn !== undefined &&
      fromColumn !== undefined &&
      toColumn !== undefined &&
      toColumn < fromColumn
    ) {
      reason = CONNECT_REASONS.order;
    }
    if (reason === null) targets.add(id);
    else unavailable[id] = reason;
  }
  return { sourceId, direction, targets, unavailable };
}
