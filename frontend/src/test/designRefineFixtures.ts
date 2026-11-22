// Synthetic answers from the Design Refine API, for tests. Nothing here is BASF text: the lines, the
// titles and the reasons are made up.
import { vi } from "vitest";
import * as refineApi from "../api/designRefine";
import type { DesignProposal, DesignRefineMessage, DesignRefineState } from "../api/designRefine";

export const FROZEN_REASON = "Version 0.1 is confirmed and frozen. Open version 0.2 to change it.";

export function refineProposal(overrides: Partial<DesignProposal> = {}): DesignProposal {
  return {
    id: "p-1",
    op: "change_disposition",
    title: "Change FG-002 to Local Process Change",
    detail: "Gap type Process. Evidence: TU-002.",
    reason: "The guide describes a manual step.",
    status: "pending",
    can_undo: false,
    ...overrides,
  };
}

export function refineMessage(overrides: Partial<DesignRefineMessage> = {}): DesignRefineMessage {
  return {
    id: "m-1",
    role: "user",
    text: "Check FG-002.",
    at: "2026-11-22T10:00:00Z",
    scope: { ids: ["FG-002"] },
    clarification: null,
    proposals: [],
    ...overrides,
  };
}

/** A conversation with one question and the assistant's answer holding the given proposals. */
export function offered(...proposals: DesignProposal[]): DesignRefineState {
  return designRefineState({
    messages: [
      refineMessage(),
      refineMessage({
        id: "m-2",
        role: "assistant",
        text: "I have proposed a change.",
        scope: null,
        proposals,
      }),
    ],
  });
}

export function designRefineState(overrides: Partial<DesignRefineState> = {}): DesignRefineState {
  return {
    messages: [],
    pills: ["Recheck the Not Evidenced lines", "Check the Must-Have values"],
    pending: null,
    failed: null,
    can_apply: true,
    cannot_apply_reason: null,
    prompt_version: 1,
    scope_ids: ["FG-001", "FG-002", "FG-003", "FG-004", "FG-005"],
    ...overrides,
  };
}

/** Stub the Refine calls. `state` is what getDesignRefine answers. Every change call is spied with
 * no answer of its own: a test that reaches one gives it one. */
export function stubDesignRefine(state: DesignRefineState = designRefineState()) {
  return {
    getDesignRefine: vi.spyOn(refineApi, "getDesignRefine").mockResolvedValue(state),
    askDesignRefine: vi.spyOn(refineApi, "askDesignRefine"),
    settleDesignRefine: vi.spyOn(refineApi, "settleDesignRefine"),
  };
}
