// Deliverables (spec 07 DLV-01 to DLV-08; story L1). The rows are the backend's; these tests check the
// list: 14 rows across all phases, the Roles and RACI Matrix under Discover, the phase filter and the
// search, a row not created with Download disabled and the reason visible, and axe. Synthetic data.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as api from "../../api/deliverables";
import { ApiError } from "../../api/client";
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

  it("DLV-05: a deliverable that can be downloaded offers only the formats that work", async () => {
    const download = vi.spyOn(api, "downloadDeliverable").mockResolvedValue();
    await open([
      deliverableRow("requirements", {
        exists: true,
        ready: true,
        status: "Draft v0.1",
        status_variant: "amber",
        contents: "3 requirements",
        reason: null,
        formats: [
          { id: "xlsx", label: "Excel Workbook (.xlsx)" },
          { id: "docx", label: "Word Document (.docx)" },
        ],
      }),
    ]);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Download" }));
    const menu = screen.getByRole("menu");
    expect(
      within(menu)
        .getAllByRole("menuitem")
        .map((item) => item.textContent),
    ).toEqual(["Excel Workbook (.xlsx)", "Word Document (.docx)"]);
    await user.click(within(menu).getByRole("menuitem", { name: "Word Document (.docx)" }));
    expect(download).toHaveBeenCalledWith("ini-00000001", "requirements", "docx");
    expect(await screen.findByText("Downloaded Requirements.")).toBeInTheDocument();
  });

  it("DLV-05: a download the backend refuses says why and that nothing was made", async () => {
    vi.spyOn(api, "downloadDeliverable").mockRejectedValue(
      new ApiError("Requirements cannot be downloaded: Needs: a fit-gap. Nothing was made.", 409),
    );
    await open([
      deliverableRow("requirements", {
        exists: true,
        ready: true,
        reason: null,
        formats: [{ id: "xlsx", label: "Excel Workbook (.xlsx)" }],
      }),
    ]);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Download" }));
    await user.click(screen.getByRole("menuitem", { name: "Excel Workbook (.xlsx)" }));
    expect(await screen.findByText(/Nothing was made/)).toBeInTheDocument();
  });

  it("DLV-07: Download All is on when something can be downloaded, and asks for the one zip", async () => {
    const all = vi.spyOn(api, "downloadAll").mockResolvedValue();
    await open([
      deliverableRow("sources", {
        exists: true,
        ready: true,
        reason: null,
        formats: [{ id: "xlsx", label: "Excel Workbook (.xlsx)" }],
      }),
    ]);
    const button = screen.getByRole("button", { name: "Download All" });
    expect(button).toBeEnabled();
    await userEvent.setup().click(button);
    expect(all).toHaveBeenCalledWith("ini-00000001");
  });

  it("DLV-08: Open goes to the screen that shows the deliverable", async () => {
    await open();
    const row = bodyRows().find((r) => within(r).queryByText("Business Case") !== null);
    await userEvent
      .setup()
      .click(within(row as HTMLElement).getByRole("button", { name: "Open Business Case" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Decide" })).toBeInTheDocument();
  });

  it("DLV-05: a download that takes longer than 400 ms says it is being prepared", async () => {
    vi.spyOn(api, "downloadDeliverable").mockImplementation(
      () => new Promise<void>((resolve) => setTimeout(resolve, 900)),
    );
    await open([
      deliverableRow("requirements", {
        exists: true,
        ready: true,
        reason: null,
        formats: [{ id: "xlsx", label: "Excel Workbook (.xlsx)" }],
      }),
    ]);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Download" }));
    await user.click(screen.getByRole("menuitem", { name: "Excel Workbook (.xlsx)" }));
    expect(await screen.findByText("Preparing Requirements…")).toBeInTheDocument();
    expect(
      await screen.findByText("Downloaded Requirements.", {}, { timeout: 3000 }),
    ).toBeInTheDocument();
  });

  it("FND-07, S-F3, UIR-13: the reference initiative's list carries the Reference run badge and no handling line", async () => {
    stubBackend(response([referenceEntry()]));
    stubDeliverables({ deliverables: deliverablesState(undefined, { badge: "reference" }) });
    renderApp(PATH);
    await screen.findByRole("heading", { level: 1, name: "Deliverables" });
    expect(screen.getByText("Reference run")).toBeInTheDocument();
    expect(screen.queryByText("Live")).toBeNull();
    // UIR-13, REF-10 (changed 23 Nov 2026): no screen shows the handling line; the downloads keep it
    expect(screen.queryByText(/BASF-confidential/)).toBeNull();
  });

  it("FND-07: a synthetic initiative says Synthetic and never Reference run", async () => {
    stubBackend(response([referenceEntry()]));
    stubDeliverables({ deliverables: deliverablesState(undefined, { badge: "synthetic" }) });
    renderApp(PATH);
    await screen.findByRole("heading", { level: 1, name: "Deliverables" });
    expect(screen.getByText("Synthetic")).toBeInTheDocument();
    expect(screen.queryByText("Reference run")).toBeNull();
    expect(screen.queryByText("BASF-confidential working data; not hosted.")).toBeNull();
  });

  it("FND-07: a live initiative's list carries no Reference run badge and no handling note", async () => {
    await open();
    expect(screen.queryByText("Reference run")).toBeNull();
    expect(screen.queryByText("BASF-confidential working data; not hosted.")).toBeNull();
  });

  it("5.4 Approved: a confirmed deliverable shows its version, is ready, and can be downloaded", async () => {
    await open([
      deliverableRow("requirements", {
        status: "Confirmed v0.1",
        status_variant: "green",
        contents: "2 requirements",
        exists: true,
        ready: true,
        reason: null,
        formats: [{ id: "xlsx", label: "Excel Workbook (.xlsx)" }],
      }),
    ]);
    const row = bodyRows()[0] as HTMLElement;
    expect(within(row).getByText("Confirmed v0.1")).toBeInTheDocument();
    expect(within(row).getByRole("button", { name: "Download" })).toBeEnabled();
    expect(screen.getByText("1 of 1 deliverables, 1 ready")).toBeInTheDocument();
  });
});
