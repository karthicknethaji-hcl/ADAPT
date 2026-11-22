// Stories D8 and A4 (spec 05 DIS-45; spec 02 AIS-11, AIS-13, AIS-18, AIS-19): Refine with AI on the
// Roles and RACI tab and on Gaps and Questions, through the real routes with the findings and refine
// APIs stubbed. The model proposes, a person applies: a proposal changes nothing until Apply. The
// scope follows what is selected on the Roles tab. Test data is synthetic.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../../api/discover";
import type { FindingsProposal } from "../../../api/discoverFindingsRefine";
import { referenceDiscoverState, stubDiscover, discoverRun } from "../../../test/discoverFixtures";
import { refineState, rolesState, stubFindings } from "../../../test/findingsFixtures";
import { expectNoAxeViolations } from "../../../test/axe";
import { referenceEntry, response } from "../../../test/fixtures";
import { renderApp, stubBackend } from "../../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const REF_ID = "ini-00000001";
const FROZEN =
  "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it.";

async function open(tab: "Roles and RACI" | "Gaps and Questions", refine = refineState()) {
  stubBackend(response([referenceEntry()]));
  stubDiscover(referenceDiscoverState());
  const stubs = stubFindings({ refine });
  const view = renderApp(`/initiatives/${REF_ID}/discover`);
  const user = userEvent.setup();
  await screen.findByRole("heading", { level: 1, name: "Discover" });
  await user.click(screen.getByRole("tab", { name: tab }));
  return { ...stubs, ...view, user };
}

const bar = () => screen.findByRole("button", { name: /^Refine with AI/ });
const dock = () => screen.getByRole("region", { name: "Refine with AI" });
const box = () => within(dock()).getByRole("textbox", { name: "Message to the AI" });

function proposal(overrides: Partial<FindingsProposal> = {}): FindingsProposal {
  return {
    id: "p-1",
    op: "set_letter",
    title: "Give “Requester” the letter A on RC-01",
    detail: "The documents support it.",
    reason: "The documents support it.",
    status: "pending",
    can_undo: false,
    ...overrides,
  };
}

const offered = (...proposals: FindingsProposal[]) =>
  refineState({
    messages: [
      {
        id: "m-1",
        role: "user",
        text: "Who is accountable?",
        at: "t",
        clarification: null,
        proposals: [],
      },
      {
        id: "m-2",
        role: "assistant",
        text: "I have proposed a change.",
        at: "t",
        clarification: null,
        proposals,
      },
    ],
  });

describe("D8, DIS-45: the Refine bar on the Roles and RACI tab", () => {
  it("is a collapsed bar worded for roles, with the pills the backend returns and no others", async () => {
    const { user } = await open("Roles and RACI");
    const closed = await bar();
    expect(closed).toHaveAttribute("aria-expanded", "false");
    expect(
      within(closed).getByText(
        "Ask for changes to letters, rule types, Must-Have values or roles.",
      ),
    ).toBeInTheDocument();
    expect(within(closed).getByText("Scope: All rows, roles and rules")).toBeInTheDocument();
    await user.click(closed);
    const pills = within(within(dock()).getByRole("group", { name: "Suggested requests" }));
    expect(pills.getAllByRole("button").map((b) => b.textContent)).toEqual([
      "Find rows with no Accountable role",
      "Check the Must-Have values",
    ]);
  });

  it("follows the selected row, and Use All widens it again", async () => {
    const { user } = await open("Roles and RACI");
    await user.click(await screen.findByRole("button", { name: /^RC-01/ }));
    expect(await screen.findByText("Scope: RC-01")).toBeInTheDocument();
    await user.click(await bar());
    await user.click(within(dock()).getByRole("button", { name: "Use All Rows, Roles and Rules" }));
    expect(await screen.findByText("Scope: All rows, roles and rules")).toBeInTheDocument();
  });

  it("sends the message with the scope as chosen and shows the answer", async () => {
    const { user, askFindingsRefine, getFindingsRefine } = await open("Roles and RACI");
    askFindingsRefine.mockResolvedValue(discoverRun());
    await user.click(await bar());
    await user.type(box(), "Who is accountable for the request?");
    getFindingsRefine.mockResolvedValue(offered(proposal()));
    await user.click(within(dock()).getByRole("button", { name: "Send" }));
    await waitFor(() =>
      expect(askFindingsRefine).toHaveBeenCalledWith(REF_ID, "roles", {
        message: "Who is accountable for the request?",
        ids: "all",
      }),
    );
    expect(
      await within(dock()).findByText("Give “Requester” the letter A on RC-01"),
    ).toBeInTheDocument();
    expect(within(dock()).getByText("The documents support it.")).toBeInTheDocument();
  });

  it("Apply changes the tab's data through the backend and reads the roles again", async () => {
    const { user, settleFindingsRefine, getFindingsRefine, getRoles } = await open(
      "Roles and RACI",
      offered(proposal()),
    );
    settleFindingsRefine.mockImplementation(() => {
      getFindingsRefine.mockResolvedValue(offered(proposal({ status: "applied", can_undo: true })));
      return Promise.resolve(offered(proposal({ status: "applied", can_undo: true })));
    });
    await user.click(await bar());
    const before = getRoles.mock.calls.length;
    await user.click(within(dock()).getByRole("button", { name: "Apply" }));
    await waitFor(() =>
      expect(settleFindingsRefine).toHaveBeenCalledWith(REF_ID, "roles", "p-1", "apply"),
    );
    await waitFor(() => expect(getRoles.mock.calls.length).toBeGreaterThan(before));
    expect(await within(dock()).findByRole("button", { name: "Undo" })).toBeInTheDocument();
  });

  it("A4: Apply and Undo are off with the backend's reason on a frozen baseline; Discard is on", async () => {
    const { user } = await open(
      "Roles and RACI",
      refineState({
        ...offered(proposal()),
        can_apply: false,
        cannot_apply_reason: FROZEN,
      }),
    );
    await user.click(await bar());
    expect(within(dock()).getByRole("button", { name: "Apply" })).toBeDisabled();
    expect(within(dock()).getByRole("button", { name: "Discard" })).toBeEnabled();
    expect(within(dock()).getByText(FROZEN)).toBeInTheDocument();
  });

  it("a refused request shows the backend's own words in the dock", async () => {
    const { user, askFindingsRefine } = await open("Roles and RACI");
    askFindingsRefine.mockRejectedValue(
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
  });

  it("a failed request says what failed and offers Retry", async () => {
    const { user, askFindingsRefine } = await open(
      "Roles and RACI",
      refineState({
        messages: [
          {
            id: "m-1",
            role: "user",
            text: "Who signs?",
            at: "t",
            clarification: null,
            proposals: [],
          },
        ],
        failed: {
          run_id: "run-0009",
          message: "The model's reply did not pass its checks.",
          kept: "Nothing was changed.",
          retryable: true,
        },
      }),
    );
    askFindingsRefine.mockResolvedValue(discoverRun());
    await user.click(await bar());
    expect(within(dock()).getByText(/did not pass its checks/)).toBeInTheDocument();
    await user.click(within(dock()).getByRole("button", { name: /Retry/ }));
    await waitFor(() =>
      expect(askFindingsRefine).toHaveBeenCalledWith(REF_ID, "roles", {
        message: "Who signs?",
        ids: "all",
      }),
    );
  });

  it("has no accessibility violations with the dock open", async () => {
    const { user, container } = await open("Roles and RACI", offered(proposal()));
    await user.click(await bar());
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("D8, DIS-45: the Refine bar on Gaps and Questions", () => {
  it("is worded for questions, scoped to all questions, and asks about the questions", async () => {
    const { user, askFindingsRefine } = await open(
      "Gaps and Questions",
      refineState({ kind: "questions", pills: ["Merge questions that ask the same thing"] }),
    );
    askFindingsRefine.mockResolvedValue(discoverRun());
    const closed = await bar();
    expect(
      within(closed).getByText("Ask to reword, merge, split, reorder or remove questions."),
    ).toBeInTheDocument();
    expect(within(closed).getByText("Scope: All questions")).toBeInTheDocument();
    await user.click(closed);
    await user.click(
      within(dock()).getByRole("button", { name: "Merge questions that ask the same thing" }),
    );
    await user.click(within(dock()).getByRole("button", { name: "Send" }));
    await waitFor(() =>
      expect(askFindingsRefine).toHaveBeenCalledWith(REF_ID, "questions", {
        message: "Merge questions that ask the same thing",
        ids: "all",
      }),
    );
  });

  it("an applied proposal makes the questions read again, and Discard changes nothing", async () => {
    const { user, settleFindingsRefine, getGaps } = await open(
      "Gaps and Questions",
      refineState({
        kind: "questions",
        messages: [
          { id: "m-1", role: "user", text: "Reword.", at: "t", clarification: null, proposals: [] },
          {
            id: "m-2",
            role: "assistant",
            text: "Here.",
            at: "t",
            clarification: null,
            proposals: [
              proposal({ id: "p-1", op: "reword", title: "Reword WQ-001: “Who signs?”" }),
              proposal({ id: "p-2", op: "remove", title: "Remove WQ-002" }),
            ],
          },
        ],
      }),
    );
    settleFindingsRefine.mockResolvedValue(refineState({ kind: "questions" }));
    await user.click(await bar());
    const before = getGaps.mock.calls.length;
    const cards = within(dock()).getAllByRole("button", { name: "Discard" });
    await user.click(cards[1] as HTMLElement);
    await waitFor(() =>
      expect(settleFindingsRefine).toHaveBeenCalledWith(REF_ID, "questions", "p-2", "discard"),
    );
    expect(getGaps.mock.calls.length).toBe(before);
    await user.click(within(dock()).getAllByRole("button", { name: "Apply" })[0] as HTMLElement);
    await waitFor(() => expect(getGaps.mock.calls.length).toBeGreaterThan(before));
  });
});

describe("the Refine bar stays quiet when there is nothing to refine or it cannot be read", () => {
  it("is not offered on the Roles tab until roles exist", async () => {
    stubBackend(response([referenceEntry()]));
    stubDiscover(referenceDiscoverState());
    stubFindings({
      roles: rolesState({
        extracted: false,
        roles: [],
        rows: [],
        rules: [],
        conflicts: [],
        coverage: null,
        needs_review: null,
      }),
    });
    renderApp(`/initiatives/${REF_ID}/discover`);
    const user = userEvent.setup();
    await screen.findByRole("heading", { level: 1, name: "Discover" });
    await user.click(screen.getByRole("tab", { name: "Roles and RACI" }));
    await screen.findByRole("button", { name: "Extract Roles, Rules and RACI" });
    expect(screen.queryByRole("button", { name: /^Refine with AI/ })).toBeNull();
  });

  it("says nothing of its own when the conversation cannot be read, so the tab's message is the only one", async () => {
    const { getFindingsRefine } = await open("Roles and RACI");
    getFindingsRefine.mockRejectedValue(new ApiError("x", 404, null, "Not Found"));
    await screen.findByRole("tab", { name: "Roles and RACI" });
    expect(screen.queryByText("Refine with AI could not be loaded")).toBeNull();
  });
});
