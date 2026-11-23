// Stories D4 (spec 05 DIS-26, DIS-27) and FND-05, FND-11, FND-17: mark roles and rules as reviewed
// together (change request BRV-10 to BRV-15, 23 Nov 2026). The server counts what would happen; the
// screen words it, asks first, and offers Undo. Synthetic data; the findings API is stubbed.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { RoleOut } from "../../../api/discoverFindings";
import { bulkResult, rolesState, stubFindings } from "../../../test/findingsFixtures";
import {
  approvalParts,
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

const waiting = (role: RoleOut): RoleOut => ({
  ...role,
  id: "R-03",
  name: "Gas Tester",
  review_label: "Waiting for Page Check",
  can_review: false,
});
const reviewed = (role: RoleOut): RoleOut => ({
  ...role,
  id: "R-04",
  name: "Fire Watcher",
  review: "accepted",
  review_label: "Reviewed",
  can_review: false,
  can_reset_review: true,
});

async function open(view: "Roles" | "Rules and Conflicts", discover = referenceDiscoverState()) {
  stubBackend(response([referenceEntry()]));
  stubDiscover(discover);
  const base = rolesState();
  const first = base.roles[0] as RoleOut;
  const stubs = stubFindings({
    roles: { ...base, roles: [...base.roles, waiting(first), reviewed(first)] },
  });
  const rendered = renderApp(`/initiatives/${REF_ID}/discover`);
  const user = userEvent.setup();
  await screen.findByRole("heading", { level: 1, name: "Discover" });
  await user.click(screen.getByRole("tab", { name: "Roles and RACI" }));
  await screen.findByRole("group", { name: "RACI matrix: steps by roles" });
  await user.click(screen.getByRole("button", { name: view }));
  return { ...stubs, ...rendered, user };
}

describe("BRV-10, BRV-11: the Roles view", () => {
  it("shows a Review column and a tick box for every role that marking can change", async () => {
    await open("Roles");
    const table = await screen.findByRole("table", { name: "Roles" });
    expect(within(table).getByRole("columnheader", { name: "Review" })).toBeInTheDocument();
    expect(within(table).getByText("Waiting for Page Check")).toBeInTheDocument();
    expect(within(table).getByText("Reviewed")).toBeInTheDocument();
    expect(
      within(table).getByRole("checkbox", { name: "Select Requester to mark as reviewed" }),
    ).toBeEnabled();
    // Waiting for a page check cannot be marked, and says why in its name.
    expect(
      within(table).getByRole("checkbox", { name: "Gas Tester: Waiting for Page Check" }),
    ).toBeDisabled();
    // A reviewed role can be ticked, to take the mark back.
    expect(
      within(table).getByRole("checkbox", { name: "Select Fire Watcher to mark as reviewed" }),
    ).toBeEnabled();
  });

  it("Select All Shown ticks the roles that can be changed, and Clear Selection puts them away", async () => {
    const { user } = await open("Roles");
    await user.click(screen.getByRole("button", { name: "Select All Shown (3)" }));
    expect(screen.getByText("3 selected")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Clear Selection" }));
    expect(screen.getByRole("button", { name: "Select All Shown (3)" })).toBeInTheDocument();
  });

  it("Reset Review is offered only when a ticked role was marked", async () => {
    const { user } = await open("Roles");
    const table = await screen.findByRole("table", { name: "Roles" });
    await user.click(
      within(table).getByRole("checkbox", { name: "Select Requester to mark as reviewed" }),
    );
    expect(screen.queryByRole("button", { name: "Reset Review" })).toBeNull();
    await user.click(
      within(table).getByRole("checkbox", { name: "Select Fire Watcher to mark as reviewed" }),
    );
    expect(screen.getByRole("button", { name: "Reset Review" })).toBeInTheDocument();
  });

  it("FND-11: every tick and action is off while the baseline is frozen", async () => {
    await open("Roles", {
      ...referenceDiscoverState(),
      phase: { ...referenceDiscoverState().phase, approved: true },
      ...approvalParts(),
    });
    const table = await screen.findByRole("table", { name: "Roles" });
    expect(screen.getByRole("button", { name: "Select All Shown (3)" })).toBeDisabled();
    expect(
      within(table).getByRole("checkbox", { name: "Select Requester to mark as reviewed" }),
    ).toBeDisabled();
    expect(screen.getByRole("button", { name: "Mark as Reviewed" })).toBeDisabled();
  });

  it("has no axe violation with roles ticked", async () => {
    const { user, container } = await open("Roles");
    await user.click(screen.getByRole("button", { name: "Select All Shown (3)" }));
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("BRV-12, BRV-13: marking roles, and Undo", () => {
  it("asks the server for a dry run, says what will happen, then marks and offers Undo", async () => {
    const stubs = await open("Roles");
    stubs.reviewMany
      .mockResolvedValueOnce(bulkResult({ dry_run: true, changed: 2, unit_ids: ["R-01", "R-02"] }))
      .mockResolvedValueOnce(bulkResult({ changed: 2, unit_ids: ["R-01", "R-02"] }))
      .mockResolvedValueOnce(
        bulkResult({ action: "reset", changed: 2, unit_ids: ["R-01", "R-02"] }),
      );
    await stubs.user.click(screen.getByRole("button", { name: "Select All Shown (3)" }));
    await stubs.user.click(screen.getByRole("button", { name: "Mark as Reviewed" }));
    expect(stubs.reviewMany).toHaveBeenNthCalledWith(
      1,
      REF_ID,
      "roles",
      "accept",
      expect.any(Array),
      true,
    );
    const dialog = await screen.findByRole("alertdialog", { name: "Mark 2 roles as reviewed?" });
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
    expect(
      within(dialog)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual([
      "Will mark 2 roles as reviewed.",
      "The role is marked and nothing it rests on or leads to is changed.",
    ]);
    await stubs.user.click(within(dialog).getByRole("button", { name: "Mark 2 roles" }));
    expect(await screen.findByText("Marked 2 roles as reviewed.")).toBeInTheDocument();
    expect(stubs.reviewMany).toHaveBeenNthCalledWith(
      2,
      REF_ID,
      "roles",
      "accept",
      expect.any(Array),
      false,
    );
    await stubs.user.click(screen.getByRole("button", { name: "Undo" }));
    await waitFor(() =>
      expect(stubs.reviewMany).toHaveBeenNthCalledWith(
        3,
        REF_ID,
        "roles",
        "reset",
        ["R-01", "R-02"],
        false,
      ),
    );
    expect(await screen.findByText("Put back 2 roles as not reviewed.")).toBeInTheDocument();
  });

  it("Cancel writes nothing", async () => {
    const stubs = await open("Roles");
    stubs.reviewMany.mockResolvedValue(bulkResult({ dry_run: true, changed: 2 }));
    await stubs.user.click(screen.getByRole("button", { name: "Select All Shown (3)" }));
    await stubs.user.click(screen.getByRole("button", { name: "Mark as Reviewed" }));
    const dialog = await screen.findByRole("alertdialog");
    await stubs.user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(stubs.reviewMany).toHaveBeenCalledTimes(1);
  });

  it("says so, in a toast and with no dialog, when nothing can be marked", async () => {
    const stubs = await open("Roles");
    stubs.reviewMany.mockResolvedValue(
      bulkResult({ dry_run: true, changed: 0, unit_ids: [], skipped_pending: 1 }),
    );
    await stubs.user.click(screen.getByRole("button", { name: "Select All Shown (3)" }));
    await stubs.user.click(screen.getByRole("button", { name: "Mark as Reviewed" }));
    expect(
      await screen.findByText(/Nothing here can be marked as reviewed: 1 role/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
});

describe("BRV-15: the Rules view", () => {
  it("adds Mark as Reviewed beside Send Selected, on the same ticks, and the review beside each statement", async () => {
    const stubs = await open("Rules and Conflicts");
    const table = await screen.findByRole("table", { name: "Rules" });
    expect(within(table).getAllByText("Not Reviewed").length).toBeGreaterThan(0);
    stubs.reviewMany.mockResolvedValue(
      bulkResult({ dry_run: true, changed: 2, unit_ids: ["SD-01", "LG-01"] }),
    );
    await stubs.user.click(screen.getByRole("button", { name: /Select All Shown/ }));
    // A rule sent before is ticked too, for the review; Send Selected still sends only the unsent.
    expect(screen.getByRole("button", { name: "Send Selected to Requirements" })).toBeEnabled();
    await stubs.user.click(screen.getByRole("button", { name: "Mark as Reviewed" }));
    expect(stubs.reviewMany).toHaveBeenCalledWith(
      REF_ID,
      "rules",
      "accept",
      ["SD-01", "LG-01"],
      true,
    );
    expect(
      await screen.findByRole("alertdialog", { name: "Mark 2 rules as reviewed?" }),
    ).toBeInTheDocument();
  });
});
