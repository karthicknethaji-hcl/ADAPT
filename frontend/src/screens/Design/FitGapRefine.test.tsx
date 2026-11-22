// Stories A5 and V4 (spec 06 5.3; spec 02 AIS-11, AIS-13, AIS-18, AIS-19): Refine with AI on the Fit-Gap
// and Requirements screen, through the real routes with the Design and Refine APIs stubbed. The model
// proposes, a person applies: a proposal changes nothing until Apply. The scope follows the selected
// line. Test data is synthetic.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import type { DesignRefineState } from "../../api/designRefine";
import { designRun, designState, stubDesign } from "../../test/designFixtures";
import {
  designRefineState,
  FROZEN_REASON,
  offered,
  refineMessage,
  refineProposal,
  stubDesignRefine,
} from "../../test/designRefineFixtures";
import { expectNoAxeViolations } from "../../test/axe";
import { homeEntry, response } from "../../test/fixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const ID = "ini-00000002";

async function open(refine: DesignRefineState = designRefineState(), enabled = true) {
  stubBackend(response([homeEntry({ id: ID, name: "Synthetic discovery" })]));
  const design = stubDesign(designState({ refine_enabled: enabled }));
  const stubs = stubDesignRefine(refine);
  const view = renderApp(`/initiatives/${ID}/design`);
  const user = userEvent.setup();
  await screen.findByRole("heading", { level: 1, name: "Design and Validate" });
  return { ...design, ...stubs, ...view, user };
}

const bar = () => screen.findByRole("button", { name: /^Refine with AI/ });
const dock = () => screen.getByRole("region", { name: "Refine with AI" });
const box = () => within(dock()).getByRole("textbox", { name: "Message to the AI" });

describe("A5, spec 06 5.3: the Refine bar of the fit-gap", () => {
  it("is a closed bar with the prototype's line and Scope: All lines, and the pills the backend returns", async () => {
    const { user } = await open();
    const closed = await bar();
    expect(closed).toHaveAttribute("aria-expanded", "false");
    expect(
      within(closed).getByText("Ask about dispositions and requirements."),
    ).toBeInTheDocument();
    expect(within(closed).getByText("Scope: All lines")).toBeInTheDocument();
    await user.click(closed);
    const pills = within(within(dock()).getByRole("group", { name: "Suggested requests" }));
    expect(pills.getAllByRole("button").map((b) => b.textContent)).toEqual([
      "Recheck the Not Evidenced lines",
      "Check the Must-Have values",
    ]);
  });

  it("draws nothing and makes no refine call when the backend says Refine is not available", async () => {
    const { getDesignRefine, askDesignRefine } = await open(designRefineState(), false);
    expect(screen.queryByRole("button", { name: /^Refine with AI/ })).toBeNull();
    expect(screen.queryByRole("region", { name: "Refine with AI" })).toBeNull();
    expect(screen.queryByText(/Refine with AI/)).toBeNull();
    expect(getDesignRefine).not.toHaveBeenCalled();
    expect(askDesignRefine).not.toHaveBeenCalled();
  });

  it("V4: the scope follows the selected line, and Use All Lines widens it again", async () => {
    const { user } = await open();
    await user.click(screen.getByRole("button", { name: "Select FG-002" }));
    expect(await screen.findByText("Scope: FG-002")).toBeInTheDocument();
    await user.click(await bar());
    await user.click(within(dock()).getByRole("button", { name: "Use All Lines" }));
    expect(await screen.findByText("Scope: All lines")).toBeInTheDocument();
    // choosing another line narrows the scope again
    await user.click(screen.getByRole("button", { name: "Select FG-003" }));
    expect(await screen.findByText("Scope: FG-003")).toBeInTheDocument();
  });

  it("asks with the message and the selected line as the scope, and shows the answer's card", async () => {
    const { user, askDesignRefine, getDesignRefine } = await open();
    askDesignRefine.mockResolvedValue(designRun());
    await user.click(screen.getByRole("button", { name: "Select FG-002" }));
    await user.click(await bar());
    await user.type(box(), "Is this really a fit?");
    getDesignRefine.mockResolvedValue(offered(refineProposal()));
    await user.click(within(dock()).getByRole("button", { name: "Send" }));
    await waitFor(() =>
      expect(askDesignRefine).toHaveBeenCalledWith(ID, {
        message: "Is this really a fit?",
        ids: ["FG-002"],
      }),
    );
    expect(await within(dock()).findByText("I have proposed a change.")).toBeInTheDocument();
    expect(within(dock()).getByText("Change FG-002 to Local Process Change")).toBeInTheDocument();
    // what would change, then the model's reason
    expect(
      within(dock()).getByText(
        "Gap type Process. Evidence: TU-002. Reason: The guide describes a manual step.",
      ),
    ).toBeInTheDocument();
  });

  it("sends all lines when nothing is selected", async () => {
    const { user, askDesignRefine } = await open();
    askDesignRefine.mockResolvedValue(designRun());
    await user.click(await bar());
    await user.click(
      within(dock()).getByRole("button", { name: "Recheck the Not Evidenced lines" }),
    );
    await user.click(within(dock()).getByRole("button", { name: "Send" }));
    await waitFor(() =>
      expect(askDesignRefine).toHaveBeenCalledWith(ID, {
        message: "Recheck the Not Evidenced lines",
        ids: "all",
      }),
    );
  });

  it("A5: a request being answered shows Thinking and the stage, with Cancel, and Send is off", async () => {
    const { user, cancelRun, getDesignRefine } = await open(
      designRefineState({
        messages: [refineMessage()],
        pending: { run_id: "run-0020", status: "running", stage: "Checking the proposal" },
      }),
    );
    cancelRun.mockResolvedValue(designRun({ status: "cancelling" }));
    await user.click(await bar());
    expect(within(dock()).getByText("Thinking…")).toBeInTheDocument();
    expect(within(dock()).getByText("Checking the proposal")).toBeInTheDocument();
    await user.type(box(), "More");
    expect(within(dock()).getByRole("button", { name: "Send" })).toBeDisabled();
    getDesignRefine.mockClear();
    await user.click(within(dock()).getByRole("button", { name: "Cancel" }));
    expect(cancelRun).toHaveBeenCalledWith(ID, "run-0020");
    await waitFor(() => expect(getDesignRefine).toHaveBeenCalled());
  });

  it("asks again while a request is being answered, and shows the card when it arrives", async () => {
    const { user, getDesignRefine } = await open(
      designRefineState({
        messages: [refineMessage()],
        pending: { run_id: "run-0020", status: "running", stage: null },
      }),
    );
    getDesignRefine.mockResolvedValue(offered(refineProposal()));
    await user.click(await bar());
    expect(
      await within(dock()).findByText(
        "Change FG-002 to Local Process Change",
        {},
        { timeout: 4000 },
      ),
    ).toBeInTheDocument();
    expect(within(dock()).queryByText("Thinking…")).toBeNull();
  });

  it("the closed bar says how many proposals wait for review", async () => {
    await open(offered(refineProposal(), refineProposal({ id: "p-2" })));
    expect(await bar()).toHaveTextContent("2 to review");
  });
});

describe("A5, V4, AIS-18: Apply, Discard and Undo", () => {
  it("Apply is sent to the backend, then the Design state is read again so the lines change", async () => {
    const { user, settleDesignRefine, getDesignRefine, getDesign } = await open(
      offered(refineProposal()),
    );
    const applied = offered(refineProposal({ status: "applied", can_undo: true }));
    settleDesignRefine.mockImplementation(() => {
      getDesignRefine.mockResolvedValue(applied);
      return Promise.resolve(applied);
    });
    await user.click(await bar());
    const before = getDesign.mock.calls.length;
    await user.click(within(dock()).getByRole("button", { name: "Apply" }));
    await waitFor(() => expect(settleDesignRefine).toHaveBeenCalledWith(ID, "p-1", "apply"));
    await waitFor(() => expect(getDesign.mock.calls.length).toBeGreaterThan(before));
    expect(await within(dock()).findByRole("button", { name: "Undo" })).toBeInTheDocument();
    expect(within(dock()).getByText("Applied")).toBeInTheDocument();
  });

  it("Discard changes nothing: the Design state is not read again", async () => {
    const { user, settleDesignRefine, getDesignRefine, getDesign } = await open(
      offered(refineProposal()),
    );
    const discarded = offered(refineProposal({ status: "discarded" }));
    settleDesignRefine.mockImplementation(() => {
      getDesignRefine.mockResolvedValue(discarded);
      return Promise.resolve(discarded);
    });
    await user.click(await bar());
    const before = getDesign.mock.calls.length;
    await user.click(within(dock()).getByRole("button", { name: "Discard" }));
    await waitFor(() => expect(settleDesignRefine).toHaveBeenCalledWith(ID, "p-1", "discard"));
    expect(await within(dock()).findByText("Discarded")).toBeInTheDocument();
    expect(getDesign.mock.calls.length).toBe(before);
  });

  it("Undo takes an applied proposal back and reads the Design state again", async () => {
    const { user, settleDesignRefine, getDesignRefine, getDesign } = await open(
      offered(refineProposal({ status: "applied", can_undo: true })),
    );
    const undone = offered(refineProposal({ status: "undone" }));
    settleDesignRefine.mockImplementation(() => {
      getDesignRefine.mockResolvedValue(undone);
      return Promise.resolve(undone);
    });
    await user.click(await bar());
    const before = getDesign.mock.calls.length;
    await user.click(within(dock()).getByRole("button", { name: "Undo" }));
    await waitFor(() => expect(settleDesignRefine).toHaveBeenCalledWith(ID, "p-1", "undo"));
    await waitFor(() => expect(getDesign.mock.calls.length).toBeGreaterThan(before));
    expect(await within(dock()).findByText("Undone")).toBeInTheDocument();
  });

  it("a refusal to apply shows the backend's own sentence and leaves the card as it was", async () => {
    const { user, settleDesignRefine } = await open(offered(refineProposal()));
    settleDesignRefine.mockRejectedValue(
      new ApiError(
        "x",
        409,
        null,
        "The line changed after this was proposed. Nothing was changed.",
      ),
    );
    await user.click(await bar());
    await user.click(within(dock()).getByRole("button", { name: "Apply" }));
    expect(
      await screen.findByText("The line changed after this was proposed. Nothing was changed."),
    ).toBeInTheDocument();
    expect(within(dock()).getByRole("button", { name: "Apply" })).toBeEnabled();
  });

  it("a confirmed version turns Apply off with the frozen sentence, and Discard stays on", async () => {
    const { user } = await open(
      designRefineState({
        ...offered(refineProposal()),
        can_apply: false,
        cannot_apply_reason: FROZEN_REASON,
      }),
    );
    await user.click(await bar());
    expect(within(dock()).getByRole("button", { name: "Apply" })).toBeDisabled();
    expect(within(dock()).getByRole("button", { name: "Discard" })).toBeEnabled();
    expect(within(dock()).getByText(FROZEN_REASON)).toBeInTheDocument();
  });

  it("Undo is off with the reason while Apply is blocked", async () => {
    const { user } = await open(
      designRefineState({
        ...offered(refineProposal({ status: "applied", can_undo: true })),
        can_apply: false,
        cannot_apply_reason: FROZEN_REASON,
      }),
    );
    await user.click(await bar());
    expect(within(dock()).getByRole("button", { name: "Undo" })).toBeDisabled();
    expect(within(dock()).getByText(FROZEN_REASON)).toBeInTheDocument();
  });

  it("a recheck card says it is not undone, and offers no Undo once applied", async () => {
    const recheck = refineProposal({
      id: "p-3",
      op: "request_recheck",
      title: "Classify FG-005 again",
      detail: "Hint: look at page 9. This makes a new classification; it is not undone.",
      reason: "The first reading may have missed a page.",
    });
    const { user, settleDesignRefine, getDesignRefine, getDesign } = await open(offered(recheck));
    expect(await bar()).toBeInTheDocument();
    await user.click(await bar());
    expect(
      within(dock()).getByText(/This makes a new classification; it is not undone\./),
    ).toBeInTheDocument();
    const applied = offered({ ...recheck, status: "applied", can_undo: false });
    settleDesignRefine.mockImplementation(() => {
      getDesignRefine.mockResolvedValue(applied);
      return Promise.resolve(applied);
    });
    // an applied recheck starts a fit-gap run, which the page already polls
    getDesign.mockResolvedValue(
      designState({ refine_enabled: true, run_kind: "fitgap", run: designRun() }),
    );
    await user.click(within(dock()).getByRole("button", { name: "Apply" }));
    await waitFor(() => expect(settleDesignRefine).toHaveBeenCalledWith(ID, "p-3", "apply"));
    expect(await screen.findByRole("heading", { name: "Running the Fit-Gap" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
  });
});

describe("A5, AIS-13: a request that could not be sent or answered", () => {
  it("a refused request shows the backend's own words in the dock", async () => {
    const { user, askDesignRefine } = await open();
    askDesignRefine.mockRejectedValue(
      new ApiError(
        "x",
        422,
        null,
        "Part of what you chose is not here any more. Nothing was changed.",
      ),
    );
    await user.click(await bar());
    await user.type(box(), "Look at it.");
    await user.click(within(dock()).getByRole("button", { name: "Send" }));
    expect(
      await within(dock()).findByText(/Part of what you chose is not here any more/),
    ).toBeInTheDocument();
    // what was typed is kept
    expect(box()).toHaveValue("Look at it.");
  });

  it("a failed request says what failed and offers Retry, which sends the same request again", async () => {
    const { user, askDesignRefine } = await open(
      designRefineState({
        messages: [refineMessage({ text: "Who signs?" })],
        failed: {
          run_id: "run-0009",
          message: "The model's reply did not pass its checks.",
          kept: "Nothing was changed.",
          retryable: true,
        },
      }),
    );
    askDesignRefine.mockResolvedValue(designRun());
    await user.click(await bar());
    expect(within(dock()).getByText(/did not pass its checks/)).toBeInTheDocument();
    await user.click(within(dock()).getByRole("button", { name: /Retry/ }));
    await waitFor(() =>
      expect(askDesignRefine).toHaveBeenCalledWith(ID, { message: "Who signs?", ids: ["FG-002"] }),
    );
  });
});

describe("FND-17: the dock is operated by keyboard and passes axe", () => {
  it("opens with Enter on the bar, sends with Tab and Enter, and Minimize puts focus back on the bar", async () => {
    const { user, askDesignRefine } = await open();
    askDesignRefine.mockResolvedValue(designRun());
    const closed = await bar();
    closed.focus();
    await user.keyboard("{Enter}");
    expect(box()).toHaveFocus();
    await user.keyboard("Check the lines");
    await user.tab();
    expect(within(dock()).getByRole("button", { name: "Send" })).toHaveFocus();
    await user.keyboard("{Enter}");
    await waitFor(() =>
      expect(askDesignRefine).toHaveBeenCalledWith(ID, { message: "Check the lines", ids: "all" }),
    );
    await user.click(within(dock()).getByRole("button", { name: "Minimize chat" }));
    expect(await bar()).toHaveFocus();
  });

  it("Apply and Discard are reached and pressed with the keyboard", async () => {
    const { user, settleDesignRefine } = await open(offered(refineProposal()));
    settleDesignRefine.mockResolvedValue(offered(refineProposal({ status: "discarded" })));
    const closed = await bar();
    closed.focus();
    await user.keyboard("{Enter}");
    const apply = within(dock()).getByRole("button", { name: "Apply" });
    apply.focus();
    await user.tab();
    expect(within(dock()).getByRole("button", { name: "Discard" })).toHaveFocus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(settleDesignRefine).toHaveBeenCalledWith(ID, "p-1", "discard"));
  });

  it("has no accessibility violations with the dock open and a card on screen", async () => {
    const { user, container } = await open(offered(refineProposal()));
    await user.click(await bar());
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("has no accessibility violations with the bar closed", async () => {
    const { container } = await open();
    await bar();
    await expectNoAxeViolations(container, { wholePage: true });
  });
});
