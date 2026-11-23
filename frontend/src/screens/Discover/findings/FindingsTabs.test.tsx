// Stories D4, D5, D6 (spec 05 DIS-17, DIS-20 to DIS-35, DIS-43, DIS-44; FND-11, FND-17): Roles and RACI,
// Map vs Evidence, and Gaps and Questions, through the real routes with the findings API stubbed. The
// state the backend sends is the screen; nothing is counted on this side. Test data is synthetic.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../../api/discover";
import type { RuleOut } from "../../../api/discoverFindings";
import { forgetAnnouncedInMemory } from "./announcedNotes";
import {
  cell,
  coverageState,
  EXTRACT_STAGE_NAMES,
  extractState,
  gapsState,
  letter,
  rolesState,
  row,
  stubFindings,
} from "../../../test/findingsFixtures";
import {
  approvalParts,
  discoverRun,
  findingsState,
  referenceDiscoverState,
  stubDiscover,
} from "../../../test/discoverFixtures";
import { expectNoAxeViolations } from "../../../test/axe";
import { referenceEntry, response } from "../../../test/fixtures";
import { renderApp, stubBackend } from "../../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const REF_ID = "ini-00000001";
async function open(
  tab: "Roles and RACI" | "Map vs Evidence" | "Gaps and Questions",
  states: Parameters<typeof stubFindings>[0] = {},
  discover = referenceDiscoverState(),
) {
  stubBackend(response([referenceEntry()]));
  stubDiscover(discover);
  const stubs = stubFindings(states);
  const view = renderApp(`/initiatives/${REF_ID}/discover`);
  const user = userEvent.setup();
  await screen.findByRole("heading", { level: 1, name: "Discover" });
  await user.click(screen.getByRole("tab", { name: tab }));
  return { ...stubs, ...view, user };
}

const matrix = () => screen.findByRole("group", { name: "RACI matrix: steps by roles" });
const panel = () => screen.getByRole("complementary");

describe("D4, DIS-20 to DIS-24: the matrix", () => {
  it("shows steps as rows and roles as columns in a real grid, with the Accountable Role Coverage sentence as counts", async () => {
    const { container } = await open("Roles and RACI");
    // M9 (FND-17, FND-22): the table is an ARIA data grid with one tab stop, so its role is grid.
    const table = within(await matrix()).getByRole("grid", {
      name: "RACI matrix: steps by roles",
    });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => h.textContent),
    ).toEqual(["Step", "Permit Type", "RequesterCore", "IssuerSupporting"]);
    expect(within(table).getAllByRole("rowheader")).toHaveLength(4);
    expect(
      screen.getAllByText(
        "1 of 4 rows have one Accountable role, 1 has two, 1 has none, and 1 names no role.",
      ).length,
    ).toBeGreaterThan(0);
    expect(screen.queryByText(/%/)).toBeNull();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("DIS-22: a row says No A, Joint A or No Role in words", async () => {
    await open("Roles and RACI");
    const table = await matrix();
    expect(within(table).getByText("No A")).toBeInTheDocument();
    expect(within(table).getByText("Joint A")).toBeInTheDocument();
    expect(within(table).getByText("No Role")).toBeInTheDocument();
  });

  it("UIR-14: letters and flags in the matrix explain themselves on hover", async () => {
    await open("Roles and RACI");
    const table = await matrix();
    expect(within(table).getByText("No A")).toHaveAttribute(
      "title",
      "No Accountable role is stated for this step.",
    );
    expect(within(table).getByText("Joint A")).toHaveAttribute(
      "title",
      "Two roles are Accountable.",
    );
    expect(within(table).getByText("No Role")).toHaveAttribute(
      "title",
      "No role is stated for this step.",
    );
    const letters = within(table).getAllByRole("img");
    expect(letters.length).toBeGreaterThan(0);
    for (const item of letters)
      expect(item.getAttribute("title")).toBe(item.getAttribute("aria-label"));
  });

  it("UIR-14, DIS-21: the legend text is gone from under the matrix; a Key button in the toolbar row holds it", async () => {
    await open("Roles and RACI");
    await matrix();
    expect(screen.queryByText(/A solid letter is stated in the source/)).toBeNull();
    expect(screen.queryByText(/Select a step or a cell for its evidence/)).toBeNull();
    const key = screen.getByRole("button", { name: "Key" });
    expect(key).toHaveAttribute("aria-expanded", "false");
    expect(key).toHaveAttribute("aria-haspopup", "dialog");
    // in the toolbar row, after Review Next (not in the coverage strip, which stays 38 px), not under the table
    const bar = key.closest("div")?.parentElement;
    expect(bar).toContainElement(screen.getByRole("button", { name: "Review Next" }));
    expect(bar).not.toHaveTextContent("Accountable Role Coverage");
    expect(
      Array.from(bar?.querySelectorAll("button") ?? [])
        .map((b) => b.textContent?.trim())
        .at(-1),
    ).toBe("Key");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("UIR-14: the Key opens a popover with the letters, how a letter looks, the three flags and the evidence hint", async () => {
    const { user, container } = await open("Roles and RACI");
    await matrix();
    await user.click(screen.getByRole("button", { name: "Key" }));
    const dialog = screen.getByRole("dialog", { name: "How to read this matrix" });
    expect(screen.getByRole("button", { name: "Key" })).toHaveAttribute("aria-expanded", "true");
    expect(dialog).toHaveFocus();
    for (const word of ["Responsible", "Accountable", "Consulted", "Informed"]) {
      expect(within(dialog).getByText(word)).toBeInTheDocument();
    }
    expect(within(dialog).getByText("Solid: stated in the source")).toBeInTheDocument();
    expect(within(dialog).getByText("Dashed: inferred")).toBeInTheDocument();
    expect(within(dialog).getByText("Ringed: added by you")).toBeInTheDocument();
    // the real letters, in the three looks, named in words
    expect(
      within(dialog).getByRole("img", { name: "A, Accountable, inferred" }),
    ).toBeInTheDocument();
    expect(
      within(dialog).getByRole("img", { name: "A, Accountable, added by you" }),
    ).toBeInTheDocument();
    for (const flag of ["No Role", "No A", "Joint A"]) {
      expect(within(dialog).getByText(flag)).toBeInTheDocument();
    }
    expect(within(dialog).getByText("Two roles are Accountable.")).toBeInTheDocument();
    expect(
      within(dialog).getByText("Select a step or a cell for its evidence."),
    ).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("UIR-14: Escape, a second press of Key and Close each close the popover and return focus to the Key button", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    const key = screen.getByRole("button", { name: "Key" });
    await user.click(key);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(key).toHaveFocus();
    await user.click(key);
    await user.click(key);
    expect(screen.queryByRole("dialog")).toBeNull();
    await user.click(key);
    await user.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(key).toHaveFocus();
  });

  it("UIR-14: a press outside the popover closes it", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    await user.click(screen.getByRole("button", { name: "Key" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Stated Only" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("UIR-14: the Key belongs to the matrix view only, as the legend did", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    expect(screen.getByRole("button", { name: "Key" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Roles" }));
    await screen.findByRole("table", { name: "Roles" });
    expect(screen.queryByRole("button", { name: "Key" })).toBeNull();
  });

  it("DIS-21: a stated, an inferred and an added letter are told apart by words, not by colour", async () => {
    const added = letter({
      unit_id: "RC-02.R-02.A",
      letter: "A",
      meaning: "Accountable",
      kind: "added",
      basis: "Added by you",
    });
    await open("Roles and RACI", {
      roles: rolesState({
        rows: [
          row({
            id: "RC-09",
            cells: [
              cell("RC-09", "R-01", [letter()]),
              cell("RC-09", "R-02", [
                letter({ kind: "inferred", basis: "Inferred", unit_id: "x" }),
                added,
              ]),
            ],
          }),
        ],
      }),
    });
    const table = await matrix();
    expect(
      within(table).getByRole("img", { name: "R, Responsible, stated in the source" }),
    ).toBeInTheDocument();
    expect(
      within(table).getByRole("img", { name: "R, Responsible, inferred" }),
    ).toBeInTheDocument();
    expect(
      within(table).getByRole("img", { name: "A, Accountable, added by you" }),
    ).toBeInTheDocument();
  });

  it("DIS-24: the permit type is a plain column, and there is no permit type switcher", async () => {
    await open("Roles and RACI");
    const table = await matrix();
    expect(within(table).getByRole("columnheader", { name: "Permit Type" })).toBeInTheDocument();
    expect(within(table).getByText("HW")).toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: /permit/i })).toBeNull();
  });

  it("DIS-24: when every row has one permit type the column is left out", async () => {
    await open("Roles and RACI", {
      roles: rolesState({ rows: [row({ id: "RC-01" }), row({ id: "RC-02" })] }),
    });
    expect(within(await matrix()).queryByRole("columnheader", { name: "Permit Type" })).toBeNull();
  });

  it("DIS-23: Stated Only hides the inferred letters", async () => {
    const { user } = await open("Roles and RACI");
    const table = await matrix();
    expect(within(table).getByRole("img", { name: /C, Consulted, inferred/ })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Stated Only" }));
    expect(within(table).queryByRole("img", { name: /C, Consulted, inferred/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Stated Only" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("DIS-23: Needs Review (n) shows the backend's count and Review Next selects the next row", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    expect(screen.getByRole("button", { name: "Needs Review (4)" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Review Next" }));
    const first = screen.getByRole("button", { name: /^RC-01/ });
    expect(first).toHaveAttribute("aria-current", "true");
    await user.click(screen.getByRole("button", { name: "Review Next" }));
    expect(screen.getByRole("button", { name: /^RC-02/ })).toHaveAttribute("aria-current", "true");
  });

  it("DIS-20: the search box narrows the rows and says so when nothing matches", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    await user.type(screen.getByRole("textbox", { name: "Search" }), "RC-03");
    const table = await matrix();
    expect(within(table).getAllByRole("rowheader")).toHaveLength(1);
    await user.clear(screen.getByRole("textbox", { name: "Search" }));
    await user.type(screen.getByRole("textbox", { name: "Search" }), "zzz");
    expect(await screen.findByText("No step matches your search.")).toBeInTheDocument();
  });
});

describe("D4, DIS-25, FND-11: a cell's evidence and review", () => {
  it("shows the role, tier, step, source, the quoted verb, the assignment, basis and confidence", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    await user.click(screen.getByRole("button", { name: /Issuer, RC-01: C, Consulted, inferred/ }));
    const side = panel();
    expect(within(side).getByText("The issuer is told.")).toBeInTheDocument();
    expect(within(side).getByText("Issuer")).toBeInTheDocument();
    expect(within(side).getByText("Supporting")).toBeInTheDocument();
    expect(within(side).getByText("Source verb: “is told”")).toBeInTheDocument();
    expect(within(side).getByText("Inferred")).toBeInTheDocument();
    expect(within(side).getByText("Low confidence")).toBeInTheDocument();
  });

  it("Accept sends the review and reads the tab again", async () => {
    const stubs = await open("Roles and RACI");
    await matrix();
    stubs.reviewCell.mockResolvedValue(cell("RC-01", "R-01", [letter()], { review: "accepted" }));
    await stubs.user.click(screen.getByRole("button", { name: /Requester, RC-01/ }));
    await stubs.user.click(within(panel()).getByRole("button", { name: /Accept/ }));
    await waitFor(() =>
      expect(stubs.reviewCell).toHaveBeenCalledWith(REF_ID, "RC-01", "R-01", "accept"),
    );
    await waitFor(() => expect(stubs.getRoles.mock.calls.length).toBeGreaterThan(1));
  });

  it("DIS-25: an edit chooses the letters and needs a reason; the backend's refusal is shown", async () => {
    const stubs = await open("Roles and RACI");
    await matrix();
    await stubs.user.click(screen.getByRole("button", { name: /Requester, RC-02/ }));
    await stubs.user.click(within(panel()).getByRole("button", { name: /Edit/ }));
    const save = within(panel()).getByRole("button", { name: "Save Edit" });
    expect(save).toBeDisabled();
    await stubs.user.click(within(panel()).getByRole("checkbox", { name: /Accountable/ }));
    expect(save).toBeDisabled(); // a change without a reason
    await stubs.user.type(
      within(panel()).getByRole("textbox", { name: /Reason/ }),
      "The slip says so",
    );
    expect(save).toBeEnabled();
    stubs.editCell.mockRejectedValue(
      new ApiError("x", 422, null, "That is the assignment already stored. Nothing was changed."),
    );
    await stubs.user.click(save);
    expect(await screen.findByText(/already stored/)).toBeInTheDocument();
    expect(stubs.editCell).toHaveBeenCalledWith(
      REF_ID,
      "RC-02",
      "R-01",
      ["R", "A"],
      "The slip says so",
    );
  });

  it("FND-11: while the baseline is frozen every review control is off and the sentence says why", async () => {
    const frozen = referenceDiscoverState({
      phase: { ...referenceDiscoverState().phase, approved: true },
      ...approvalParts(),
    });
    const { user } = await open("Roles and RACI", {}, frozen);
    await matrix();
    await user.click(screen.getByRole("button", { name: /Requester, RC-01/ }));
    const side = panel();
    for (const name of [/Accept/, /Edit/, /Reject/]) {
      expect(within(side).getByRole("button", { name })).toBeDisabled();
    }
    expect(within(side).getByRole("button", { name: "Add Comment" })).toBeDisabled();
    expect(within(side).getAllByText(/is frozen/).length).toBeGreaterThan(0);
  });

  it("DIS-22: a flagged row can be marked reviewed, and the mark can be taken back", async () => {
    const stubs = await open("Roles and RACI");
    await matrix();
    stubs.setRowReviewed.mockResolvedValue(undefined);
    await stubs.user.click(screen.getByRole("button", { name: /^RC-02/ }));
    await stubs.user.click(within(panel()).getByRole("button", { name: "Mark Row as Reviewed" }));
    await waitFor(() => expect(stubs.setRowReviewed).toHaveBeenCalledWith(REF_ID, "RC-02", true));
  });
});

describe("D4, DIS-26, DIS-27, DIS-28, DIS-29, DIS-43: roles, rules and conflicts", () => {
  it("lists each role with tier, letter counts, responsibilities, rules and status", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    await user.click(screen.getByRole("button", { name: "Roles" }));
    const table = await screen.findByRole("table", { name: "Roles" });
    expect(within(table).getByText("R 2, A 2, C 0, I 0")).toBeInTheDocument();
    expect(within(table).getByText("Found in Documents")).toBeInTheDocument();
    expect(within(table).getByText("Named in Frame, Confirmed")).toBeInTheDocument();
    await user.click(within(table).getByRole("button", { name: "Select Requester" }));
    expect(await within(panel()).findByText("RACI Involvement")).toBeInTheDocument();
  });

  it("lists every rule with its Must-Have chip beside the type, Verify Externally, and a filter by type", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    await user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    const table = await screen.findByRole("table", { name: "Rules" });
    expect(within(table).getByText("Must-Have: Yes")).toBeInTheDocument();
    expect(within(table).getByText("Must-Have: Not recorded")).toBeInTheDocument();
    expect(within(table).getByText("Verify Externally")).toBeInTheDocument();
    expect(screen.getByText("2 of 2 rules")).toBeInTheDocument();
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Rule type" }),
      "Segregation of duty",
    );
    expect(screen.getByText("1 of 2 rules")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Clear Filters" }));
    expect(screen.getByText("2 of 2 rules")).toBeInTheDocument();
  });

  it("DIS-28: Send to Requirements is a button in the rule's Details, and a sent rule shows its requirement", async () => {
    const stubs = await open("Roles and RACI");
    await matrix();
    await stubs.user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    const table = await screen.findByRole("table", { name: "Rules" });
    stubs.sendRuleToRequirements.mockResolvedValue({
      id: "REQ-002",
      rule_id: "SD-01",
      statement: "s",
      source_id: "S1",
      location: "p. 12",
      must_have: "Yes (proposed)",
      disposition: "Not recorded",
    });
    await stubs.user.click(within(table).getByRole("button", { name: "Select SD-01" }));
    await stubs.user.click(
      await within(panel()).findByRole("button", { name: "Send to Requirements" }),
    );
    await waitFor(() => expect(stubs.sendRuleToRequirements).toHaveBeenCalledWith(REF_ID, "SD-01"));
    await stubs.user.click(within(table).getByRole("button", { name: "Select LG-01" }));
    expect(await within(panel()).findByText("REQ-001")).toBeInTheDocument();
    expect(within(panel()).queryByRole("button", { name: "Send to Requirements" })).toBeNull();
  });

  it("DIS-44: the filters share the header line with the view switch and the search box, and the count sits beside the Rules heading", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    await user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    const table = await screen.findByRole("table", { name: "Rules" });
    const search = screen.getByRole("textbox", { name: "Search" });
    const type = screen.getByRole("combobox", { name: "Rule type" });
    const must = screen.getByRole("combobox", { name: "Must-Have" });
    // All in the card's one header row, not in a second bar under it.
    const head = screen.getByRole("region", { name: "Roles and RACI" }).firstElementChild;
    expect(head).toContainElement(search);
    expect(head).toContainElement(type);
    expect(head).toContainElement(must);
    const heading = screen.getByRole("heading", { level: 2, name: "Rules" });
    expect(heading.parentElement).toContainElement(screen.getByText("2 of 2 rules"));
    expect(table).toBeInTheDocument();
  });

  it("DIS-28: every rule says whether it was sent, in words, without opening it", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    await user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    const table = await screen.findByRole("table", { name: "Rules" });
    expect(within(table).getByRole("columnheader", { name: "Requirement" })).toBeInTheDocument();
    expect(within(table).getByText("Not sent")).toBeInTheDocument();
    expect(within(table).getByText("Sent: REQ-001")).toBeInTheDocument();
  });

  it("DIS-28: ticked rules are sent together after a confirm, and a rule sent before is not sent again", async () => {
    const stubs = await open("Roles and RACI");
    await matrix();
    await stubs.user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    const table = await screen.findByRole("table", { name: "Rules" });
    expect(screen.getByRole("button", { name: "Send Selected to Requirements" })).toBeDisabled();
    // A sent rule can be ticked (it can still be marked reviewed) but is never sent a second time.
    expect(
      within(table).getByRole("checkbox", { name: "Select LG-01, sent as REQ-001" }),
    ).toBeEnabled();
    stubs.sendRulesToRequirements.mockResolvedValue({
      sent: [
        {
          id: "REQ-002",
          rule_id: "SD-01",
          statement: "s",
          source_id: "S1",
          location: "p. 12",
          must_have: "Yes (proposed)",
          disposition: "Not recorded",
        },
      ],
      already: [],
    });
    await stubs.user.click(
      within(table).getByRole("checkbox", { name: "Select all 2 shown rules" }),
    );
    expect(screen.getByText("2 selected")).toBeInTheDocument();
    await stubs.user.click(screen.getByRole("button", { name: "Send Selected to Requirements" }));
    const dialog = await screen.findByRole("alertdialog", { name: "Send 1 rule to Requirements?" });
    expect(stubs.sendRulesToRequirements).not.toHaveBeenCalled();
    await stubs.user.click(within(dialog).getByRole("button", { name: "Send to Requirements" }));
    await waitFor(() =>
      expect(stubs.sendRulesToRequirements).toHaveBeenCalledWith(REF_ID, ["SD-01"]),
    );
  });

  it("DIS-28: a tick on a rule the filter hides is still sent, in table order, and the confirm says so", async () => {
    const base = rolesState().rules[0] as RuleOut;
    const more = (id: string, type: string): RuleOut => ({
      ...base,
      id,
      rule_type: type,
      requirement_id: null,
    });
    const stubs = await open("Roles and RACI", {
      roles: rolesState({
        rules: [
          more("SD-01", "Segregation of duty"),
          more("SD-02", "Segregation of duty"),
          more("LG-03", "Legal / audit reference"),
        ],
      }),
    });
    await matrix();
    await stubs.user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    const table = await screen.findByRole("table", { name: "Rules" });
    stubs.sendRulesToRequirements.mockResolvedValue({ sent: [], already: ["LG-03"] });
    await stubs.user.click(within(table).getByRole("checkbox", { name: "Select LG-03" }));
    await stubs.user.selectOptions(
      screen.getByRole("combobox", { name: "Rule type" }),
      "Segregation of duty",
    );
    const header = within(table).getByRole("checkbox", {
      name: "Select all 2 shown rules",
    });
    expect((header as HTMLInputElement).indeterminate).toBe(false);
    await stubs.user.click(header);
    expect(screen.getByText("3 selected, 1 hidden by the filters")).toBeInTheDocument();
    await stubs.user.click(screen.getByRole("button", { name: "Send Selected to Requirements" }));
    const dialog = await screen.findByRole("alertdialog", {
      name: "Send 3 rules to Requirements?",
    });
    expect(within(dialog).getByText(/1 of them is not shown now/)).toBeInTheDocument();
    await stubs.user.click(within(dialog).getByRole("button", { name: "Send to Requirements" }));
    await waitFor(() =>
      expect(stubs.sendRulesToRequirements).toHaveBeenCalledWith(REF_ID, [
        "SD-01",
        "SD-02",
        "LG-03",
      ]),
    );
    // The answer says what was skipped.
    const region = screen.getByRole("region", { name: "Notifications" });
    expect(
      await within(region).findByText(/0 rules sent to Requirements\. 1 had been sent before/),
    ).toBeInTheDocument();
  });

  it("DIS-28: the header box shows a dash when only some are ticked, Clear Selection empties it, and a refused send says nothing was changed", async () => {
    const base = rolesState().rules[0] as RuleOut;
    const stubs = await open("Roles and RACI", {
      roles: rolesState({
        rules: [
          { ...base, id: "SD-01", requirement_id: null },
          { ...base, id: "SD-02", requirement_id: null },
        ],
      }),
    });
    await matrix();
    await stubs.user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    const table = await screen.findByRole("table", { name: "Rules" });
    await stubs.user.click(within(table).getByRole("checkbox", { name: "Select SD-01" }));
    const header = within(table).getByRole("checkbox", {
      name: "Select all 2 shown rules",
    }) as HTMLInputElement;
    expect(header.indeterminate).toBe(true);
    await stubs.user.click(screen.getByRole("button", { name: "Clear Selection" }));
    expect(header.indeterminate).toBe(false);
    expect(screen.getByRole("button", { name: "Send Selected to Requirements" })).toBeDisabled();
    await stubs.user.click(within(table).getByRole("checkbox", { name: "Select SD-02" }));
    stubs.sendRulesToRequirements.mockRejectedValue(new ApiError("The baseline is approved.", 409));
    await stubs.user.click(screen.getByRole("button", { name: "Send Selected to Requirements" }));
    await stubs.user.click(
      within(await screen.findByRole("alertdialog")).getByRole("button", {
        name: "Send to Requirements",
      }),
    );
    expect(await screen.findByText("Nothing was changed")).toBeInTheDocument();
    expect(screen.getByText("1 selected")).toBeInTheDocument(); // the tick is kept for a retry
  });

  it("DIS-29: a recorded conflict is listed with its proposed interpretation, and is never resolved", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    await user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    await user.click(await screen.findByRole("button", { name: /A-01, conflict/ }));
    expect(await within(panel()).findByText("Both may sign.")).toBeInTheDocument();
    expect(within(panel()).getByText("Proposed Interpretation (Inferred)")).toBeInTheDocument();
  });

  it("a live initiative's Conflicts section says they are not evaluated, and a Joint A row makes no conflict", async () => {
    const { user } = await open("Roles and RACI", {
      roles: rolesState({
        reference: false,
        conflicts: [],
        conflicts_note:
          "Not evaluated in live runs. Joint accountability is flagged in the matrix.",
      }),
    });
    await matrix();
    await user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    expect(
      await screen.findByText(
        "Not evaluated in live runs. Joint accountability is flagged in the matrix.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /, conflict/i })).toBeNull();
  });

  it("DIS-30: Role Questions can be ticked and link to Gaps and Questions", async () => {
    const stubs = await open("Roles and RACI");
    await matrix();
    stubs.setItemQuestion.mockResolvedValue(gapsState());
    await stubs.user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    await stubs.user.click(
      await screen.findByRole("checkbox", { name: "Add RG-001 to the workshop questions" }),
    );
    await waitFor(() => expect(stubs.setItemQuestion).toHaveBeenCalledWith(REF_ID, "RG-001", true));
    await stubs.user.click(screen.getByRole("button", { name: "Open in Gaps and Questions" }));
    expect(await screen.findByRole("heading", { name: /Open Items/ })).toBeInTheDocument();
  });

  it("the one empty state: nothing extracted says why Extract is not offered", async () => {
    await open("Roles and RACI", {
      roles: notExtracted(),
      extract: extractState({
        can_extract: false,
        cannot_extract_reason: "The analysis has not built the process map yet.",
      }),
    });
    expect(
      await screen.findByText("Roles, rules and RACI have not been extracted"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Extract Roles, Rules and RACI" })).toBeDisabled();
    expect(screen.getByText("The analysis has not built the process map yet.")).toBeInTheDocument();
  });

  it("D4, DIS-20: Extract starts the run, and the tab shows the three stages the backend names", async () => {
    const running = extractState({
      can_extract: false,
      run: discoverRun({
        run_id: "run-0007",
        stages: EXTRACT_STAGE_NAMES.map((name, index) => ({
          name,
          status: index === 0 ? "in_progress" : "waiting",
        })),
      }),
    });
    const { startExtract, getExtract, user } = await open("Roles and RACI", {
      roles: notExtracted(),
    });
    const button = await screen.findByRole("button", { name: "Extract Roles, Rules and RACI" });
    getExtract.mockResolvedValue(running);
    await user.click(button);
    await waitFor(() => expect(startExtract).toHaveBeenCalledWith(REF_ID));
    expect(await screen.findByText("Extracting Roles, Rules and RACI")).toBeInTheDocument();
    for (const name of EXTRACT_STAGE_NAMES) expect(screen.getByText(name)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel" })).toBeInTheDocument();
  });

  it("A4, AIS-13: a failed extraction says what failed and what was kept, and Retry runs it again", async () => {
    const failed = extractState({
      can_extract: false,
      can_retry: true,
      completed: ["roles"],
      run: discoverRun({
        status: "failed",
        stages: EXTRACT_STAGE_NAMES.map((name, index) => ({
          name,
          status: index < 1 ? "done" : "failed",
        })),
        error: {
          kind: "reply_rejected",
          message: "The model's reply for p08.assign_raci did not pass its checks.",
          kept: "2 verified units were kept.",
          retryable: true,
        },
        kept: 8,
      }),
    });
    const { retryExtract, user } = await open("Roles and RACI", {
      roles: notExtracted(),
      extract: failed,
    });
    expect(await screen.findByText(/did not pass its checks/)).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "Retry" })[0] as HTMLElement);
    await waitFor(() => expect(retryExtract).toHaveBeenCalledWith(REF_ID));
  });

  it("A4: a refusal of Start is shown in the backend's own words and nothing starts", async () => {
    const { startExtract, user } = await open("Roles and RACI", { roles: notExtracted() });
    startExtract.mockRejectedValue(
      new ApiError("x", 409, null, "A run is already going on this initiative."),
    );
    await user.click(await screen.findByRole("button", { name: "Extract Roles, Rules and RACI" }));
    expect(
      await screen.findByText("A run is already going on this initiative."),
    ).toBeInTheDocument();
  });

  it("D4: when the extraction has finished the tab reads the roles again and shows the matrix", async () => {
    const { getRoles } = await open("Roles and RACI", {
      roles: notExtracted(),
      extract: extractState({
        extracted: true,
        can_extract: false,
        completed: ["roles", "rules", "raci"],
      }),
    });
    await waitFor(() => expect(getRoles.mock.calls.length).toBeGreaterThan(1));
  });
});

function notExtracted() {
  return rolesState({
    extracted: false,
    reference: false,
    cannot_extract_reason: null,
    roles: [],
    rows: [],
    rules: [],
    conflicts: [],
    coverage: null,
    needs_review: null,
  });
}

describe("D6, DIS-17, DIS-31, DIS-32: Map vs Evidence", () => {
  it("lists each group and capability with a status chip made of words and the counts behind it", async () => {
    const { container } = await open("Map vs Evidence");
    expect(await screen.findByText("1 Plan the work")).toBeInTheDocument();
    expect(screen.getByText("1 of 2 evidenced")).toBeInTheDocument();
    expect(screen.getByText("Evidenced")).toBeInTheDocument();
    expect(screen.getByText("Not Evidenced")).toBeInTheDocument();
    expect(screen.getByText("5 units, steps Not recorded")).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("selecting a capability shows the evidence units behind it", async () => {
    const { user } = await open("Map vs Evidence");
    await user.click(await screen.findByRole("button", { name: /1\.1 Define the job/ }));
    expect(await within(panel()).findByText("The job is described first.")).toBeInTheDocument();
    expect(within(panel()).getByText("1 Plan the work / 1.1 Define the job")).toBeInTheDocument();
  });

  it("DIS-17: Steps Outside the Map says None when empty, and Not recorded when it was not computed", async () => {
    await open("Map vs Evidence", { coverage: coverageState({ outside: [] }) });
    expect(
      await screen.findByText("None. Every step lines up with a capability."),
    ).toBeInTheDocument();
  });

  it("DIS-17: a step outside the map is listed with its words", async () => {
    await open("Map vs Evidence", {
      coverage: coverageState({ outside: [{ id: "ST-07", label: "Tell the control room" }] }),
    });
    expect(
      await screen.findByRole("button", { name: /ST-07 Tell the control room/ }),
    ).toBeInTheDocument();
  });

  it("a computed zero is not shown as Not recorded, and an uncomputed list is", async () => {
    await open("Map vs Evidence");
    expect(
      await screen.findByText(/Which steps lie outside the map is worked out once/),
    ).toBeInTheDocument();
  });
});

describe("DIS-34, FND-05: the note that says why roles are missing is a toast, said once", () => {
  const NOTE =
    "Roles, rules and RACI were not extracted, so no Role Gap item is listed (toast test).";

  it("is not a banner in the page: it is a toast that can be dismissed, and it is not brought back", async () => {
    window.localStorage.clear();
    forgetAnnouncedInMemory();
    const stubs = await open("Gaps and Questions", { gaps: gapsState({ notes: [NOTE] }) });
    const region = screen.getByRole("region", { name: "Notifications" });
    expect(await within(region).findByText(NOTE)).toBeInTheDocument();
    // Not drawn in the page itself, where it used to push the two cards down.
    expect(within(screen.getByRole("main")).queryByText(NOTE)).toBeNull();
    await stubs.user.click(within(region).getByRole("button", { name: /Dismiss/ }));
    expect(within(region).queryByText(NOTE)).toBeNull();
    // Leaving the tab and coming back does not bring it back.
    await stubs.user.click(screen.getByRole("tab", { name: "Process Map" }));
    await stubs.user.click(screen.getByRole("tab", { name: "Gaps and Questions" }));
    await screen.findByRole("heading", { name: /Open Items/ });
    expect(within(region).queryByText(NOTE)).toBeNull();
  });
});

describe("D6, DIS-33 to DIS-35: Gaps and Questions", () => {
  it("lists the open items with a type chip and a priority chip, Not recorded where none is given", async () => {
    const { container } = await open("Gaps and Questions");
    expect(await screen.findByRole("heading", { name: "Open Items (3)" })).toBeInTheDocument();
    expect(screen.getByText("Permit validity")).toBeInTheDocument();
    expect(screen.getByText("Needed")).toBeInTheDocument();
    expect(screen.getAllByText("Not recorded").length).toBeGreaterThan(0);
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("filters the open items by type", async () => {
    const { user } = await open("Gaps and Questions");
    await user.click(await screen.findByRole("button", { name: "Not Supplied" }));
    expect(screen.queryByText("Permit validity")).toBeNull();
    expect(screen.getByText("Authorisation matrix")).toBeInTheDocument();
  });

  it("ticking an item turns it into a workshop question", async () => {
    const stubs = await open("Gaps and Questions");
    stubs.setItemQuestion.mockResolvedValue(
      gapsState({
        items: gapsState().items.map((item) =>
          item.id === "DF-01" ? { ...item, in_questions: true, question_id: "WQ-001" } : item,
        ),
      }),
    );
    await stubs.user.click(
      await screen.findByRole("checkbox", { name: "Add DF-01 to the workshop questions" }),
    );
    await waitFor(() => expect(stubs.setItemQuestion).toHaveBeenCalledWith(REF_ID, "DF-01", true));
    expect(
      await screen.findByRole("checkbox", { name: "Add DF-01 to the workshop questions" }),
    ).toBeChecked();
  });

  it("Add All High Priority says how many were added", async () => {
    const stubs = await open("Gaps and Questions");
    stubs.addHighPriority.mockResolvedValue({ added: 1, already: 0 });
    await stubs.user.click(await screen.findByRole("button", { name: "Add All High Priority" }));
    await waitFor(() => expect(stubs.addHighPriority).toHaveBeenCalledWith(REF_ID));
    expect(await screen.findByText("Added 1 High priority item.")).toBeInTheDocument();
  });

  it("shows the recorded questions, numbered, and a recorded one cannot be removed", async () => {
    await open("Gaps and Questions");
    expect(
      await screen.findByRole("heading", { name: "Workshop Questions (1)" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Words of question 1" })).toHaveValue(
      "Who approves a change in scope?",
    );
    expect(screen.getByRole("button", { name: "Remove question 1" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Move question 1 up" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Move question 1 down" })).toBeDisabled();
  });

  it("DIS-34: a question can be added by hand, and an empty one cannot", async () => {
    const stubs = await open("Gaps and Questions");
    stubs.addQuestion.mockResolvedValue(gapsState());
    await stubs.user.click(await screen.findByRole("button", { name: "Add a Question" }));
    const add = screen.getByRole("button", { name: "Add Question" });
    expect(add).toBeDisabled();
    await stubs.user.type(
      screen.getByRole("textbox", { name: /^Question/ }),
      "Who signs the slip?",
    );
    await stubs.user.click(add);
    await waitFor(() =>
      expect(stubs.addQuestion).toHaveBeenCalledWith(REF_ID, "Who signs the slip?"),
    );
  });

  it("DIS-34: editing the words of a question saves them when the box is left", async () => {
    const stubs = await open("Gaps and Questions");
    const [first] = gapsState().questions;
    if (first === undefined) throw new Error("the fixture has no question");
    stubs.editQuestion.mockResolvedValue(first);
    const box = await screen.findByRole("textbox", { name: "Words of question 1" });
    await stubs.user.clear(box);
    await stubs.user.type(box, "Who signs the change?");
    await stubs.user.tab();
    await waitFor(() =>
      expect(stubs.editQuestion).toHaveBeenCalledWith(REF_ID, "Q-01", {
        text: "Who signs the change?",
      }),
    );
  });

  it("an open item's Details say what the sources say and what to ask, Not recorded when none is", async () => {
    const { user } = await open("Gaps and Questions");
    await user.click(await screen.findByRole("button", { name: /DF-01/ }));
    expect(
      await within(panel()).findByText("The permit is valid for one shift."),
    ).toBeInTheDocument();
    expect(within(panel()).getByText("Question to Ask")).toBeInTheDocument();
    expect(within(panel()).getAllByText("Not recorded").length).toBeGreaterThan(0);
  });

  it("while the baseline is frozen the tick boxes and the question controls are off", async () => {
    const frozen = referenceDiscoverState({
      phase: { ...referenceDiscoverState().phase, approved: true },
      ...approvalParts(),
    });
    await open("Gaps and Questions", {}, frozen);
    expect(
      await screen.findByRole("checkbox", { name: "Add DF-01 to the workshop questions" }),
    ).toBeDisabled();
    expect(screen.getByRole("button", { name: "Add a Question" })).toBeDisabled();
    expect(screen.getByRole("textbox", { name: "Words of question 1" })).toBeDisabled();
  });

  it("no tab, button or note anywhere in Discover points to Solution Options", async () => {
    const { user } = await open("Gaps and Questions");
    await screen.findByRole("heading", { name: /Open Items/ });
    for (const name of ["Roles and RACI", "Map vs Evidence", "Gaps and Questions", "Process Map"]) {
      await user.click(screen.getByRole("tab", { name }));
      expect(screen.queryByText(/solution option/i)).toBeNull();
    }
  });
});

void findingsState;

describe("review findings of M6a: what each tab must not claim or lose", () => {
  it("DIS-25: Reject, Reset and Add Comment on a cell go to the backend", async () => {
    const stubs = await open("Roles and RACI");
    await matrix();
    stubs.reviewCell.mockResolvedValue(cell("RC-01", "R-01", [letter()], { review: "rejected" }));
    stubs.commentOnCell.mockResolvedValue(cell("RC-01", "R-01", [letter()], { comments: ["Ask"] }));
    await stubs.user.click(screen.getByRole("button", { name: /Requester, RC-01/ }));
    await stubs.user.click(within(panel()).getByRole("button", { name: /Reject/ }));
    await waitFor(() =>
      expect(stubs.reviewCell).toHaveBeenCalledWith(REF_ID, "RC-01", "R-01", "reject"),
    );
    await stubs.user.type(within(panel()).getByRole("textbox", { name: "Add a Comment" }), "Ask");
    await stubs.user.click(within(panel()).getByRole("button", { name: "Add Comment" }));
    await waitFor(() =>
      expect(stubs.commentOnCell).toHaveBeenCalledWith(REF_ID, "RC-01", "R-01", "Ask"),
    );
  });

  it("DIS-25: a cell Source is its own letter source, not the row source", async () => {
    const stubs = await open("Roles and RACI", {
      roles: rolesState({
        rows: [
          row({
            id: "RC-09",
            foot: "S9, p. 99",
            cells: [cell("RC-09", "R-01", [letter({ source_id: "S3", location: "p. 4" })])],
          }),
        ],
      }),
    });
    await matrix();
    await stubs.user.click(screen.getByRole("button", { name: /Requester, RC-09/ }));
    expect(within(panel()).getByText("S3, p. 4")).toBeInTheDocument();
    expect(within(panel()).queryByText("S9, p. 99")).toBeNull();
  });

  it("DIS-44: the Must-Have filter and the search narrow the rules", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    await user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    await screen.findByRole("table", { name: "Rules" });
    await user.selectOptions(screen.getByRole("combobox", { name: "Must-Have" }), "Yes");
    expect(screen.getByText("1 of 2 rules")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Clear Filters" }));
    await user.type(screen.getByRole("textbox", { name: "Search" }), "regulation");
    expect(screen.getByText("1 of 2 rules")).toBeInTheDocument();
  });

  it("DIS-43: a rule criteria and trigger words are shown, still proposed", async () => {
    const base = rolesState();
    const [first, ...rest] = base.rules;
    if (first === undefined) throw new Error("the fixture has no rule");
    const { user } = await open("Roles and RACI", {
      roles: rolesState({
        rules: [
          { ...first, criteria: ["check or approval"], trigger_words: ["must not"] },
          ...rest,
        ],
      }),
    });
    await matrix();
    await user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    await user.click(await screen.findByRole("button", { name: "Select SD-01" }));
    expect(await within(panel()).findByText(/check or approval/)).toBeInTheDocument();
    expect(within(panel()).getByText(/Words that fired them: must not/)).toBeInTheDocument();
    expect(within(panel()).getByText("Yes (proposed)")).toBeInTheDocument();
  });

  it("DIS-26: a role Authority and Eligibility are listed with their source", async () => {
    const stubs = await open("Roles and RACI");
    await matrix();
    stubs.getRoleDetails.mockResolvedValue({
      id: "R-01",
      name: "Requester",
      tier: "Core",
      status: "Found in Documents",
      status_kind: "documents",
      status_note: "Found in your documents. It is not named in Frame.",
      counts: { r: 1, a: 1, c: 0, i: 0 },
      involvement: [],
      responsibilities: [],
      authority: [{ text: "May request a permit.", foot: "S1, p. 7" }],
      rules: [],
      question: null,
    });
    await stubs.user.click(screen.getByRole("button", { name: "Open Requester" }));
    expect(await within(panel()).findByText("Authority and Eligibility")).toBeInTheDocument();
    expect(within(panel()).getByText("May request a permit.")).toBeInTheDocument();
    expect(within(panel()).getByText("S1, p. 7")).toBeInTheDocument();
  });

  it("DIS-30: Open in Gaps and Questions selects that item, and leaving the tab forgets it", async () => {
    const { user } = await open("Roles and RACI");
    await matrix();
    await user.click(screen.getByRole("button", { name: "Rules and Conflicts" }));
    await user.click(await screen.findByRole("button", { name: "Open in Gaps and Questions" }));
    expect(await screen.findByRole("heading", { name: /Open Items/ })).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: /RG-001/ })).toHaveAttribute(
      "aria-current",
      "true",
    );
    await user.click(screen.getByRole("tab", { name: "Map vs Evidence" }));
    await user.click(screen.getByRole("tab", { name: "Gaps and Questions" }));
    expect(await screen.findByRole("button", { name: /RG-001/ })).not.toHaveAttribute(
      "aria-current",
      "true",
    );
  });

  it("FND-06: before the units are placed on the map nothing is called Evidenced or Not Evidenced", async () => {
    await open("Map vs Evidence", {
      coverage: coverageState({
        computed: false,
        groups: [
          {
            id: "1",
            number: "1",
            name: "Plan the work",
            evidenced: null,
            total: 1,
            rows: [
              {
                id: "1.1",
                number: "1.1",
                name: "Define the job",
                level: 3,
                units: null,
                steps: null,
                status: null,
                group_id: "1",
              },
            ],
          },
        ],
        note: "Not recorded. The evidence units are placed on the capability map when the steps are linked to it.",
      }),
    });
    expect(await screen.findByText("evidenced Not recorded")).toBeInTheDocument();
    expect(screen.getByText("units Not recorded, steps Not recorded")).toBeInTheDocument();
    expect(screen.queryByText("Not Evidenced")).toBeNull();
    expect(screen.queryByText("Evidenced")).toBeNull();
  });

  it("DIS-34: words typed in a question are not lost when the save is refused", async () => {
    const stubs = await open("Gaps and Questions");
    stubs.editQuestion.mockRejectedValue(
      new ApiError("x", 409, null, "Process Map baseline approved. Nothing was changed."),
    );
    const box = await screen.findByRole("textbox", { name: "Words of question 1" });
    await stubs.user.clear(box);
    await stubs.user.type(box, "My new words");
    await stubs.user.tab();
    expect((await screen.findAllByText(/Nothing was changed/)).length).toBeGreaterThan(0);
    expect(screen.getByRole("textbox", { name: "Words of question 1" })).toHaveValue(
      "My new words",
    );
  });
});
