// Mentioned, Not Supplied: Needed or Decide, changed by a person with a reason (spec 05 DIS-07; spec 01
// FND-11, FND-17; stories D2, S-F8) through the real routes, with the backend and the Discover API
// stubbed. The model's proposal is never overwritten: the original is shown once it was changed.
// Test data is synthetic.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, type DiscoverState, type NotSuppliedItem } from "../../api/discover";
import { expectNoAxeViolations } from "../../test/axe";
import {
  approvedState,
  findingsState,
  notSupplied,
  referenceDiscoverState,
  stubDiscover,
} from "../../test/discoverFixtures";
import { homeEntry, referenceEntry, response } from "../../test/fixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const ID = "ini-00000002";
const FROZEN =
  "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it.";

type Answer = DiscoverState | (() => Promise<DiscoverState>);

function open(answer: Answer, id = ID) {
  const entry = id === "ini-00000001" ? referenceEntry() : homeEntry({ id });
  stubBackend(response([entry]));
  const stubs = stubDiscover(answer);
  const view = renderApp(`/initiatives/${id}/discover`);
  return { ...stubs, ...view, user: userEvent.setup() };
}

const withItems = (items: NotSuppliedItem[], base = findingsState) =>
  base({ mentioned_not_supplied: items });

/** The Assess screen of an analysed initiative: the findings are open, so go back one step. */
async function toAssess(user: ReturnType<typeof userEvent.setup>) {
  await screen.findByRole("region", { name: "Process map, swimlane" });
  await user.click(screen.getByRole("button", { name: /Assess/ }));
  return within(await screen.findByRole("region", { name: "Reading Coverage" }));
}

const rowOf = (region: ReturnType<typeof within>, name: string) =>
  region.getByText(name).closest("li") as HTMLElement;

describe("DIS-07: a Not Supplied item shows Needed or Decide, where it comes from, and an Edit control", () => {
  it("shows the chip, the provenance wording of the backend and Edit, with the model's proposal labelled", async () => {
    const { user } = open(
      withItems([
        notSupplied(),
        notSupplied({ id: "NS-2", name: "Synthetic missing log", disposition: "Decide" }),
      ]),
    );
    const region = await toAssess(user);
    const first = within(rowOf(region, "Synthetic missing form"));
    expect(first.getByText("Needed")).toBeInTheDocument();
    expect(first.getByText("Proposed by the model")).toBeInTheDocument();
    expect(first.getByRole("button", { name: "Edit" })).toBeEnabled();
    expect(first.queryByText(/The model proposed:/)).toBeNull();
    expect(region.getByText(/proposed by the model and can be changed/)).toBeInTheDocument();
  });

  it("opens an inline form: Needed or Decide, a required reason, Save and Cancel; Save waits for a different value and a reason", async () => {
    const { user, editItem } = open(withItems([notSupplied()]));
    const region = await toAssess(user);
    const row = within(rowOf(region, "Synthetic missing form"));
    await user.click(row.getByRole("button", { name: "Edit" }));
    const disposition = row.getByRole("combobox", {
      name: /^Needed or Decide for Synthetic missing form/,
    });
    expect(
      within(disposition)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["Needed", "Decide"]);
    expect(disposition).toHaveValue("Needed");
    const reason = row.getByRole("textbox", { name: /^Reason for the Change/ });
    const save = row.getByRole("button", { name: "Save" });
    expect(save).toBeDisabled();
    // a reason alone is not a change
    await user.type(reason, "Because");
    expect(save).toBeDisabled();
    await user.selectOptions(disposition, "Decide");
    expect(save).toBeEnabled();
    // spaces are not a reason
    await user.clear(reason);
    await user.type(reason, "   ");
    expect(save).toBeDisabled();
    expect(editItem).not.toHaveBeenCalled();
    expect(row.getByRole("button", { name: "Cancel" })).toBeEnabled();
  });

  it("Save calls the backend with the value and the reason, then shows what it kept: the new value, the original and the wording", async () => {
    let changed = false;
    const after = notSupplied({
      disposition: "Decide",
      disposition_is_proposal: false,
      changed_by_you: true,
      original: "Needed",
      provenance_text: "Proposed by the model, changed by you",
      history: [
        {
          at: "2026-11-22T09:00:00Z",
          actor: "local",
          from_disposition: "Needed",
          to_disposition: "Decide",
          reason: "The site team will decide",
        },
      ],
    });
    const { user, editItem } = open(() =>
      Promise.resolve(withItems([changed ? after : notSupplied()])),
    );
    editItem.mockImplementation(() => {
      changed = true;
      return Promise.resolve(after);
    });
    const region = await toAssess(user);
    const row = within(rowOf(region, "Synthetic missing form"));
    await user.click(row.getByRole("button", { name: "Edit" }));
    await user.selectOptions(row.getByRole("combobox"), "Decide");
    await user.type(
      row.getByRole("textbox", { name: /^Reason for the Change/ }),
      "The site team will decide",
    );
    await user.click(row.getByRole("button", { name: "Save" }));
    expect(editItem).toHaveBeenCalledExactlyOnceWith(ID, "NS-1", {
      disposition: "Decide",
      reason: "The site team will decide",
    });
    const fresh = within(
      await screen
        .findByText("Proposed by the model, changed by you")
        .then((el) => el.closest("li") as HTMLElement),
    );
    expect(fresh.getByText("Decide")).toBeInTheDocument();
    expect(fresh.getByText("The model proposed: Needed.")).toBeInTheDocument();
    expect(
      fresh.getByText("Changed from Needed to Decide. Reason: The site team will decide."),
    ).toBeInTheDocument();
    // the form is gone, and focus is back on the Edit button that opened it
    expect(fresh.queryByRole("textbox")).toBeNull();
    await waitFor(() => expect(fresh.getByRole("button", { name: "Edit" })).toHaveFocus());
    expect(screen.getByRole("region", { name: "Notifications" })).toHaveTextContent(
      "NS-1 is now Decide. The change is logged.",
    );
  });

  it("Cancel closes the form, sends nothing and puts focus back on Edit", async () => {
    const { user, editItem } = open(withItems([notSupplied()]));
    const region = await toAssess(user);
    const row = within(rowOf(region, "Synthetic missing form"));
    await user.click(row.getByRole("button", { name: "Edit" }));
    await user.click(row.getByRole("button", { name: "Cancel" }));
    expect(row.queryByRole("textbox")).toBeNull();
    expect(editItem).not.toHaveBeenCalled();
    await waitFor(() => expect(row.getByRole("button", { name: "Edit" })).toHaveFocus());
  });

  it("a refusal is shown in the form in the backend's own words and the form stays open", async () => {
    const SAME = "The disposition is already Decide. Nothing was changed.";
    const { user, editItem } = open(withItems([notSupplied()]));
    editItem.mockRejectedValue(
      new ApiError(`The backend refused the request (HTTP 409). ${SAME}`, 409, null, SAME),
    );
    const region = await toAssess(user);
    const row = within(rowOf(region, "Synthetic missing form"));
    await user.click(row.getByRole("button", { name: "Edit" }));
    await user.selectOptions(row.getByRole("combobox"), "Decide");
    await user.type(row.getByRole("textbox", { name: /^Reason for the Change/ }), "Why");
    await user.click(row.getByRole("button", { name: "Save" }));
    expect(await row.findByText(SAME)).toBeInTheDocument();
    expect(row.getByText("Nothing was changed")).toBeInTheDocument();
    expect(row.getByRole("button", { name: "Save" })).toBeEnabled();
  });
});

describe("DIS-07, FND-11: after the baseline is approved the controls are off, with the reason", () => {
  it("disables Edit on every item, says the backend's sentence once, and calls nothing", async () => {
    const { user, editItem } = open(
      withItems(
        [notSupplied(), notSupplied({ id: "NS-2", name: "Synthetic missing log" })],
        approvedState,
      ),
    );
    const region = await toAssess(user);
    const buttons = region.getAllByRole("button", { name: "Edit" });
    expect(buttons).toHaveLength(2);
    for (const button of buttons) {
      expect(button).toBeDisabled();
      expect(button).toHaveAccessibleDescription(expect.stringContaining(FROZEN));
    }
    expect(region.getAllByText(FROZEN)).toHaveLength(1);
    // said above the list, where it is seen before the first disabled button
    const list = region.getByRole("list", { name: "Documents mentioned and not supplied" });
    expect(
      region.getByText(FROZEN).compareDocumentPosition(list) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    await user.click(buttons[0] as HTMLElement);
    expect(editItem).not.toHaveBeenCalled();
    expect(region.queryByRole("textbox")).toBeNull();
  });
});

describe("DIS-07, REF-09: a reference item", () => {
  it("shows a recorded value that is neither Needed nor Decide as recorded, and Edit starts with nothing chosen", async () => {
    const recorded = notSupplied({
      id: "NS-9",
      name: "Synthetic recorded form",
      disposition: "Needed if the site is new",
      disposition_is_proposal: false,
      proposed_by_model: false,
      provenance: "Manual",
      provenance_text: "Manual",
    });
    const { user, editItem } = open(withItems([recorded], referenceDiscoverState), "ini-00000001");
    const region = await toAssess(user);
    const row = within(rowOf(region, "Synthetic recorded form"));
    expect(row.getByText("Needed if the site is new")).toBeInTheDocument();
    expect(row.getByText("Manual")).toBeInTheDocument();
    expect(region.getByText(/Shown as the file recorded them/)).toBeInTheDocument();
    await user.click(row.getByRole("button", { name: "Edit" }));
    const select = row.getByRole("combobox");
    expect(select).toHaveValue("");
    expect(
      within(select)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["Needed if the site is new", "Needed", "Decide"]);
    await user.type(row.getByRole("textbox", { name: /^Reason for the Change/ }), "Site is new");
    expect(row.getByRole("button", { name: "Save" })).toBeDisabled();
    await user.selectOptions(select, "Needed");
    await user.click(row.getByRole("button", { name: "Save" }));
    expect(editItem).toHaveBeenCalledExactlyOnceWith("ini-00000001", "NS-9", {
      disposition: "Needed",
      reason: "Site is new",
    });
  });

  it("shows the original as recorded once a reference item was changed", async () => {
    const changed = notSupplied({
      id: "NS-9",
      name: "Synthetic recorded form",
      disposition: "Decide",
      disposition_is_proposal: false,
      proposed_by_model: false,
      changed_by_you: true,
      original: "Needed if the site is new",
      provenance_text: "Edited by you",
    });
    const { user } = open(withItems([changed], referenceDiscoverState), "ini-00000001");
    await screen.findByRole("region", { name: "Process map, swimlane" });
    await user.click(screen.getByRole("button", { name: /Assess/ }));
    const region = within(await screen.findByRole("region", { name: "Reading Coverage" }));
    const row = within(rowOf(region, "Synthetic recorded form"));
    expect(row.getByText("Edited by you")).toBeInTheDocument();
    expect(row.getByText("As recorded: Needed if the site is new.")).toBeInTheDocument();
  });
});

describe("S-F8, FND-17: the list and its open form have no axe violations", () => {
  it("passes axe closed, with the form open, and with the controls off", async () => {
    const { user, container } = open(withItems([notSupplied()]));
    const region = await toAssess(user);
    await expectNoAxeViolations(container);
    await user.click(region.getByRole("button", { name: "Edit" }));
    await expectNoAxeViolations(container);
  });

  it("passes axe with the controls off", async () => {
    const { user, container } = open(withItems([notSupplied()], approvedState));
    await toAssess(user);
    await expectNoAxeViolations(container);
  });
});
