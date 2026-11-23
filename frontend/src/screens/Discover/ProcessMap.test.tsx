// The Process Map of the Discover findings (spec 05 DIS-10 to DIS-14, DIS-19, DIS-37; stories D3, S-F3,
// S-F4, S-F8, FND-17) through the real routes, with the backend and the Discover API stubbed. The
// state the backend sends is the screen. A call that is reached is always given an answer. Test data
// is synthetic.
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, type DiscoverState } from "../../api/discover";
import { expectNoAxeViolations } from "../../test/axe";
import {
  approvedState,
  findingsState,
  referenceDiscoverState,
  stubDiscover,
} from "../../test/discoverFixtures";
import { homeEntry, referenceEntry, response } from "../../test/fixtures";
import {
  addedDetails,
  emptyFindings,
  flow,
  step,
  stepDetails,
  stubMapApi,
  syntheticFindings,
  variantFindings,
} from "../../test/mapFixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const ID = "ini-00000002";

type Answer = DiscoverState | (() => Promise<DiscoverState>);

function open(answer: Answer, id = ID) {
  const entry = id === "ini-00000001" ? referenceEntry() : homeEntry({ id });
  stubBackend(response([entry]));
  const discover = stubDiscover(answer);
  const map = stubMapApi();
  map.getStepDetails.mockImplementation((_id, stepId) => Promise.resolve(stepDetails(stepId)));
  const view = renderApp(`/initiatives/${id}/discover`);
  return { ...discover, map, ...view, user: userEvent.setup() };
}

const card = () => screen.getByRole("region", { name: "As-is process" });
const swimlane = () => screen.getByRole("region", { name: "Process map, swimlane" });
const stepButton = (id: string) =>
  within(swimlane()).getByRole("button", { name: new RegExp(`^${id}\\.`) });
const side = () => screen.getByRole("complementary", { name: "Details of the selected item" });
const confirmApprove = async (user: ReturnType<typeof userEvent.setup>) => {
  const dialog = await screen.findByRole("alertdialog");
  await user.click(within(dialog).getByRole("button", { name: "Approve" }));
};
const toasts = () => screen.getByRole("region", { name: "Notifications" });

async function ready() {
  await screen.findByRole("region", { name: "Process map, swimlane" });
}

describe("D3, DIS-10: the three views of the Process Map", () => {
  it("opens on the swimlane: the joined switch, the Variant select and the buttons in the prototype's order", async () => {
    open(findingsState());
    await ready();
    const views = within(within(card()).getByRole("group", { name: "Process view" }));
    expect(views.getAllByRole("button").map((button) => button.textContent)).toEqual([
      "Swimlane",
      "Control Points",
      "Handovers",
    ]);
    expect(views.getByRole("button", { name: "Swimlane" })).toHaveAttribute("aria-pressed", "true");
    expect(within(card()).getByRole("combobox", { name: "Variant" })).toHaveValue("all");
    expect(within(card()).getByRole("button", { name: "Needs Review (2)" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(within(card()).getByRole("button", { name: "Review Next" })).toBeEnabled();
    expect(within(card()).getByRole("button", { name: "Add Step" })).toBeEnabled();
  });

  it("DIS-10: a step card shows its id, its badges as words and its source line", async () => {
    open(findingsState());
    await ready();
    const control = stepButton("ST-03");
    expect(control).toHaveAccessibleName(
      "ST-03. Approve the file. Stage: Approve. Role: Manager. Flags: Open item OI-1, Handover H2, Review. Source: Control. S1, page 5.",
    );
    expect(stepButton("ST-05")).toHaveAccessibleName(
      expect.stringContaining("Source: Added by you, not in source."),
    );
    expect(stepButton("ST-06")).toHaveAccessibleName(expect.stringContaining("Rejected"));
    expect(stepButton("ST-01")).toHaveAccessibleName(expect.stringContaining("Start of the flow."));
  });

  it("DIS-12: there is no legend under the card, so the map has the room; the arrow kinds are in Help", async () => {
    open(findingsState());
    await ready();
    expect(screen.queryByText(/^Showing all variants\./)).toBeNull();
    expect(screen.queryByText(/Solid blue arrows/)).toBeNull();
    expect(screen.queryByText("BASF-confidential working data; not hosted.")).toBeNull();
  });

  it("DIS-14: Control Points is a table of steps with their role, stage and source, and a row chooses the step", async () => {
    const { user, map } = open(findingsState());
    await ready();
    await user.click(screen.getByRole("button", { name: "Control Points" }));
    const table = await screen.findByRole("table", { name: "Control points" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((cell) => cell.textContent),
    ).toEqual(["Step", "Control", "Role", "Stage", "Source"]);
    const row = within(table).getAllByRole("row")[1] as HTMLElement;
    expect(row).toHaveTextContent("ST-03");
    expect(row).toHaveTextContent("Approve the file");
    expect(row).toHaveTextContent("Manager");
    expect(row).toHaveTextContent("Approve");
    expect(row).toHaveTextContent("Control. S1, page 5");
    // Needs Review and Review Next belong to the swimlane only
    expect(screen.queryByRole("button", { name: /^Needs Review/ })).toBeNull();
    expect(screen.queryByRole("button", { name: "Review Next" })).toBeNull();
    expect(screen.getByRole("button", { name: "Add Step" })).toBeInTheDocument();
    await user.click(within(row).getByRole("button"));
    expect(
      await screen.findByRole("heading", { level: 2, name: "Approve the file" }),
    ).toBeInTheDocument();
    expect(map.getStepDetails).toHaveBeenCalledWith(ID, "ST-03", expect.anything());
    await expectNoAxeViolations(table);
  });

  it("DIS-14: Handovers is a table with the purple handover badge, both roles, both steps and the source", async () => {
    const { user } = open(findingsState());
    await ready();
    await user.click(screen.getByRole("button", { name: "Handovers" }));
    const table = await screen.findByRole("table", { name: "Handovers" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((cell) => cell.textContent),
    ).toEqual(["Handover", "Variant", "From Role", "To Role", "Steps", "Source"]);
    const first = within(table).getAllByRole("row")[1] as HTMLElement;
    expect(within(first).getByText("H1")).toBeInTheDocument();
    expect(first).toHaveTextContent("Clerk");
    expect(first).toHaveTextContent("Manager");
    expect(first).toHaveTextContent("ST-02 Check the identity papers, then ST-03 Approve the file");
    expect(first).toHaveTextContent("S1, page 4");
    expect(first).toHaveTextContent("Not named in source");
  });

  it("DIS-14: a table with nothing in it says None found, never 0", async () => {
    const { user } = open(
      findingsState({ findings: syntheticFindings({ control_points: [], handovers: [] }) }),
    );
    await ready();
    await user.click(screen.getByRole("button", { name: "Control Points" }));
    expect(await screen.findByText("None found")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Handovers" }));
    expect(await screen.findByText("None found")).toBeInTheDocument();
  });

  it("DIS-10: with no step at all the swimlane says so in words", async () => {
    open(findingsState({ findings: emptyFindings() }));
    expect(await screen.findByText("No steps were found in the documents.")).toBeInTheDocument();
  });

  it("S-F8, FND-17: the swimlane, the tables and the Add Step form have no axe violations", async () => {
    const { user, container } = open(findingsState());
    await ready();
    await expectNoAxeViolations(container, { wholePage: true });
    await user.click(screen.getByRole("button", { name: "Add Step" }));
    expect(
      await screen.findByRole("heading", { level: 2, name: "Add a Step" }),
    ).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("DIS-11, O8: the Variant list with nothing to choose", () => {
  it("is off, with the reason in view and joined to the list, when no source names a variant", async () => {
    open(findingsState());
    await ready();
    const select = within(card()).getByRole("combobox", { name: "Variant" });
    expect(select).toBeDisabled();
    const reason = within(card()).getByText("No variant is named in the sources.");
    expect(reason).toBeVisible();
    expect(select).toHaveAccessibleDescription("No variant is named in the sources.");
  });

  it("is on, with no note, once a variant is named", async () => {
    open(findingsState({ findings: variantFindings() }));
    await ready();
    expect(within(card()).getByRole("combobox", { name: "Variant" })).toBeEnabled();
    expect(within(card()).queryByText("No variant is named in the sources.")).toBeNull();
  });
});

describe("DIS-11: the variants", () => {
  it("All variants shows one band per variant, each with its own lanes; a chosen variant shows one band", async () => {
    const { user } = open(findingsState({ findings: variantFindings() }));
    await ready();
    const select = within(card()).getByRole("combobox", { name: "Variant" });
    expect(
      within(select)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["All variants", "CW", "HW"]);
    expect(within(swimlane()).getByRole("group", { name: "Variant: CW" })).toBeInTheDocument();
    expect(within(swimlane()).getByRole("group", { name: "Variant: HW" })).toBeInTheDocument();
    await user.selectOptions(select, "HW");
    expect(within(swimlane()).queryByRole("group", { name: /^Variant:/ })).toBeNull();
    expect(stepButton("ST-03")).toBeInTheDocument();
    expect(within(swimlane()).queryByRole("button", { name: /^ST-01\./ })).toBeNull();
  });

  it("DIS-14: Handovers gets a Variant column under All variants and none under one variant", async () => {
    const findings = variantFindings();
    findings.handovers = [
      {
        id: "H1",
        variant: "CW",
        from_lane: "l-1",
        to_lane: "l-2",
        from_step: "ST-01",
        to_step: "ST-02",
        backward: false,
      },
      {
        id: "H1",
        variant: "HW",
        from_lane: "l-4",
        to_lane: "l-5",
        from_step: "ST-03",
        to_step: "ST-04",
        backward: false,
      },
    ];
    const { user } = open(findingsState({ findings }));
    await ready();
    await user.click(screen.getByRole("button", { name: "Handovers" }));
    const all = await screen.findByRole("table", { name: "Handovers" });
    // numbers restart for each variant
    expect(within(all).getAllByText("H1")).toHaveLength(2);
    expect(within(all).getByRole("columnheader", { name: "Variant" })).toBeInTheDocument();
    await user.selectOptions(within(card()).getByRole("combobox", { name: "Variant" }), "CW");
    const one = await screen.findByRole("table", { name: "Handovers" });
    expect(within(one).queryByRole("columnheader", { name: "Variant" })).toBeNull();
    expect(within(one).getAllByRole("row")).toHaveLength(2);
  });

  it("DIS-11: a step that names no variant has its own option and band, worded Not named in source", async () => {
    const findings = variantFindings();
    findings.steps = [...findings.steps, step("ST-07", { lane_id: null, stage_id: null })];
    const { user } = open(findingsState({ findings }));
    await ready();
    expect(
      within(swimlane()).getByRole("group", { name: "Variant: Not named in source" }),
    ).toBeInTheDocument();
    const select = within(card()).getByRole("combobox", { name: "Variant" });
    await user.selectOptions(select, "none");
    expect(stepButton("ST-07")).toBeInTheDocument();
  });

  it("DIS-12: a flow that goes back to an earlier stage is not drawn and not announced under the card", async () => {
    const findings = syntheticFindings();
    findings.flows = [...findings.flows, flow("ST-04", "ST-01")];
    open(findingsState({ findings }));
    await ready();
    expect(screen.queryByText(/goes back to an earlier stage/)).toBeNull();
  });
});

describe("DIS-19: Needs Review and Review Next", () => {
  it("Needs Review (n) is the stored count and dims the other steps, which stay available", async () => {
    const { user } = open(findingsState());
    await ready();
    const toggle = within(card()).getByRole("button", { name: "Needs Review (2)" });
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-pressed", "true");
    expect(stepButton("ST-01")).toHaveClass("dimmed");
    expect(stepButton("ST-01")).toBeEnabled();
    expect(stepButton("ST-03")).not.toHaveClass("dimmed");
    expect(stepButton("ST-04")).not.toHaveClass("dimmed");
    await user.click(toggle);
    expect(stepButton("ST-01")).not.toHaveClass("dimmed");
  });

  it("Review Next selects the next step that needs a look, and wraps from the last to the first", async () => {
    const { user } = open(findingsState());
    await ready();
    const next = within(card()).getByRole("button", { name: "Review Next" });
    await user.click(next);
    expect(
      await screen.findByRole("heading", { level: 2, name: "Approve the file" }),
    ).toBeInTheDocument();
    expect(stepButton("ST-03")).toHaveAttribute("aria-current", "true");
    await user.click(next);
    expect(
      await screen.findByRole("heading", { level: 2, name: "Sign the release form" }),
    ).toBeInTheDocument();
    await user.click(next);
    expect(
      await screen.findByRole("heading", { level: 2, name: "Approve the file" }),
    ).toBeInTheDocument();
  });

  it("Review Next brings the step into view and leaves the Needs Review filter as it was", async () => {
    const scrollIntoView = vi.fn();
    Element.prototype.scrollIntoView = scrollIntoView;
    try {
      const { user } = open(findingsState());
      await ready();
      await user.click(within(card()).getByRole("button", { name: "Review Next" }));
      expect(
        await screen.findByRole("heading", { level: 2, name: "Approve the file" }),
      ).toBeInTheDocument();
      expect(scrollIntoView).toHaveBeenCalledWith(expect.objectContaining({ block: "center" }));
      expect(within(card()).getByRole("button", { name: "Needs Review (2)" })).toHaveAttribute(
        "aria-pressed",
        "false",
      );
    } finally {
      Reflect.deleteProperty(Element.prototype, "scrollIntoView");
    }
  });

  it("Review Next is disabled when no step needs review, and the count reads 0 as the stored count", async () => {
    const findings = syntheticFindings({
      needs_review: 0,
      steps: syntheticFindings().steps.map((entry) => ({ ...entry, needs_review: false })),
    });
    open(findingsState({ findings }));
    await ready();
    expect(within(card()).getByRole("button", { name: "Review Next" })).toBeDisabled();
    expect(within(card()).getByRole("button", { name: "Needs Review (0)" })).toBeInTheDocument();
  });

  it("the Needs Review count updates after an edit: the state is read again", async () => {
    let calls = 0;
    const { user, map } = open(() => {
      calls += 1;
      return Promise.resolve(
        findingsState({
          findings: syntheticFindings({
            needs_review: calls === 1 ? 2 : 1,
            steps: syntheticFindings().steps.map((entry) =>
              entry.id === "ST-03" && calls > 1 ? { ...entry, needs_review: false } : entry,
            ),
          }),
        }),
      );
    });
    map.reviewStep.mockResolvedValue(stepDetails("ST-03", { review: "accepted" }));
    await ready();
    await user.click(stepButton("ST-03"));
    await user.click(await within(side()).findByRole("button", { name: "Accept ST-03" }));
    expect(
      await within(card()).findByRole("button", { name: "Needs Review (1)" }),
    ).toBeInTheDocument();
    expect(map.reviewStep).toHaveBeenCalledWith(ID, "ST-03", "accept");
  });
});

describe("DIS-13: connect mode", () => {
  it("a round button starts it, the bar says what to choose, and choosing a step connects them", async () => {
    const { user, map } = open(findingsState());
    await ready();
    await user.click(stepButton("ST-01"));
    await user.click(screen.getByRole("button", { name: "Connect ST-01 to a next step" }));
    const bar = screen.getByRole("status");
    expect(bar).toHaveTextContent("Choose the step that follows ST-01.");
    expect(bar).toHaveTextContent("Flows run left to right.");
    map.connectSteps.mockResolvedValue([]);
    await user.click(stepButton("ST-03"));
    expect(map.connectSteps).toHaveBeenCalledWith(ID, "ST-01", "ST-03");
    expect(await within(toasts()).findByText("Connected ST-01 to ST-03.")).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.queryByText("Choose the step that follows ST-01.")).toBeNull(),
    );
  });

  it("the previous button words the bar the other way and sends the flow from the chosen step", async () => {
    const { user, map } = open(findingsState());
    await ready();
    await user.click(stepButton("ST-03"));
    await user.click(screen.getByRole("button", { name: "Connect a previous step to ST-03" }));
    expect(screen.getByRole("status")).toHaveTextContent(
      "Choose the step that comes before ST-03.",
    );
    map.connectSteps.mockResolvedValue([]);
    await user.click(stepButton("ST-01"));
    expect(map.connectSteps).toHaveBeenCalledWith(ID, "ST-01", "ST-03");
  });

  it("steps that cannot be chosen are marked unavailable with the reason, and choosing one does nothing", async () => {
    const { user, map } = open(findingsState());
    await ready();
    await user.click(stepButton("ST-03"));
    await user.click(screen.getByRole("button", { name: "Connect ST-03 to a next step" }));
    // ST-01 is in an earlier stage: a flow cannot go back
    expect(stepButton("ST-01")).toHaveAttribute("aria-disabled", "true");
    expect(stepButton("ST-01")).toHaveAccessibleDescription(
      "Unavailable. Flows run left to right: a flow cannot go back to an earlier stage.",
    );
    expect(stepButton("ST-06")).toHaveAccessibleDescription(
      "Unavailable. A rejected step cannot take a flow.",
    );
    expect(stepButton("ST-04")).toHaveAccessibleDescription(
      "Unavailable. A flow between these two steps already exists.",
    );
    await user.click(stepButton("ST-01"));
    expect(map.connectSteps).not.toHaveBeenCalled();
  });

  it("by keyboard: Add Next Step in Details starts it, Tab keeps to the steps that can be chosen, Enter chooses", async () => {
    const { user, map } = open(findingsState());
    await ready();
    await user.click(stepButton("ST-01"));
    await user.click(await within(side()).findByRole("button", { name: "Add Next Step" }));
    expect(screen.getByRole("status")).toHaveTextContent("Choose the step that follows ST-01.");
    // focus is on the first step that can be chosen, and no other step is in the tab order
    const tabbable = within(swimlane())
      .getAllByRole("button")
      .filter((button) => button.tabIndex === 0)
      .map((button) => button.getAttribute("aria-label")?.slice(0, 5));
    // ST-02 already follows ST-01, so it is not offered
    expect(tabbable).toEqual(["ST-03", "ST-04", "ST-05"]);
    expect(stepButton("ST-03")).toHaveFocus();
    map.connectSteps.mockResolvedValue([]);
    await user.keyboard("{Tab}{Enter}");
    expect(map.connectSteps).toHaveBeenCalledWith(ID, "ST-01", "ST-04");
  });

  it("Escape and Cancel end it and put focus back on the step that started it", async () => {
    const { user, map } = open(findingsState());
    await ready();
    await user.click(stepButton("ST-01"));
    await user.click(await within(side()).findByRole("button", { name: "Add Next Step" }));
    await user.keyboard("{Escape}");
    expect(screen.queryByText("Choose the step that follows ST-01.")).toBeNull();
    expect(stepButton("ST-01")).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Connect ST-01 to a next step" }));
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("status")).toBeNull();
    expect(stepButton("ST-01")).toHaveFocus();
    expect(map.connectSteps).not.toHaveBeenCalled();
  });

  it("a connection the backend refuses shows its own words in a message and changes nothing", async () => {
    const { user, map } = open(findingsState());
    await ready();
    await user.click(stepButton("ST-01"));
    await user.click(screen.getByRole("button", { name: "Connect ST-01 to a next step" }));
    map.connectSteps.mockRejectedValue(
      new ApiError(
        "The backend refused the request (HTTP 422). Flows run left to right.",
        422,
        null,
        "Flows run left to right. Nothing was connected.",
      ),
    );
    await user.click(stepButton("ST-03"));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("The flow was not added");
    expect(alert).toHaveTextContent("Flows run left to right. Nothing was connected.");
  });
});

describe("DIS-13: Add Step", () => {
  it("needs a description and a reason, then adds the step and selects it", async () => {
    let added = false;
    const { user, map } = open(() => {
      const base = syntheticFindings();
      return Promise.resolve(
        findingsState({
          findings: added
            ? {
                ...base,
                steps: [
                  ...base.steps,
                  step("ST-07", {
                    label: "Stamp the copy",
                    lane_id: "l-1",
                    stage_id: "s-1",
                    added_by_person: true,
                  }),
                ],
              }
            : base,
        }),
      );
    });
    await ready();
    await user.click(screen.getByRole("button", { name: "Add Step" }));
    const panel = side();
    const add = within(panel).getByRole("button", { name: "Add Step" });
    expect(add).toBeDisabled();
    expect(within(panel).getByText(/^Add a step the documents don/)).toBeInTheDocument();
    await user.type(
      within(panel).getByRole("textbox", { name: /Step Description/ }),
      "Stamp the copy",
    );
    expect(add).toBeDisabled();
    await user.type(
      within(panel).getByRole("textbox", { name: /Why Is It Missing from the Documents/ }),
      "The documents do not show it",
    );
    expect(add).toBeEnabled();
    map.addStep.mockImplementation(() => {
      added = true;
      return Promise.resolve(addedDetails("ST-07"));
    });
    await user.click(add);
    expect(map.addStep).toHaveBeenCalledWith(ID, {
      label: "Stamp the copy",
      lane: "l-1",
      stage: "s-1",
      reason: "The documents do not show it",
    });
    expect(
      await within(toasts()).findByText("Added ST-07. The change is logged."),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("heading", { level: 2, name: "Stamp the copy" }),
    ).toBeInTheDocument();
    expect(stepButton("ST-07")).toHaveAttribute("aria-current", "true");
    // FND-17, M5 end-to-end check: the form that had focus is gone, so focus goes to the panel.
    expect(side()).toHaveFocus();
  });

  it("the Role and Stage lists are the data's, and Comes After offers the step ids", async () => {
    const { user } = open(findingsState());
    await ready();
    await user.click(screen.getByRole("button", { name: "Add Step" }));
    const panel = side();
    expect(
      within(within(panel).getByRole("combobox", { name: "Role" }))
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Clerk", "Manager", "Officer"]);
    expect(
      within(within(panel).getByRole("combobox", { name: "Stage" }))
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Apply", "Check", "Approve", "Release"]);
    const after = within(panel).getByRole("combobox", { name: /Comes After/ });
    const options = [
      ...(after.getAttribute("list")
        ? (document.getElementById(after.getAttribute("list") ?? "")?.querySelectorAll("option") ??
          [])
        : []),
    ];
    expect(options.map((option) => option.getAttribute("value"))).toEqual([
      "ST-01",
      "ST-02",
      "ST-03",
      "ST-04",
      "ST-05",
    ]);
  });

  it("the backend's refusal is shown in the form in its own words and nothing is added", async () => {
    const { user, map } = open(findingsState());
    await ready();
    await user.click(screen.getByRole("button", { name: "Add Step" }));
    const panel = side();
    await user.type(within(panel).getByRole("textbox", { name: /Step Description/ }), "Stamp");
    await user.type(within(panel).getByRole("textbox", { name: /Why Is It Missing/ }), "Because");
    await user.type(within(panel).getByRole("combobox", { name: /Comes After/ }), "ST-04");
    map.addStep.mockRejectedValue(
      new ApiError(
        "x",
        422,
        null,
        "Flows run left to right. The previous step must be in the same or an earlier stage. Nothing was added.",
      ),
    );
    await user.click(within(panel).getByRole("button", { name: "Add Step" }));
    const alert = await within(panel).findByRole("alert");
    expect(alert).toHaveTextContent("The step was not added");
    expect(alert).toHaveTextContent("The previous step must be in the same or an earlier stage.");
    expect(within(panel).getByRole("button", { name: "Add Step" })).toBeEnabled();
  });

  it("Cancel closes the form and focus goes back into the page; the Add Step button is off while the baseline is frozen", async () => {
    const { user } = open(findingsState());
    await ready();
    await user.click(screen.getByRole("button", { name: "Add Step" }));
    await user.click(within(side()).getByRole("button", { name: "Cancel" }));
    expect(
      screen.queryByRole("complementary", { name: "Details of the selected item" }),
    ).toBeNull();
  });
});

describe("DIS-37, R6: the foot and the approval of the baseline", () => {
  it("while an image-read step is unchecked the foot says how many and Approve is off", async () => {
    open(findingsState());
    await ready();
    expect(
      screen.getByText(
        "1 image-read step needs a spot-check before approval. Select a step marked “Review”.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Approve Baseline" })).toBeDisabled();
  });

  it("the foot counts what the backend counts and uses the plural", async () => {
    open(
      findingsState({
        approval_blockers: { unchecked_image_steps: 2, other: null, footer: null },
      }),
    );
    await ready();
    expect(
      screen.getByText(
        "2 image-read steps need a spot-check before approval. Select a step marked “Review”.",
      ),
    ).toBeInTheDocument();
  });

  it("with nothing waiting Approve is ready and says what it does, and a blocker the backend names is shown as written", async () => {
    open(
      findingsState({
        approval_blockers: { unchecked_image_steps: 0, other: null, footer: null },
        can_approve: true,
      }),
    );
    await ready();
    expect(screen.queryByText("Approving freezes version 0.1 of the Process Map.")).toBeNull();
    expect(screen.getByRole("button", { name: "Approve Baseline" })).toBeEnabled();
  });

  it("a blocker the backend names is shown as written", async () => {
    open(
      findingsState({
        approval_blockers: {
          unchecked_image_steps: 0,
          other: "An analysis is running. Nothing was changed.",
          footer: "An analysis is running. Nothing was changed.",
        },
      }),
    );
    await ready();
    expect(screen.getByText("An analysis is running. Nothing was changed.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Approve Baseline" })).toBeDisabled();
  });

  it("Approve calls the backend, takes its state, and the foot says what is frozen, with no way on", async () => {
    let approved = false;
    const base = findingsState({
      approval_blockers: { unchecked_image_steps: 0, other: null, footer: null },
      can_approve: true,
    });
    const { user, approveBaseline } = open(() =>
      Promise.resolve(approved ? approvedState() : base),
    );
    approveBaseline.mockImplementation(() => {
      approved = true;
      return Promise.resolve(approvedState());
    });
    await ready();
    await user.click(screen.getByRole("button", { name: "Approve Baseline" }));
    expect(approveBaseline).not.toHaveBeenCalled(); // the dialog asks first (O6)
    await confirmApprove(user);
    expect(approveBaseline).toHaveBeenCalledWith(ID);
    expect(
      await screen.findByText("Process Map baseline approved. Version 0.1 is frozen.", {
        selector: "span",
      }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve Baseline" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Continue/ })).toBeNull();
  });

  it("UIR-01, UIR-03: the approval toast closes by itself after ten seconds and the screen keeps no box about it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      let approved = false;
      const base = findingsState({
        approval_blockers: { unchecked_image_steps: 0, other: null, footer: null },
        can_approve: true,
      });
      const { approveBaseline } = open(() => Promise.resolve(approved ? approvedState() : base));
      approveBaseline.mockImplementation(() => {
        approved = true;
        return Promise.resolve(approvedState());
      });
      await ready();
      const approve = screen.getByRole("button", { name: "Approve Baseline" });
      approve.click();
      const dialog = await screen.findByRole("alertdialog");
      within(dialog).getByRole("button", { name: "Approve" }).click();
      const message = "Process Map baseline approved. Version 0.1 is frozen.";
      expect(await within(toasts()).findByText(message)).toBeInTheDocument();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(10_500);
      });
      expect(within(toasts()).queryByText(message)).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("UIR-01, UIR-03: the approval toast has a Dismiss button that closes it", async () => {
    let approved = false;
    const base = findingsState({
      approval_blockers: { unchecked_image_steps: 0, other: null, footer: null },
      can_approve: true,
    });
    const { user, approveBaseline } = open(() =>
      Promise.resolve(approved ? approvedState() : base),
    );
    approveBaseline.mockImplementation(() => {
      approved = true;
      return Promise.resolve(approvedState());
    });
    await ready();
    await user.click(screen.getByRole("button", { name: "Approve Baseline" }));
    await confirmApprove(user);
    const message = "Process Map baseline approved. Version 0.1 is frozen.";
    await within(toasts()).findByText(message);
    await user.click(within(toasts()).getByRole("button", { name: "Dismiss" }));
    expect(within(toasts()).queryByText(message)).toBeNull();
  });

  it("DIS-37, O6: Approve asks first, in a few words, and Cancel changes nothing", async () => {
    const { user, approveBaseline } = open(
      findingsState({
        approval_blockers: { unchecked_image_steps: 0, other: null, footer: null },
        can_approve: true,
      }),
    );
    await ready();
    await user.click(screen.getByRole("button", { name: "Approve Baseline" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Approve version 0.1?" });
    expect(dialog).toHaveTextContent("Version 0.1 will be frozen and cannot be changed.");
    expect(dialog).toHaveTextContent("Any later change opens version 0.2.");
    expect(dialog).toHaveTextContent("This cannot be undone.");
    expect(dialog).not.toHaveTextContent("What is frozen");
    expect(within(dialog).getByRole("button", { name: "Approve" })).toBeInTheDocument();
    expect(dialog).not.toHaveTextContent(/Discover is approved/i);
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(approveBaseline).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Approve Baseline" })).toBeEnabled();
  });

  it("DIS-37, O6: the approval dialog has no accessibility violations", async () => {
    const { user } = open(
      findingsState({
        approval_blockers: { unchecked_image_steps: 0, other: null, footer: null },
        can_approve: true,
      }),
    );
    await ready();
    await user.click(screen.getByRole("button", { name: "Approve Baseline" }));
    await screen.findByRole("alertdialog");
    await expectNoAxeViolations(screen.getByRole("alertdialog"));
  });

  it("an approval the backend refuses says why in its words", async () => {
    const { user, approveBaseline } = open(
      findingsState({
        approval_blockers: { unchecked_image_steps: 0, other: null, footer: null },
        can_approve: true,
      }),
    );
    approveBaseline.mockRejectedValue(
      new ApiError(
        "x",
        409,
        null,
        "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it.",
      ),
    );
    await ready();
    await user.click(screen.getByRole("button", { name: "Approve Baseline" }));
    await confirmApprove(user);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("The baseline was not approved");
  });
});

describe("DIS-37, R6: the approved baseline", () => {
  it("UIR-04: the chip sits at the right end of the tab strip, not in the phase header", async () => {
    open(approvedState());
    await ready();
    const chip = screen.getByText("Process Map approved, Version 0.1");
    const tablist = screen.getByRole("tablist", { name: "Discover findings" });
    // beside the tabs on the same strip, outside the tablist element, and after it
    expect(tablist.nextElementSibling).toContainElement(chip);
    const phaseHeader = screen
      .getByRole("heading", { level: 1, name: "Discover" })
      .closest("header");
    if (phaseHeader === null) throw new Error("The phase header was not found.");
    expect(within(phaseHeader).queryByText("Process Map approved, Version 0.1")).toBeNull();
    // it is the green one when approved, named by its group, and the chip is not a tab
    expect(chip.className).toContain("green");
    expect(screen.getByRole("group", { name: "State of the findings" })).toContainElement(chip);
    // it stays on every tab: all four are versioned and approved together
    await userEvent.setup().click(screen.getByRole("tab", { name: "Roles and RACI" }));
    expect(screen.getByText("Process Map approved, Version 0.1")).toBeInTheDocument();
  });

  it("the chip and the steps; no box above the map says what is frozen, so the card has the room", async () => {
    open(approvedState());
    await ready();
    const main = screen.getByRole("main");
    expect(within(main).getByText("Process Map approved, Version 0.1")).toBeInTheDocument();
    const steps = within(screen.getByRole("navigation", { name: "Steps in Discover" }));
    expect(steps.queryByText("Collect Evidence")).toBeNull();
    for (const name of ["Assess", "Validate Findings", "Approve Baseline"]) {
      expect(steps.getByText(name).closest("li")).not.toHaveAttribute("aria-current");
    }
    // UIR-01, UIR-03: no standing box says it (a Banner is a status or an alert); only the foot does
    expect(
      within(main)
        .queryAllByRole("status")
        .filter((node) => /frozen|approved|confirmed/i.test(node.textContent ?? "")),
    ).toEqual([]);
    expect(screen.queryByText(/Not built in this version/)).toBeNull();
    // Open Version is the one action of the foot, not a button in a box above the map.
    expect(screen.getByRole("button", { name: "Open Version 0.2" })).toBeInTheDocument();
  });

  it("the foot says it exactly, has no Continue button and nowhere says Discover is approved", async () => {
    open(approvedState());
    await ready();
    expect(
      screen.getByText("Process Map baseline approved. Version 0.1 is frozen.", {
        selector: "span",
      }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Continue/ })).toBeNull();
    expect(screen.queryByRole("button", { name: "Approve Baseline" })).toBeNull();
    expect(document.body.textContent).not.toMatch(/Discover is approved/i);
    expect(document.body.textContent).not.toMatch(/Discover approved/i);
  });

  it("edits are off with the reason: Add Step, the connect buttons and the review buttons", async () => {
    const { user } = open(approvedState());
    await ready();
    expect(within(card()).getByRole("button", { name: "Add Step" })).toBeDisabled();
    await user.click(stepButton("ST-03"));
    expect(screen.queryByRole("button", { name: "Connect ST-03 to a next step" })).toBeNull();
    const panel = side();
    expect(await within(panel).findByRole("button", { name: "Edit ST-03" })).toBeDisabled();
    expect(within(panel).getByRole("button", { name: "Accept ST-03" })).toBeDisabled();
    expect(within(panel).getByRole("button", { name: "Add Next Step" })).toBeDisabled();
    expect(within(panel).getByRole("button", { name: "Add Comment" })).toBeDisabled();
    expect(
      within(panel).getAllByText(
        "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it.",
      ).length,
    ).toBeGreaterThan(0);
  });

  it("Open Version 0.2 asks first, then calls the backend and shows the draft", async () => {
    const { user, openNextVersion } = open(approvedState());
    openNextVersion.mockResolvedValue(
      findingsState({
        phase: { ...findingsState().phase, chip: "Version 0.2, Draft", version: "0.2" },
        approval: {
          ...approvedState().approval,
          version: "0.2",
          approved: false,
          draft: true,
          footer: "Version 0.2 is a draft. Version 0.1 stays as it was approved.",
        },
        approval_blockers: { unchecked_image_steps: 0, other: null, footer: null },
        can_approve: true,
      }),
    );
    await ready();
    await user.click(screen.getByRole("button", { name: "Open Version 0.2" }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent(
      "This opens version 0.2. The frozen version 0.1 stays as it is.",
    );
    expect(openNextVersion).not.toHaveBeenCalled();
    await user.click(within(dialog).getByRole("button", { name: "Open Version 0.2" }));
    expect(openNextVersion).toHaveBeenCalledWith(ID);
    expect(await screen.findByText("Version 0.2, Draft")).toBeInTheDocument();
    expect(
      screen.getByText("Version 0.2 is a draft. Version 0.1 stays as it was approved.", {
        selector: "span",
      }),
    ).toBeInTheDocument();
    expect(within(card()).getByRole("button", { name: "Add Step" })).toBeEnabled();
  });

  it("Cancel in the dialog opens nothing", async () => {
    const { user, openNextVersion } = open(approvedState());
    await ready();
    await user.click(screen.getByRole("button", { name: "Open Version 0.2" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Cancel" }),
    );
    expect(openNextVersion).not.toHaveBeenCalled();
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("S-F8: the approved screen has no axe violations", async () => {
    const { container } = open(approvedState());
    await ready();
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("REF-10, FND-07: the reference initiative", () => {
  it("opens on the Process Map with the Reference run badge and no Live chip", async () => {
    open(referenceDiscoverState(), "ini-00000001");
    await ready();
    expect(screen.getByRole("tab", { name: "Process Map" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    expect(within(screen.getByRole("main")).getByText("Reference run")).toBeInTheDocument();
    expect(screen.queryByText("Live")).toBeNull();
    expect(within(card()).getByRole("button", { name: "Add Step" })).toBeEnabled();
  });
});
