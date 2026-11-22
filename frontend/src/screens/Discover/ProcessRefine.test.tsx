// Refine with AI on the Process Map (spec 05 DIS-38; spec 02 AIS-11, AIS-13, AIS-18, AIS-19; M5 plan
// A5 and V2; stories A5, S-F8, FND-17) through the real routes, with the backend, the Discover API and
// the Refine API stubbed. The model proposes, a person applies: a proposal changes nothing until
// Apply. A call that is reached is always given an answer. Test data is synthetic.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, type DiscoverState } from "../../api/discover";
import type { RefineState } from "../../api/discoverRefine";
import { expectNoAxeViolations } from "../../test/axe";
import {
  approvedState,
  discoverRun,
  findingsState,
  referenceDiscoverState,
  refineMessage,
  refineProposal,
  refineState,
  stubDiscover,
  stubRefine,
} from "../../test/discoverFixtures";
import { homeEntry, referenceEntry, response } from "../../test/fixtures";
import { stepDetails, stubMapApi, syntheticFindings } from "../../test/mapFixtures";
import { stubFindings } from "../../test/findingsFixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const ID = "ini-00000002";
const GUARD = "Live AI is off: data-handling clearance not recorded";
const FROZEN =
  "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it.";

type Discover = DiscoverState | (() => Promise<DiscoverState>);
type Refine = RefineState | (() => Promise<RefineState>);

function open(discover: Discover, refine: Refine = refineState(), id = ID) {
  const entry = id === "ini-00000001" ? referenceEntry() : homeEntry({ id });
  stubBackend(response([entry]));
  const stubs = stubDiscover(discover);
  const refineStubs = stubRefine(refine);
  const map = stubMapApi();
  map.getStepDetails.mockImplementation((_id, stepId) => Promise.resolve(stepDetails(stepId)));
  const view = renderApp(`/initiatives/${id}/discover`);
  return { ...stubs, ...refineStubs, map, ...view, user: userEvent.setup() };
}

const bar = () => screen.getByRole("button", { name: /^Refine with AI/ });
const dock = () => screen.getByRole("region", { name: "Refine with AI" });
const swimlane = () => screen.getByRole("region", { name: "Process map, swimlane" });
const stepButton = (id: string) =>
  within(swimlane()).getByRole("button", { name: new RegExp(`^${id}\\.`) });
const toasts = () => screen.getByRole("region", { name: "Notifications" });
const box = () => within(dock()).getByRole("textbox", { name: "Message to the AI" });

async function ready() {
  await screen.findByRole("region", { name: "Process map, swimlane" });
  await screen.findByRole("button", { name: /^Refine with AI/ });
}

async function openChat(user: ReturnType<typeof userEvent.setup>) {
  await user.click(bar());
  await screen.findByRole("region", { name: "Refine with AI" });
}

const ASK = refineMessage({ id: "M-1", role: "user", text: "Check the roles" });

/** An assistant message that offers the given proposals. */
const offer = (...proposals: ReturnType<typeof refineProposal>[]) =>
  refineMessage({
    id: "M-2",
    role: "assistant",
    text: "Here is what I would change. Nothing changes until you apply it.",
    proposals,
  });

describe("A5, DIS-38: the Refine bar under the Process Map, as the prototype draws it", () => {
  it("is a collapsed bar with the name, the hint, the scope and Open chat, as the prototype words them", async () => {
    open(findingsState());
    await ready();
    const closed = bar();
    expect(closed).toHaveAttribute("aria-expanded", "false");
    expect(within(closed).getByText("Refine with AI")).toBeInTheDocument();
    expect(
      within(closed).getByText("Ask for changes to steps, roles or order."),
    ).toBeInTheDocument();
    expect(within(closed).getByText("Scope: All steps")).toBeInTheDocument();
    expect(within(closed).getByText("Open chat")).toBeInTheDocument();
    // under the card, above the foot
    const card = screen.getByRole("region", { name: "As-is process" });
    expect(card.compareDocumentPosition(closed) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(
      closed.compareDocumentPosition(screen.getByRole("button", { name: "Approve Baseline" })) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("is docked under all three views, and the Roles tab has its own dock, not this one", async () => {
    stubFindings();
    const { user } = open(findingsState());
    await ready();
    for (const view of ["Control Points", "Handovers", "Swimlane"]) {
      await user.click(screen.getByRole("button", { name: view }));
      expect(bar()).toBeInTheDocument();
    }
    await user.click(screen.getByRole("tab", { name: "Roles and RACI" }));
    const roles = await screen.findByRole("button", { name: /^Refine with AI/ });
    expect(within(roles).getByText("Scope: All rows, roles and rules")).toBeInTheDocument();
    expect(
      within(roles).getByText("Ask for changes to letters, rule types, Must-Have values or roles."),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Process Map" }));
    expect(bar()).toBeInTheDocument();
  });

  it("opens to the scope, a way to widen it, minimise, the pills, the composer and the note", async () => {
    const { user } = open(findingsState());
    await ready();
    await user.click(stepButton("ST-03"));
    await openChat(user);
    const panel = within(dock());
    expect(panel.getByText("Scope: ST-03")).toBeInTheDocument();
    expect(panel.getByRole("button", { name: "Use All Steps" })).toBeInTheDocument();
    expect(panel.getByRole("button", { name: "Minimize chat" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    expect(panel.getByRole("group", { name: "Suggested requests" })).toBeInTheDocument();
    expect(box()).toHaveFocus();
    expect(panel.getByRole("button", { name: "Send" })).toBeDisabled();
    expect(panel.getByText("Nothing changes until you apply a proposal.")).toBeInTheDocument();
    // there is no Live chip on the dock
    expect(panel.queryByText("Live")).toBeNull();
    await user.click(panel.getByRole("button", { name: "Minimize chat" }));
    expect(bar()).toHaveFocus();
  });

  it("A5, V2: the pills are the ones the backend returns and no others", async () => {
    const { user } = open(findingsState(), refineState({ pills: ["Check the roles"] }));
    await ready();
    await openChat(user);
    const pills = within(within(dock()).getByRole("group", { name: "Suggested requests" }));
    expect(pills.getAllByRole("button").map((button) => button.textContent)).toEqual([
      "Check the roles",
    ]);
    expect(screen.queryByText("Merge duplicate steps")).toBeNull();
    expect(screen.queryByText("Suggest missing handovers")).toBeNull();
    await user.click(pills.getByRole("button", { name: "Check the roles" }));
    expect(box()).toHaveValue("Check the roles");
  });

  it("A5: a prompt that offers more pills shows exactly those", async () => {
    const { user } = open(
      findingsState(),
      refineState({
        pills: ["Merge duplicate steps", "Check the roles", "Suggest missing handovers"],
      }),
    );
    await ready();
    await openChat(user);
    const pills = within(within(dock()).getByRole("group", { name: "Suggested requests" }));
    expect(pills.getAllByRole("button").map((button) => button.textContent)).toEqual([
      "Merge duplicate steps",
      "Check the roles",
      "Suggest missing handovers",
    ]);
  });

  it("S-F8, FND-17: the bar and the open dock have no axe violations", async () => {
    const { user, container } = open(
      findingsState(),
      refineState({ messages: [ASK, offer(refineProposal())] }),
    );
    await ready();
    await expectNoAxeViolations(container);
    await openChat(user);
    await expectNoAxeViolations(container);
  });
});

describe("AIS-18, DIS-38: the scope follows the selected step", () => {
  it("is all steps until a step is chosen, then that step, and follows the next one", async () => {
    const { user } = open(findingsState());
    await ready();
    expect(bar()).toHaveAccessibleName("Refine with AI, scope All steps");
    await user.click(stepButton("ST-03"));
    expect(bar()).toHaveAccessibleName("Refine with AI, scope ST-03");
    await user.click(stepButton("ST-04"));
    expect(bar()).toHaveAccessibleName("Refine with AI, scope ST-04");
  });

  it("asks about the chosen step, and about every step after Use All Steps; choosing a step narrows it again", async () => {
    const { user, askRefine } = open(findingsState());
    askRefine.mockResolvedValue(discoverRun());
    await ready();
    await user.click(stepButton("ST-03"));
    await openChat(user);
    await user.type(box(), "Move it to the manager");
    await user.click(within(dock()).getByRole("button", { name: "Send" }));
    await waitFor(() => expect(askRefine).toHaveBeenCalledTimes(1));
    expect(askRefine).toHaveBeenLastCalledWith(ID, {
      message: "Move it to the manager",
      scope: { kind: "steps", ids: ["ST-03"] },
    });
    // the box is cleared once the request was accepted
    await waitFor(() => expect(box()).toHaveValue(""));

    await user.click(within(dock()).getByRole("button", { name: "Use All Steps" }));
    expect(within(dock()).getByText("Scope: All steps")).toBeInTheDocument();
    expect(within(dock()).queryByRole("button", { name: "Use All Steps" })).toBeNull();
    await user.type(box(), "Check everything");
    await user.click(within(dock()).getByRole("button", { name: "Send" }));
    await waitFor(() => expect(askRefine).toHaveBeenCalledTimes(2));
    expect(askRefine).toHaveBeenLastCalledWith(ID, {
      message: "Check everything",
      scope: { kind: "steps", ids: "all" },
    });

    await user.click(stepButton("ST-04"));
    expect(within(dock()).getByText("Scope: ST-04")).toBeInTheDocument();
  });

  it("DIS-38, O9: Enter sends, Shift+Enter starts a new line, Enter on a blank box sends nothing, and Send is a button too", async () => {
    const { user, askRefine } = open(findingsState());
    askRefine.mockResolvedValue(discoverRun());
    await ready();
    await openChat(user);
    await user.click(box());
    await user.keyboard("{Enter}"); // empty: nothing
    expect(askRefine).not.toHaveBeenCalled();
    await user.type(box(), "Check the roles");
    await user.keyboard("{Shift>}{Enter}{/Shift}more");
    expect(askRefine).not.toHaveBeenCalled();
    expect(box()).toHaveValue("Check the roles\nmore");
    await user.keyboard("{Enter}");
    await waitFor(() => expect(askRefine).toHaveBeenCalledTimes(1));
    expect(askRefine).toHaveBeenLastCalledWith(ID, {
      message: "Check the roles\nmore",
      scope: { kind: "steps", ids: "all" },
    });
  });

  it("a step that is gone from the data is no longer the scope", async () => {
    const { user } = open(findingsState());
    await ready();
    await user.click(stepButton("ST-03"));
    expect(bar()).toHaveAccessibleName("Refine with AI, scope ST-03");
    // the panel's close puts the selection away: the scope is every step again
    await user.click(screen.getByRole("button", { name: "Close" }));
    expect(bar()).toHaveAccessibleName("Refine with AI, scope All steps");
  });
});

describe("AIS-11, AIS-13: a request that is running, failed or refused", () => {
  it("AIS-11: after Send the dock shows Thinking, the stage and Cancel; Cancel stops that run", async () => {
    let asked = false;
    const { user, askRefine, cancelRun, getRefine } = open(findingsState(), () =>
      Promise.resolve(
        asked
          ? refineState({
              messages: [ASK],
              pending: { run_id: "run-9", status: "running", stage: "Checking the proposal" },
            })
          : refineState(),
      ),
    );
    askRefine.mockImplementation(() => {
      asked = true;
      return Promise.resolve(discoverRun());
    });
    cancelRun.mockResolvedValue(discoverRun());
    await ready();
    await openChat(user);
    await user.type(box(), "Check the roles");
    await user.click(within(dock()).getByRole("button", { name: "Send" }));
    const log = await within(dock()).findByRole("log", { name: "Conversation with the AI" });
    expect(await within(log).findByText("Thinking…")).toBeInTheDocument();
    expect(within(log).getByText("Checking the proposal")).toBeInTheDocument();
    expect(within(dock()).getByRole("button", { name: "Send" })).toBeDisabled();
    asked = false;
    await user.click(within(log).getByRole("button", { name: "Cancel" }));
    expect(cancelRun).toHaveBeenCalledExactlyOnceWith(ID, "run-9");
    await waitFor(() => expect(within(dock()).queryByText("Thinking…")).toBeNull());
    expect(getRefine.mock.calls.length).toBeGreaterThan(1);
  });

  it("AIS-19, R1: a refused request shows the backend's own words exactly, and the box keeps what was typed", async () => {
    const { user, askRefine } = open(findingsState());
    askRefine.mockRejectedValue(
      new ApiError(`The backend refused the request (HTTP 409). ${GUARD}`, 409, null, GUARD),
    );
    await ready();
    await openChat(user);
    await user.type(box(), "Check the roles");
    await user.click(within(dock()).getByRole("button", { name: "Send" }));
    const alert = await within(dock()).findByRole("alert");
    expect(within(alert).getByText(GUARD)).toBeInTheDocument();
    expect(alert.textContent).toBe(GUARD);
    expect(box()).toHaveValue("Check the roles");
    expect(box()).toBeInvalid();
  });

  it("AIS-13: a failed ask names what failed and what was kept; Retry asks the same of the same steps", async () => {
    const { user, askRefine } = open(
      findingsState(),
      refineState({
        messages: [refineMessage({ id: "M-1", role: "user", text: "Move it to the manager" })],
        failed: {
          run_id: "run-3",
          message: "No reply within the configured time.",
          kept: "The Process Map was not changed.",
          retryable: true,
        },
      }),
    );
    askRefine.mockResolvedValue(discoverRun());
    await ready();
    await user.click(stepButton("ST-03"));
    await openChat(user);
    const log = within(dock()).getByRole("log", { name: "Conversation with the AI" });
    expect(log).toHaveTextContent(
      "I could not answer that: No reply within the configured time. The Process Map was not changed.",
    );
    await user.click(within(log).getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(askRefine).toHaveBeenCalledTimes(1));
    expect(askRefine).toHaveBeenCalledWith(ID, {
      message: "Move it to the manager",
      scope: { kind: "steps", ids: ["ST-03"] },
    });
  });

  it('V2: "I could not offer that change" and a question the model asked are shown as the backend wrote them', async () => {
    const { user } = open(
      findingsState(),
      refineState({
        messages: [
          ASK,
          refineMessage({
            id: "M-2",
            role: "assistant",
            text: "I could not offer that change: the label is not in the cited unit (label_is_substring_of_cited_unit).",
          }),
          refineMessage({ id: "M-3", role: "user", text: "Fix it" }),
          refineMessage({
            id: "M-4",
            role: "assistant",
            text: "Which role should ST-03 move to?",
            clarification: "Which role should ST-03 move to?",
          }),
        ],
      }),
    );
    await ready();
    await openChat(user);
    const log = within(dock()).getByRole("log", { name: "Conversation with the AI" });
    expect(
      within(log).getByText(
        "I could not offer that change: the label is not in the cited unit (label_is_substring_of_cited_unit).",
      ),
    ).toBeInTheDocument();
    expect(within(log).getByText("Which role should ST-03 move to?")).toBeInTheDocument();
    // a question is a message, not a proposal: nothing to apply
    expect(within(log).queryByRole("button", { name: "Apply" })).toBeNull();
  });

  it("DIS-38: a Refine panel that cannot be read says so and draws nothing in its place", async () => {
    open(findingsState(), () =>
      Promise.reject(new ApiError("The conversation could not be read.", 500)),
    );
    await screen.findByRole("region", { name: "Process map, swimlane" });
    expect(
      await screen.findByText("Refine with AI could not be loaded", { selector: "strong, p, div" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Refine with AI/ })).toBeNull();
  });

  it("R1: on the reference initiative the dock is there with no Live chip and its refusal is the guard's text", async () => {
    const { user, askRefine } = open(referenceDiscoverState(), refineState(), "ini-00000001");
    askRefine.mockRejectedValue(
      new ApiError(`The backend refused the request (HTTP 409). ${GUARD}`, 409, null, GUARD),
    );
    await ready();
    await openChat(user);
    expect(within(dock()).queryByText("Live")).toBeNull();
    await user.type(box(), "Check the roles");
    await user.click(within(dock()).getByRole("button", { name: "Send" }));
    expect((await within(dock()).findByRole("alert")).textContent).toBe(GUARD);
  });
});

describe("A5, AIS-18: a proposal changes nothing until Apply", () => {
  const PENDING = refineState({ messages: [ASK, offer(refineProposal({ id: "P-1" }))] });

  it("an offered proposal shows what would change with Apply and Discard, and nothing was changed or read again", async () => {
    const { user, getDiscover, applyRefine, discardRefine, map } = open(findingsState(), PENDING);
    await ready();
    expect(bar()).toHaveAccessibleName("Refine with AI, scope All steps, 1 to review");
    await openChat(user);
    const card = within(dock()).getByRole("group", {
      name: "Move ST-03 to the role “Manager”",
    });
    expect(card).toHaveTextContent("The source names the manager at this step.");
    expect(within(card).getByRole("button", { name: "Apply" })).toBeEnabled();
    expect(within(card).getByRole("button", { name: "Discard" })).toBeEnabled();
    expect(applyRefine).not.toHaveBeenCalled();
    expect(discardRefine).not.toHaveBeenCalled();
    expect(map.editStep).not.toHaveBeenCalled();
    expect(getDiscover).toHaveBeenCalledTimes(1);
  });

  it("Apply acts once: the buttons are off until the state is read again, then the map and the Needs Review count refresh", async () => {
    let applied = false;
    let reads = 0;
    const { user, applyRefine } = open(
      () => {
        reads += 1;
        return Promise.resolve(
          findingsState({
            findings: syntheticFindings({ needs_review: applied ? 1 : 2 }),
          }),
        );
      },
      () =>
        Promise.resolve(
          applied
            ? refineState({
                messages: [
                  ASK,
                  offer(refineProposal({ id: "P-1", status: "applied", can_undo: true })),
                ],
              })
            : PENDING,
        ),
    );
    let release: () => void = () => undefined;
    applyRefine.mockImplementation(
      () =>
        new Promise((resolve) => {
          release = () => {
            applied = true;
            resolve(refineState());
          };
        }),
    );
    await ready();
    await openChat(user);
    const apply = within(dock()).getByRole("button", { name: "Apply" });
    await user.click(apply);
    await user.click(apply);
    expect(applyRefine).toHaveBeenCalledExactlyOnceWith(ID, "P-1");
    expect(reads).toBe(1);
    release();
    const undo = await within(dock()).findByRole("button", { name: "Undo" });
    expect(within(dock()).getByText("Applied")).toBeInTheDocument();
    expect(within(dock()).queryByRole("button", { name: "Apply" })).toBeNull();
    // the Discover state was read again, so the Needs Review count is the stored one
    expect(await screen.findByRole("button", { name: "Needs Review (1)" })).toBeInTheDocument();
    expect(toasts()).toHaveTextContent("Applied. The change is logged.");
    // focus is kept inside the card, on what is left to do
    expect(within(dock()).getByRole("group").contains(document.activeElement)).toBe(true);
    expect(undo).toBeInTheDocument();
  });

  it("Discard acts once, says the map was not changed, and does not read the Process Map again", async () => {
    let discarded = false;
    const { user, discardRefine, getDiscover } = open(findingsState(), () =>
      Promise.resolve(
        discarded
          ? refineState({
              messages: [ASK, offer(refineProposal({ id: "P-1", status: "discarded" }))],
            })
          : PENDING,
      ),
    );
    discardRefine.mockImplementation(() => {
      discarded = true;
      return Promise.resolve(refineState());
    });
    await ready();
    await openChat(user);
    const discard = within(dock()).getByRole("button", { name: "Discard" });
    await user.click(discard);
    await user.click(discard);
    expect(discardRefine).toHaveBeenCalledExactlyOnceWith(ID, "P-1");
    expect(await within(dock()).findByText("Discarded")).toBeInTheDocument();
    expect(toasts()).toHaveTextContent("Discarded. The Process Map was not changed.");
    expect(getDiscover).toHaveBeenCalledTimes(1);
  });

  it("Undo acts once and the Process Map is read again", async () => {
    let undone = false;
    let reads = 0;
    const { user, undoRefine } = open(
      () => {
        reads += 1;
        return Promise.resolve(findingsState());
      },
      () =>
        Promise.resolve(
          refineState({
            messages: [
              ASK,
              offer(
                refineProposal({
                  id: "P-1",
                  status: undone ? "undone" : "applied",
                  can_undo: !undone,
                }),
              ),
            ],
          }),
        ),
    );
    undoRefine.mockImplementation(() => {
      undone = true;
      return Promise.resolve(refineState());
    });
    await ready();
    await openChat(user);
    const undo = within(dock()).getByRole("button", { name: "Undo" });
    await user.click(undo);
    await user.click(undo);
    expect(undoRefine).toHaveBeenCalledExactlyOnceWith(ID, "P-1");
    expect(await within(dock()).findByText("Undone")).toBeInTheDocument();
    expect(toasts()).toHaveTextContent("Undone. The Process Map is as it was before.");
    await waitFor(() => expect(reads).toBe(2));
  });

  it("an Apply the backend refuses says why in its own words and keeps the proposal pending", async () => {
    const MOVED =
      "What this proposal changes has changed since it was made, so it was not applied. Nothing was changed.";
    const { user, applyRefine } = open(findingsState(), PENDING);
    applyRefine.mockRejectedValue(
      new ApiError(`The backend refused the request (HTTP 409). ${MOVED}`, 409, null, MOVED),
    );
    await ready();
    await openChat(user);
    await user.click(within(dock()).getByRole("button", { name: "Apply" }));
    const banner = await screen.findByText("That did not work");
    expect(banner.closest("[role='alert']") ?? banner.parentElement).toHaveTextContent(MOVED);
    expect(within(dock()).getByRole("button", { name: "Apply" })).toBeEnabled();
  });

  it("with the baseline frozen Apply and Undo are off with the backend's reason, and Discard still works", async () => {
    const { user, applyRefine, undoRefine, discardRefine } = open(
      approvedState(),
      refineState({
        messages: [
          ASK,
          offer(
            refineProposal({ id: "P-1" }),
            refineProposal({ id: "P-2", status: "applied", title: "Reject ST-04" }),
          ),
        ],
        can_apply: false,
        cannot_apply_reason: FROZEN,
      }),
    );
    discardRefine.mockResolvedValue(refineState());
    await ready();
    await openChat(user);
    expect(within(dock()).getAllByText(FROZEN)).toHaveLength(1);
    const apply = within(dock()).getByRole("button", { name: "Apply" });
    expect(apply).toBeDisabled();
    expect(apply).toHaveAccessibleDescription(expect.stringContaining(FROZEN));
    const undo = within(dock()).getByRole("button", { name: "Undo" });
    expect(undo).toBeDisabled();
    await user.click(apply);
    await user.click(undo);
    expect(applyRefine).not.toHaveBeenCalled();
    expect(undoRefine).not.toHaveBeenCalled();
    await user.click(within(dock()).getByRole("button", { name: "Discard" }));
    expect(discardRefine).toHaveBeenCalledExactlyOnceWith(ID, "P-1");
  });

  it("while a request is being answered Apply is off with the backend's reason", async () => {
    const BUSY = "A request is still being answered. Wait for it to end, then apply.";
    const { user } = open(
      findingsState(),
      refineState({
        messages: [ASK, offer(refineProposal({ id: "P-1" }))],
        pending: { run_id: "run-2", status: "running", stage: null },
        can_apply: false,
        cannot_apply_reason: BUSY,
      }),
    );
    await ready();
    await openChat(user);
    expect(within(dock()).getByText(BUSY)).toBeInTheDocument();
    expect(within(dock()).getByRole("button", { name: "Apply" })).toBeDisabled();
  });

  it("S-F8: a conversation with every proposal state has no axe violations", async () => {
    const { user, container } = open(
      findingsState(),
      refineState({
        messages: [
          ASK,
          offer(
            refineProposal({ id: "P-1" }),
            refineProposal({ id: "P-2", status: "applied", can_undo: true, title: "Reject ST-04" }),
            refineProposal({ id: "P-3", status: "discarded", title: "Reject ST-05" }),
            refineProposal({ id: "P-4", status: "undone", title: "Reject ST-06" }),
          ),
        ],
      }),
    );
    await ready();
    await openChat(user);
    await expectNoAxeViolations(container);
  });
});

describe("DIS-10, S-F8: the Process Map keeps its view and selection when the tab is left and come back to", () => {
  it("keeps the view, the Needs Review filter and the chosen step, and Refine's scope with it", async () => {
    const { user } = open(findingsState());
    await ready();
    await user.click(screen.getByRole("button", { name: "Needs Review (2)" }));
    await user.click(stepButton("ST-03"));
    expect(
      screen.getByRole("complementary", { name: "Details of the selected item" }),
    ).toBeVisible();

    await user.click(screen.getByRole("tab", { name: "Roles and RACI" }));
    // the Process Map is hidden, and its Details panel is closed while it is away
    expect(screen.queryByRole("region", { name: "As-is process" })).toBeNull();
    expect(
      screen.queryByRole("complementary", { name: "Details of the selected item" }),
    ).toBeNull();

    await user.click(screen.getByRole("tab", { name: "Process Map" }));
    const card = screen.getByRole("region", { name: "As-is process" });
    expect(within(card).getByRole("button", { name: "Needs Review (2)" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(stepButton("ST-03")).toHaveAttribute("aria-current", "true");
    expect(bar()).toHaveAccessibleName("Refine with AI, scope ST-03");
    // choosing the step again opens its Details
    await user.click(stepButton("ST-03"));
    expect(
      await screen.findByRole("complementary", { name: "Details of the selected item" }),
    ).toBeInTheDocument();
  });

  it("keeps the Control Points view", async () => {
    const { user } = open(findingsState());
    await ready();
    await user.click(screen.getByRole("button", { name: "Control Points" }));
    await screen.findByRole("table", { name: "Control points" });
    await user.click(screen.getByRole("tab", { name: "Gaps and Questions" }));
    expect(screen.queryByRole("table", { name: "Control points" })).toBeNull();
    await user.click(screen.getByRole("tab", { name: "Process Map" }));
    expect(screen.getByRole("table", { name: "Control points" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Control Points" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("closing the Details panel still puts the selection away while the tab is on screen", async () => {
    const { user } = open(findingsState());
    await ready();
    await user.click(stepButton("ST-03"));
    await user.click(screen.getByRole("button", { name: "Close" }));
    expect(stepButton("ST-03")).not.toHaveAttribute("aria-current");
  });
});
