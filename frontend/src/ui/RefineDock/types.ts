/**
 * Where a proposal stands (spec 02 AIS-18, spec 04 FRM-16). Nothing changes until it is applied.
 *   pending    shown with Apply and Discard; the map has not changed
 *   applied    the change was made; Undo is offered while it can still be undone
 *   discarded  the person chose not to apply it
 *   undone     it was applied and then taken back
 * The prototype draws the first three; "undone" is not drawn (the prototype's Undo returns the
 * proposal to "discarded"). It is proposed, not approved.
 */
export type ProposalStatus = "pending" | "applied" | "discarded" | "undone";

export interface Proposal {
  id: string;
  /** What would change, for example: Add "Coordinate with the control room" to 3 Control the work. */
  title: string;
  /** One or two sentences on the change, in the smallest text. */
  detail: string;
  status: ProposalStatus;
  /** Whether Undo is offered on an applied proposal (a later change can make it unsafe to undo). */
  canUndo: boolean;
}

/** Why Apply and Undo are off for now (the baseline is frozen, or a run is going). Discard stays on. */
export interface ProposalBlock {
  /** The reason in words, shown once in the panel. */
  reason: string;
  /** The id of the element that shows it, so a disabled button can point at it. */
  noteId: string;
}

/** A line of the conversation. The text is plain text, never HTML. */
export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  /** Proposals the assistant offered with this message. */
  proposals: readonly Proposal[];
}

/** A request is running. The stage is the name the backend gives the step it is on, if it says. */
export interface RefinePending {
  stage: string | null;
}

/** An answer that could not be given (spec 02 AIS-13): what failed, and what was kept. */
export interface RefineFailure {
  message: string;
  kept: string;
  /** Whether a repeat is likely to help. Retry is offered either way; a failure a repeat may not
   * fix says so beside it. */
  retryable: boolean;
}
