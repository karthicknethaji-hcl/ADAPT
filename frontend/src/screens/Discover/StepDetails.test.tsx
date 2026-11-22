// The Details panel of a process step (spec 05 DIS-13 to DIS-18; stories D3, S-F4, S-F5, S-F8) through
// the real routes, with the backend stubbed. The panel is the shell's; the content is the screen's.
// Test data is synthetic.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/discover";
import type { StepDetails } from "../../api/discoverMap";
import { expectNoAxeViolations } from "../../test/axe";
import { findingsState, stubDiscover } from "../../test/discoverFixtures";
import { homeEntry, response } from "../../test/fixtures";
import {
  addedDetails,
  evidence,
  imageReadDetails,
  stepDetails,
  stubMapApi,
} from "../../test/mapFixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const ID = "ini-00000002";

function open(details: Record<string, StepDetails> = {}) {
  stubBackend(response([homeEntry({ id: ID })]));
  const discover = stubDiscover(findingsState());
  const map = stubMapApi();
  map.getStepDetails.mockImplementation((_id, stepId) =>
    Promise.resolve(details[stepId] ?? stepDetails(stepId)),
  );
  const view = renderApp(`/initiatives/${ID}/discover`);
  return { ...discover, map, ...view, user: userEvent.setup() };
}

const swimlane = () => screen.getByRole("region", { name: "Process map, swimlane" });
const stepButton = (id: string) =>
  within(swimlane()).getByRole("button", { name: new RegExp(`^${id}\\.`) });
const side = () => screen.getByRole("complementary", { name: "Details of the selected item" });
const toasts = () => screen.getByRole("region", { name: "Notifications" });

async function select(user: ReturnType<typeof userEvent.setup>, id: string) {
  await screen.findByRole("region", { name: "Process map, swimlane" });
  await user.click(stepButton(id));
  await within(side()).findByText("Source Text");
}

const sections = () =>
  within(side())
    .getAllByRole("heading", { level: 3 })
    .map((heading) => heading.textContent);

describe("DIS-15, FND-11, O4: the History of a step", () => {
  it("lists each entry in plain words with who and when, the reason, and what an edit changed", async () => {
    const { user, container } = open({
      "ST-01": stepDetails("ST-01", {
        history: [
          {
            at: "2026-11-22T14:05:00.000Z",
            actor: "local",
            action: "edit",
            note: "The source names the manager.",
            review_before: "not_reviewed",
            review_after: "edited",
            before: { label: "Receive the application", lane: "Clerk", lane_id: "l-1" },
            after: { label: "Receive the signed application", lane: "Manager", lane_id: "l-2" },
          },
          {
            at: "2026-11-22T14:06:00.000Z",
            actor: "local",
            action: "page_checked",
            note: null,
            review_before: "edited",
            review_after: "edited",
          },
          {
            at: "2026-11-22T14:07:00.000Z",
            actor: "local",
            action: "restore",
            note: null,
            review_before: "rejected",
            review_after: "not_reviewed",
          },
        ],
      }),
    });
    await select(user, "ST-01");
    const list = within(side()).getByRole("list", { name: "History of ST-01" });
    const [edit, checked, restored] = Array.from(list.children);
    expect(edit).toHaveTextContent("Edited by You, 22 Nov 2026, 14:05 UTC");
    expect(edit).toHaveTextContent("Reason: The source names the manager.");
    expect(edit).toHaveTextContent(
      "Description: was “Receive the application”, now “Receive the signed application”",
    );
    expect(edit).toHaveTextContent("Role: was Clerk, now Manager");
    expect(edit).not.toHaveTextContent("l-2");
    expect(checked).toHaveTextContent("Page checked by You, 22 Nov 2026, 14:06 UTC");
    expect(restored).toHaveTextContent("Restored by You");
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("shows the notes an applied Refine proposal leaves, and says so when nothing was done yet", async () => {
    const { user } = open({
      "ST-01": stepDetails("ST-01", {
        history: [
          {
            at: "2026-11-22T15:10:00.000Z",
            actor: "local",
            action: "edit",
            note: "Lane changed by an applied proposal",
            review_before: "not_reviewed",
            review_after: "not_reviewed",
            before: { lane: "Clerk" },
            after: { lane: "Store keeper" },
          },
          {
            at: "2026-11-22T15:11:00.000Z",
            actor: "local",
            action: "accept",
            note: "Proposed in Refine, applied by you",
            review_before: "not_reviewed",
            review_after: "accepted",
          },
        ],
      }),
      "ST-02": stepDetails("ST-02"),
    });
    await select(user, "ST-01");
    const list = within(side()).getByRole("list", { name: "History of ST-01" });
    expect(list).toHaveTextContent("Lane changed by an applied proposal");
    expect(list).toHaveTextContent("Role: was Clerk, now Store keeper");
    expect(list).toHaveTextContent("Accepted by You");
    expect(list).toHaveTextContent("Proposed in Refine, applied by you");
    await user.click(stepButton("ST-02"));
    expect(
      await within(side()).findByText("Nothing has been done to this step yet."),
    ).toBeVisible();
  });
});

describe("DIS-15 to DIS-18: the Details of a text step", () => {
  it("shows the sections in the prototype's order, the title as the id and the description", async () => {
    const { user, container } = open();
    await select(user, "ST-01");
    expect(sections()).toEqual([
      "Source Text",
      "Flow",
      "Roles",
      "Evidence",
      "Checks",
      "Review",
      "Comments",
      "History",
    ]);
    const title = within(side()).getByRole("heading", { level: 2 });
    expect(title).toHaveTextContent("Receive the application");
    expect(within(side()).getByText("ST-01")).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("DIS-15: the Source Text is the passage, highlighted, and shown only as text", async () => {
    const { user, container } = open({
      "ST-01": stepDetails("ST-01", {
        evidence: [evidence({ quote: 'The clerk <b>logs</b> it. <img src=x onerror="alert(1)">' })],
      }),
    });
    await select(user, "ST-01");
    const mark = container.querySelector("aside mark");
    expect(mark?.textContent).toBe('The clerk <b>logs</b> it. <img src=x onerror="alert(1)">');
    expect(container.querySelector("aside b, aside img")).toBeNull();
  });

  it("DIS-15: the fields, with Not recorded where nothing was recorded and a rule named as a rule", async () => {
    const { user } = open({
      "ST-01": stepDetails("ST-01", {
        confidence: "High",
        confidence_source: "rule",
        capability_paths: [],
        outside_the_map: null,
      }),
    });
    await select(user, "ST-01");
    const fields = within(side());
    const value = (label: string) => fields.getByText(label, { selector: "dt" }).nextElementSibling;
    expect(value("Variant")).toHaveTextContent("Not named in source");
    expect(value("Role")).toHaveTextContent("Clerk");
    expect(value("Stage")).toHaveTextContent("Apply");
    expect(value("Basis")).toHaveTextContent("Stated");
    expect(value("Confidence")).toHaveTextContent("High (set by a rule)");
    expect(value("Provenance")).toHaveTextContent("Automated");
    expect(value("Capability")).toHaveTextContent("Not recorded");
    expect(value("Control point")).toHaveTextContent("No");
  });

  it("DIS-15: every capability path is shown, and Outside the Map is said in words", async () => {
    const { user } = open({
      "ST-01": stepDetails("ST-01", {
        capability_paths: [
          "1 Plan / 1.1 Prepare / 1.1.2 Receive",
          "2 Check / 2.1 Verify / 2.1.1 Compare",
        ],
      }),
      "ST-02": stepDetails("ST-02", { capability_paths: [], outside_the_map: true }),
    });
    await select(user, "ST-01");
    expect(within(side()).getByText("2 Check / 2.1 Verify / 2.1.1 Compare")).toBeInTheDocument();
    expect(within(side()).getByText("1 Plan / 1.1 Prepare / 1.1.2 Receive")).toBeInTheDocument();
    await user.click(stepButton("ST-02"));
    expect(await within(side()).findByText("Outside the Map")).toBeInTheDocument();
  });

  it("DIS-15: the control point line says who set it and why, or Not recorded", async () => {
    const { user } = open({
      "ST-01": stepDetails("ST-01", {
        control_point: {
          value: true,
          set_by_person: true,
          reason: "It stops the work.",
          path_names: [],
        },
      }),
      "ST-02": stepDetails("ST-02", {
        control_point: { value: null, set_by_person: false, reason: null, path_names: [] },
      }),
      "ST-03": stepDetails("ST-03", {
        control_point: {
          value: true,
          set_by_person: false,
          reason: null,
          path_names: ["Isolation path"],
        },
      }),
    });
    await select(user, "ST-01");
    const line = (label = "Control point") =>
      within(side()).getByText(label, { selector: "dt" }).nextElementSibling;
    expect(line()).toHaveTextContent("Yes (set by you; reason: It stops the work.)");
    await user.click(stepButton("ST-02"));
    await within(side()).findByText("Not recorded", { selector: "dd" });
    expect(line()).toHaveTextContent("Not recorded");
    await user.click(stepButton("ST-03"));
    await vi.waitFor(() =>
      expect(line()).toHaveTextContent("Yes (recorded control path: Isolation path)"),
    );
  });

  it("DIS-14: Flow lists the steps before and after as links, and a link chooses that step", async () => {
    const { user } = open();
    await select(user, "ST-01");
    const flow = within(side());
    expect(flow.getByText("Start of the flow")).toBeInTheDocument();
    await user.click(flow.getByRole("button", { name: "ST-02 Check the identity papers" }));
    expect(
      await screen.findByRole("heading", { level: 2, name: "Check the identity papers" }),
    ).toBeInTheDocument();
    expect(stepButton("ST-02")).toHaveAttribute("aria-current", "true");
    expect(flow.getByRole("button", { name: "Add Previous Step" })).toBeEnabled();
    expect(flow.getByRole("button", { name: "Add Next Step" })).toBeEnabled();
  });

  it("DIS-14: a flow that goes back is listed with a note, because the map does not draw it", async () => {
    const { user } = open({
      "ST-01": stepDetails("ST-01", {
        flow_from: [
          {
            step_id: "ST-04",
            label: "Sign the release form",
            kind: "stated",
            added_by_you: false,
            backward: true,
          },
        ],
      }),
    });
    await select(user, "ST-01");
    expect(
      within(side()).getByText(
        "This flow goes back to an earlier stage. The map does not draw it.",
      ),
    ).toBeInTheDocument();
  });

  it("DIS-13, FND-06: a flow whose order was read from reading order says so, so it is never taken for one the source states", async () => {
    const { user } = open({
      "ST-01": stepDetails("ST-01", {
        flow_to: [
          {
            step_id: "ST-02",
            label: "Check the identity papers",
            kind: "stated",
            added_by_you: false,
            backward: false,
            inferred: true,
          },
        ],
      }),
    });
    await select(user, "ST-01");
    expect(within(side()).getByText("Order inferred")).toBeInTheDocument();
  });

  it("DIS-17: Roles reads Not recorded, with no link, until the roles are built", async () => {
    const { user } = open();
    await select(user, "ST-01");
    const roles = within(side()).getByRole("heading", { name: "Roles" }).nextElementSibling;
    expect(roles).toHaveTextContent("Not recorded");
    expect(within(side()).queryByRole("link", { name: /Roles and RACI/ })).toBeNull();
    expect(within(side()).queryByRole("button", { name: /Roles and RACI/ })).toBeNull();
  });

  it("DIS-17: Evidence gives the file, the page, the line of the page text and the quote, and Show Page shows the page", async () => {
    const { user } = open();
    await select(user, "ST-01");
    const panel = within(side());
    expect(panel.getByText("training-deck.pdf, page 3")).toBeInTheDocument();
    expect(panel.getByText("Line 5 of the page text")).toBeInTheDocument();
    expect(
      panel.getByText("“The clerk receives the application and logs it.”"),
    ).toBeInTheDocument();
    await user.click(panel.getByRole("button", { name: "Show Page 3 of S1" }));
    expect(panel.getByAltText("Page 3 of S1")).toHaveAttribute(
      "src",
      `/api/initiatives/${ID}/discover/pages/S1/3.png`,
    );
    await user.click(panel.getByRole("button", { name: "Hide Page 3 of S1" }));
    expect(panel.queryByAltText("Page 3 of S1")).toBeNull();
  });

  it("DIS-17, FND-17: the Show Page button names its source, so two evidence items on page 2 of different sources are two different buttons (M5 end-to-end check)", async () => {
    const { user } = open();
    await select(user, "ST-01");
    const button = within(side()).getByRole("button", { name: "Show Page 3 of S1" });
    // The visible words are inside the name (WCAG label in name).
    expect(button).toHaveTextContent("Show Page 3");
    expect(button.getAttribute("aria-label")).toContain(button.textContent ?? "");
    await user.click(button);
  });

  it("DIS-17 (A2): a quote on a drawn arrow says the relation was read from the arrow", async () => {
    const { user } = open({
      "ST-01": stepDetails("ST-01", {
        evidence: [evidence({ relation_from_arrow: true, page: null, line_index: null })],
      }),
    });
    await select(user, "ST-01");
    expect(within(side()).getByText("relation read from a drawn arrow")).toBeInTheDocument();
    expect(within(side()).getByText("training-deck.pdf, page Not recorded")).toBeInTheDocument();
    expect(within(side()).queryByRole("button", { name: /Show Page/ })).toBeNull();
  });

  it("DIS-17: Checks list each check with a tick or a warning in words", async () => {
    const { user } = open({
      "ST-01": stepDetails("ST-01", {
        checks: [
          { ok: true, text: "Quote found" },
          { ok: false, text: "Needs a person" },
        ],
      }),
    });
    await select(user, "ST-01");
    const list = within(side()).getByRole("list", { name: "Checks on ST-01" });
    expect(within(list).getByRole("img", { name: "Passed" })).toBeInTheDocument();
    expect(within(list).getByRole("img", { name: "Needs a look" })).toBeInTheDocument();
  });

  it("DIS-17: a step with no recorded check says so instead of listing nothing", async () => {
    const { user } = open({
      "ST-01": stepDetails("ST-01", { checks: [], checks_recorded: false }),
    });
    await select(user, "ST-01");
    expect(within(side()).getByText("No check was recorded for this step.")).toBeInTheDocument();
  });

  it("DIS-17: the open items of the step are listed with their reason", async () => {
    const { user } = open();
    await select(user, "ST-03");
    expect(within(side()).getByRole("heading", { name: "Open Items" })).toBeInTheDocument();
    expect(
      within(side()).getByText("The step is not placed on the capability map.", { exact: false }),
    ).toBeInTheDocument();
  });

  it("DIS-17: the closing note of the prototype ends the panel", async () => {
    const { user } = open();
    await select(user, "ST-01");
    expect(
      within(side()).getByText(
        "Step IDs, stage numbers and summaries are the product’s. The source text and evidence are quoted from the document.",
      ),
    ).toBeInTheDocument();
  });

  it("a Details that cannot be loaded says so and offers Retry", async () => {
    const { user, map } = open();
    map.getStepDetails.mockRejectedValueOnce(
      new ApiError("The backend could not be reached.", null),
    );
    await screen.findByRole("region", { name: "Process map, swimlane" });
    await user.click(stepButton("ST-01"));
    const alert = await within(side()).findByRole("alert");
    expect(alert).toHaveTextContent("The details of ST-01 could not be loaded");
    await user.click(within(alert).getByRole("button", { name: "Retry" }));
    expect(await within(side()).findByText("Source Text")).toBeInTheDocument();
  });
});

describe("DIS-15, DIS-18, AIS-17: an image-read step", () => {
  it("shows the real page image and what the model read, never a placeholder", async () => {
    const { user, container } = open({ "ST-04": imageReadDetails("ST-04") });
    await select(user, "ST-04");
    const panel = within(side());
    const picture = panel.getByAltText("Page 24 of S1");
    expect(picture).toHaveAttribute("src", `/api/initiatives/${ID}/discover/pages/S1/24.png`);
    expect(panel.getByText(/^The model read:/)).toHaveTextContent(
      "The model read: “Sign the release form”",
    );
    expect(
      panel.getByText(/The quote check shows the words are in that reading/),
    ).toBeInTheDocument();
    expect(panel.getByText("Image Page to Check")).toBeInTheDocument();
    expect(panel.queryByText(/placeholder/i)).toBeNull();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("Mark This Page as Checked asks first, with the number of units from the backend's count and the ones that stay rejected", async () => {
    const { user, map } = open({ "ST-04": imageReadDetails("ST-04") });
    map.checkPage.mockResolvedValueOnce({
      units_affected: 4,
      units_rejected_on_page: 1,
      applied: false,
    });
    await select(user, "ST-04");
    await user.click(within(side()).getByRole("button", { name: "Mark This Page as Checked" }));
    expect(map.checkPage).toHaveBeenCalledWith(ID, "S1", 24, false);
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("Mark 4 units on page 24 of S1 as checked by you?");
    expect(dialog).toHaveTextContent(
      "You are confirming the page image matches what was read. 1 unit on this page failed a check and stays rejected.",
    );
    expect(map.checkPage).toHaveBeenCalledTimes(1);
    map.checkPage.mockResolvedValueOnce({
      units_affected: 4,
      units_rejected_on_page: 1,
      applied: true,
    });
    await user.click(within(dialog).getByRole("button", { name: "Mark as Checked" }));
    expect(map.checkPage).toHaveBeenLastCalledWith(ID, "S1", 24, true);
    expect(
      await within(toasts()).findByText("Marked 4 units on page 24 of S1 as checked."),
    ).toBeInTheDocument();
  });

  it("O11: after Mark as Checked focus goes to the Details panel, not to the page body", async () => {
    const { user, map } = open({ "ST-04": imageReadDetails("ST-04") });
    map.checkPage.mockResolvedValueOnce({
      units_affected: 4,
      units_rejected_on_page: 0,
      applied: false,
    });
    await select(user, "ST-04");
    await user.click(within(side()).getByRole("button", { name: "Mark This Page as Checked" }));
    const dialog = await screen.findByRole("alertdialog");
    map.checkPage.mockResolvedValueOnce({
      units_affected: 4,
      units_rejected_on_page: 0,
      applied: true,
    });
    // the next read of the details shows the page as checked
    map.getStepDetails.mockImplementation((_id, stepId) =>
      Promise.resolve({
        ...imageReadDetails(stepId),
        page_checks: [{ source_id: "S1", page: 24, units_to_check: 0, checked: true }],
      }),
    );
    await user.click(within(dialog).getByRole("button", { name: "Mark as Checked" }));
    await within(side()).findByText("Page 24 of S1 was checked by you.");
    await waitFor(() => expect(side()).toHaveFocus());
  });

  it("with no unit that failed the sentence about rejected units is left out, and Cancel changes nothing", async () => {
    const { user, map } = open({ "ST-04": imageReadDetails("ST-04") });
    map.checkPage.mockResolvedValueOnce({
      units_affected: 1,
      units_rejected_on_page: 0,
      applied: false,
    });
    await select(user, "ST-04");
    await user.click(within(side()).getByRole("button", { name: "Mark This Page as Checked" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent("Mark 1 unit on page 24 of S1 as checked by you?");
    expect(dialog).not.toHaveTextContent("failed a check");
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(map.checkPage).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("a page with no unit waiting for a check says so, in words, and opens no dialog", async () => {
    const { user, map } = open({ "ST-04": imageReadDetails("ST-04") });
    map.checkPage.mockResolvedValueOnce({
      units_affected: 0,
      units_rejected_on_page: 0,
      applied: false,
    });
    await select(user, "ST-04");
    await user.click(within(side()).getByRole("button", { name: "Mark This Page as Checked" }));
    expect(
      await within(side()).findByText("No unit on page 24 of S1 is waiting for a check."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("a page that was checked says so and offers no button", async () => {
    const { user } = open({
      "ST-04": {
        ...imageReadDetails("ST-04"),
        page_checks: [{ source_id: "S1", page: 24, units_to_check: 0, checked: true }],
      },
    });
    await select(user, "ST-04");
    expect(within(side()).getByText("Page 24 of S1 was checked by you.")).toBeInTheDocument();
    expect(within(side()).queryByRole("button", { name: /Mark This Page as Checked/ })).toBeNull();
  });
});

describe("DIS-13: a step the person added", () => {
  it("shows the reason it is missing from the documents, an Added by You chip and no page", async () => {
    const { user } = open({ "ST-05": addedDetails("ST-05") });
    await select(user, "ST-05");
    const panel = within(side());
    expect(panel.getByText("Not stated in source. Added by you.")).toBeInTheDocument();
    expect(panel.getByText("Reason: The documents do not show the stamp.")).toBeInTheDocument();
    expect(panel.getByText("Added by You", { selector: "span" })).toBeInTheDocument();
    expect(panel.getByText("Added by You", { selector: "dd" })).toBeInTheDocument();
    expect(panel.queryByRole("button", { name: /Show Page/ })).toBeNull();
    expect(panel.getByText("Not stated in source.")).toBeInTheDocument();
  });

  it("DIS-14: a flow the person added is removed at once, with no reason asked", async () => {
    const { user, map } = open({ "ST-05": addedDetails("ST-05") });
    map.disconnectSteps.mockResolvedValue([]);
    await select(user, "ST-05");
    await user.click(
      within(side()).getByRole("button", { name: "Remove the flow from ST-04 to ST-05" }),
    );
    expect(map.disconnectSteps).toHaveBeenCalledWith(ID, "ST-04", "ST-05", undefined);
    expect(
      await within(toasts()).findByText("Removed the flow from ST-04 to ST-05."),
    ).toBeInTheDocument();
  });
});

describe("DIS-14, R8: removing a flow the sources state", () => {
  it("asks for a reason first, keeps Remove off until there is one, and sends it", async () => {
    const { user, map } = open();
    await select(user, "ST-01");
    await user.click(
      within(side()).getByRole("button", { name: "Remove the flow from ST-01 to ST-02" }),
    );
    expect(map.disconnectSteps).not.toHaveBeenCalled();
    const reason = within(side()).getByRole("textbox", { name: /Reason for Removing the Flow/ });
    expect(reason).toHaveFocus();
    const remove = within(side()).getByRole("button", { name: "Remove Flow" });
    expect(remove).toBeDisabled();
    await user.type(reason, "The order is wrong.");
    map.disconnectSteps.mockResolvedValue([]);
    await user.click(remove);
    expect(map.disconnectSteps).toHaveBeenCalledWith(ID, "ST-01", "ST-02", "The order is wrong.");
  });

  it("the backend's refusal is shown beside the reason, and Cancel puts the form away", async () => {
    const { user, map } = open();
    await select(user, "ST-01");
    await user.click(
      within(side()).getByRole("button", { name: "Remove the flow from ST-01 to ST-02" }),
    );
    await user.type(within(side()).getByRole("textbox", { name: /Reason/ }), "Because");
    map.disconnectSteps.mockRejectedValue(
      new ApiError("x", 409, null, "That flow does not exist. Nothing was changed."),
    );
    await user.click(within(side()).getByRole("button", { name: "Remove Flow" }));
    expect(
      await within(side()).findByText("That flow does not exist. Nothing was changed."),
    ).toBeInTheDocument();
    await user.click(within(side()).getByRole("button", { name: "Cancel" }));
    expect(within(side()).queryByRole("textbox", { name: /Reason for Removing/ })).toBeNull();
  });

  it("the red x on the map for a flow the sources state asks for the reason in the panel", async () => {
    const { user } = open();
    await select(user, "ST-01");
    await user.click(
      within(swimlane()).getByRole("button", { name: "Remove the flow from ST-01 to ST-02" }),
    );
    expect(
      await within(side()).findByRole("textbox", { name: /Reason for Removing the Flow/ }),
    ).toBeInTheDocument();
  });
});

describe("DIS-16, DIS-18: review, edit and comments", () => {
  it("Accept, Reject and Reset Review call the backend with the action and show the answer", async () => {
    const { user, map } = open();
    await select(user, "ST-01");
    map.reviewStep.mockResolvedValueOnce(
      stepDetails("ST-01", { review: "accepted", review_label: "Accepted", can_reset: true }),
    );
    await user.click(within(side()).getByRole("button", { name: "Accept ST-01" }));
    expect(map.reviewStep).toHaveBeenLastCalledWith(ID, "ST-01", "accept");
    expect(await within(side()).findByText("Accepted")).toBeInTheDocument();
    expect(within(side()).getByRole("button", { name: "Accept ST-01" })).toBeDisabled();
    map.reviewStep.mockResolvedValueOnce(
      stepDetails("ST-01", {
        review: "rejected",
        review_label: "Rejected",
        can_restore: true,
        can_accept: true,
      }),
    );
    await user.click(within(side()).getByRole("button", { name: "Reject ST-01" }));
    expect(map.reviewStep).toHaveBeenLastCalledWith(ID, "ST-01", "reject");
    expect(
      await within(side()).findByRole("button", { name: "Restore ST-01" }),
    ).toBeInTheDocument();
    expect(within(side()).queryByRole("button", { name: "Reject ST-01" })).toBeNull();
    expect(
      within(side()).getByText(
        "Rejected by you. It stays visible but no longer counts toward coverage or handovers.",
      ),
    ).toBeInTheDocument();
    map.reviewStep.mockResolvedValueOnce(stepDetails("ST-01"));
    await user.click(within(side()).getByRole("button", { name: "Restore ST-01" }));
    expect(map.reviewStep).toHaveBeenLastCalledWith(ID, "ST-01", "restore");
  });

  it("a step a verifier rejected can be neither accepted nor edited, and the panel says why", async () => {
    const { user } = open({
      "ST-06": stepDetails("ST-06", {
        review: "rejected",
        review_label: "Rejected",
        rejected_by_check: true,
        can_accept: false,
        can_edit: false,
        can_reject: false,
        can_restore: false,
      }),
    });
    await select(user, "ST-06");
    expect(within(side()).getByRole("button", { name: "Accept ST-06" })).toBeDisabled();
    expect(within(side()).getByRole("button", { name: "Edit ST-06" })).toBeDisabled();
    expect(within(side()).getByText(/A verifier rejected this unit/)).toBeInTheDocument();
    expect(within(side()).queryByText(/Rejected by you/)).toBeNull();
  });

  it("a refusal from the backend is shown in its words", async () => {
    const { user, map } = open();
    map.reviewStep.mockRejectedValue(
      new ApiError("x", 409, null, "Already accepted. Nothing was changed."),
    );
    await select(user, "ST-01");
    await user.click(within(side()).getByRole("button", { name: "Accept ST-01" }));
    expect(
      await within(side()).findByText("Already accepted. Nothing was changed."),
    ).toBeInTheDocument();
  });

  it("DIS-16: Edit needs a reason and a change, sends only what changed, and puts focus back on Edit", async () => {
    const { user, map } = open();
    await select(user, "ST-01");
    await user.click(within(side()).getByRole("button", { name: "Edit ST-01" }));
    const panel = within(side());
    expect(
      panel.getByText(
        "Your edit is saved as a correction. The original text stays in the history.",
      ),
    ).toBeInTheDocument();
    const description = panel.getByRole("textbox", { name: /Step Description/ });
    expect(description).toHaveFocus();
    const save = panel.getByRole("button", { name: "Save Edit" });
    expect(save).toBeDisabled();
    await user.type(description, " in full");
    // a change with no reason is not enough
    expect(save).toBeDisabled();
    await user.type(
      panel.getByRole("textbox", { name: /Reason for the Change/ }),
      "The wording was short.",
    );
    expect(save).toBeEnabled();
    await user.selectOptions(panel.getByRole("combobox", { name: "Role" }), "l-2");
    await user.selectOptions(panel.getByRole("combobox", { name: "Control Point" }), "yes");
    map.editStep.mockResolvedValue(
      stepDetails("ST-01", {
        review: "edited",
        review_label: "Edited",
        original_label: "Synthetic step ST-01",
        edit_reason: "The wording was short.",
      }),
    );
    await user.click(save);
    expect(map.editStep).toHaveBeenCalledWith(ID, "ST-01", {
      label: "Synthetic step ST-01 in full",
      lane: "l-2",
      control_point: true,
      reason: "The wording was short.",
    });
    expect(
      await within(toasts()).findByText("Changed ST-01. The change is logged."),
    ).toBeInTheDocument();
    expect(await within(side()).findByRole("button", { name: "Edit ST-01" })).toHaveFocus();
    expect(within(side()).getByText(/^Original:/)).toHaveTextContent(
      "Original: “Synthetic step ST-01”. Reason: The wording was short.",
    );
  });

  it("DIS-16: the role and stage lists are the data's, with Not stated in source for a step with none", async () => {
    const { user } = open();
    await select(user, "ST-01");
    await user.click(within(side()).getByRole("button", { name: "Edit ST-01" }));
    expect(
      within(within(side()).getByRole("combobox", { name: "Role" }))
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Not stated in source", "Clerk", "Manager", "Officer"]);
    expect(
      within(within(side()).getByRole("combobox", { name: "Stage" }))
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["Not stated in source", "Apply", "Check", "Approve", "Release"]);
  });

  it("DIS-16: the edit's refusal is shown in the form, and Cancel keeps what was typed away", async () => {
    const { user, map } = open();
    await select(user, "ST-01");
    await user.click(within(side()).getByRole("button", { name: "Edit ST-01" }));
    await user.type(within(side()).getByRole("textbox", { name: /Step Description/ }), "!");
    await user.type(within(side()).getByRole("textbox", { name: /Reason for the Change/ }), "Why");
    map.editStep.mockRejectedValue(
      new ApiError(
        "x",
        422,
        null,
        "That role is not one of the roles of this map. Nothing was changed.",
      ),
    );
    await user.click(within(side()).getByRole("button", { name: "Save Edit" }));
    expect(
      await within(side()).findByText(
        "That role is not one of the roles of this map. Nothing was changed.",
      ),
    ).toBeInTheDocument();
    await user.click(within(side()).getByRole("button", { name: "Cancel" }));
    expect(within(side()).queryByRole("button", { name: "Save Edit" })).toBeNull();
    expect(within(side()).getByRole("button", { name: "Edit ST-01" })).toHaveFocus();
  });

  it("DIS-18: Comments list what was said, the one local person as You, and add a new one", async () => {
    const { user, map } = open({
      "ST-01": stepDetails("ST-01", {
        comments: [{ at: "2026-11-21T10:00:00Z", actor: "local", text: "Check the date." }],
      }),
    });
    await select(user, "ST-01");
    expect(within(side()).getByText("You")).toBeInTheDocument();
    expect(within(side()).getByText("Check the date.")).toBeInTheDocument();
    const add = within(side()).getByRole("button", { name: "Add Comment" });
    expect(add).toBeDisabled();
    await user.type(within(side()).getByRole("textbox", { name: "Add a Comment" }), "Second note");
    expect(add).toBeEnabled();
    map.commentOnStep.mockResolvedValue(
      stepDetails("ST-01", {
        comments: [
          { at: "2026-11-21T10:00:00Z", actor: "local", text: "Check the date." },
          { at: "2026-11-21T10:05:00Z", actor: "local", text: "Second note" },
        ],
      }),
    );
    await user.click(add);
    expect(map.commentOnStep).toHaveBeenCalledWith(ID, "ST-01", "Second note");
    expect(await within(side()).findByText("Second note")).toBeInTheDocument();
    expect(within(side()).getByRole("textbox", { name: "Add a Comment" })).toHaveValue("");
  });

  it("S-F8: the panel with the Edit form open has no axe violations", async () => {
    const { user, container } = open();
    await select(user, "ST-01");
    await user.click(within(side()).getByRole("button", { name: "Edit ST-01" }));
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("DIS-14: choosing steps and closing the panel", () => {
  it("closing the panel puts the selection away", async () => {
    const { user } = open();
    await select(user, "ST-01");
    expect(stepButton("ST-01")).toHaveAttribute("aria-current", "true");
    fireEvent.keyDown(document, { key: "Escape" });
    await vi.waitFor(() =>
      expect(
        screen.queryByRole("complementary", { name: "Details of the selected item" }),
      ).toBeNull(),
    );
    expect(stepButton("ST-01")).not.toHaveAttribute("aria-current");
  });

  it("choosing another step changes the panel to that step", async () => {
    const { user } = open();
    await select(user, "ST-01");
    await user.click(stepButton("ST-03"));
    expect(
      await screen.findByRole("heading", { level: 2, name: "Approve the file" }),
    ).toBeInTheDocument();
  });
});
