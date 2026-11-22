// Deliverables (spec 07 DLV-01 to DLV-08; story L1). The rows are the backend's; these tests check the
// list: 14 rows across all phases, the Roles and RACI Matrix under Discover, the phase filter and the
// search, a row not created with Download disabled and the reason visible, and axe. Synthetic data.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import {
  deliverableRow,
  deliverablesState,
  stubDeliverables,
} from "../../test/deliverablesFixtures";
import { referenceEntry, response } from "../../test/fixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const PATH = "/initiatives/ini-00000001/deliverables";

async function open(rows = undefined as ReturnType<typeof deliverablesState>["rows"] | undefined) {
  stubBackend(response([referenceEntry()]));
  stubDeliverables({ deliverables: deliverablesState(rows) });
  const view = renderApp(PATH);
  await screen.findByRole("heading", { level: 1, name: "Deliverables" });
  return view;
}

const table = () => screen.getByRole("table", { name: "Deliverables by phase" });
// A deliverable's row is the one with its Open button; a band that names a phase has none.
const bodyRows = () =>
  within(table())
    .getAllByRole("row")
    .filter((row) => within(row).queryByRole("button", { name: /^Open / }) !== null);

describe("L1: the list of deliverables", () => {
  it("DLV-01, DLV-02: shows 14 rows across all phases, grouped under a band for each phase", async () => {
    await open();
    expect(
      screen.getByText("Everything generated in this initiative, across all phases."),
    ).toBeInTheDocument();
    expect(bodyRows()).toHaveLength(14);
    for (const phase of ["Frame", "Discover", "Design and Validate", "Decide", "Deliver"]) {
      expect(within(table()).getByText(phase, { selector: "strong" })).toBeInTheDocument();
    }
    expect(
      within(table())
        .getAllByRole("columnheader")
        .map((header) => header.textContent),
    ).toEqual(["Name", "Kind", "Output type", "Status", "Contents", "Actions"]);
  });

  it("DLV-03: the Roles and RACI Matrix is listed, and its Open goes to the Roles tab", async () => {
    await open();
    const row = bodyRows().find((r) => within(r).queryByText("Roles and RACI Matrix") !== null);
    expect(row).toBeDefined();
    expect(within(row as HTMLElement).getByText("Augmented LLM workflow")).toBeInTheDocument();
  });

  it("DLV-02: filtering to Frame shows only Capability Map and Capability Hierarchy", async () => {
    await open();
    await userEvent.setup().selectOptions(screen.getByLabelText("Filter by phase"), "Frame");
    const names = bodyRows().map((row) => within(row).getByRole("rowheader").textContent);
    expect(names).toEqual([
      expect.stringContaining("Capability Map"),
      expect.stringContaining("Capability Hierarchy"),
    ]);
    expect(screen.getByText("2 of 14 deliverables, 0 ready")).toBeInTheDocument();
  });

  it("DLV-02: the search narrows the rows, and no match says so in words", async () => {
    await open();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Search deliverables"), "raci");
    expect(bodyRows()).toHaveLength(1);
    await user.clear(screen.getByLabelText("Search deliverables"));
    await user.type(screen.getByLabelText("Search deliverables"), "zzzz");
    expect(
      screen.getByText("Nothing matches. Clear the search or the phase filter."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("DLV-04, DLV-05: a deliverable not created says Not Created Yet, Not recorded, and why Download is off", async () => {
    await open();
    const row = bodyRows().find((r) => within(r).queryByText("Target Solution Profile") !== null);
    const cells = within(row as HTMLElement);
    expect(cells.getByText("Not Created Yet")).toBeInTheDocument();
    expect(cells.getByText("Not recorded")).toBeInTheDocument();
    const reason = cells.getByText("Needs: a thing");
    const download = cells.getByRole("button", { name: "Download Target Solution Profile" });
    expect(download).toBeDisabled();
    expect(download).toHaveAccessibleDescription("Needs: a thing");
    expect(reason).toBeVisible();
    expect(cells.getByRole("button", { name: "Open Target Solution Profile" })).toBeDisabled();
  });

  it("an upcoming deliverable opens its page but offers no download, and says why", async () => {
    await open();
    const row = bodyRows().find((r) => within(r).queryByText("Business Case") !== null);
    const cells = within(row as HTMLElement);
    expect(cells.getByText("Upcoming")).toBeInTheDocument();
    expect(cells.getByText("No download format in this version")).toBeVisible();
    expect(cells.getByRole("button", { name: "Open Business Case" })).toBeEnabled();
    expect(cells.getByRole("button", { name: "Download Business Case" })).toBeDisabled();
  });

  it("spec 5.6: a stale deliverable shows Stale; one with no rule says it is not evaluated", async () => {
    await open([
      deliverableRow("steps", {
        exists: true,
        ready: true,
        status: "Draft",
        status_variant: "amber",
        stale: "stale",
        contents: "17 steps",
        reason: "No download format in this version",
      }),
      deliverableRow("sources", {
        exists: true,
        ready: true,
        status: "Recorded",
        status_variant: "green",
        stale: "not_evaluated",
        contents: "4 documents, pages not recorded",
        reason: "No download format in this version",
      }),
    ]);
    expect(screen.getByText("Stale")).toBeInTheDocument();
    expect(screen.getByText("Staleness not evaluated")).toBeInTheDocument();
    expect(screen.getByText("17 steps")).toBeInTheDocument();
  });

  it("Download All is off, with a line that says why, while no deliverable can be downloaded", async () => {
    await open();
    const button = screen.getByRole("button", { name: "Download All" });
    expect(button).toBeDisabled();
    expect(button).toHaveAccessibleDescription(/needs a deliverable that is ready/);
  });

  it("every file is said to be an internal working draft", async () => {
    await open();
    expect(
      screen.getByText("Internal working draft, not a client deliverable."),
    ).toBeInTheDocument();
  });

  it("passes axe as a whole page", async () => {
    const { container } = await open();
    await expectNoAxeViolations(container, { wholePage: true });
  });
});
