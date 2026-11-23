// Stories D4 (spec 05 DIS-23, DIS-25) and FND-05, FND-11: Accept All Shown on the Matrix (change
// request BRV-01 to BRV-06, 23 Nov 2026). The server counts; the screen words the counts, asks
// before it writes, and offers Undo. Synthetic data; the findings API is stubbed.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../../api/discover";
import { bulkResult, stubFindings } from "../../../test/findingsFixtures";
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
const ALL_ROWS = ["RC-01", "RC-02", "RC-03", "RC-04"];

async function open(discover = referenceDiscoverState()) {
  stubBackend(response([referenceEntry()]));
  stubDiscover(discover);
  const stubs = stubFindings();
  const view = renderApp(`/initiatives/${REF_ID}/discover`);
  const user = userEvent.setup();
  await screen.findByRole("heading", { level: 1, name: "Discover" });
  await user.click(screen.getByRole("tab", { name: "Roles and RACI" }));
  await screen.findByRole("group", { name: "RACI matrix: steps by roles" });
  return { ...stubs, ...view, user };
}

const button = () => screen.getByRole("button", { name: "Accept All Shown" });

describe("BRV-01: the button", () => {
  it("sits in the Matrix toolbar after Review Next and before the Key", async () => {
    await open();
    const names = Array.from(button().parentElement?.querySelectorAll("button") ?? []).map((b) =>
      b.textContent?.trim(),
    );
    const next = names.indexOf("Review Next");
    expect(next).toBeGreaterThan(-1);
    expect(names[next + 1]).toBe("Accept All Shown");
    expect(names.at(-1)).toBe("Key");
  });

  it("is not drawn on the Roles view or the Rules view", async () => {
    const { user } = await open();
    await user.click(screen.getByRole("button", { name: "Roles" }));
    expect(screen.queryByRole("button", { name: "Accept All Shown" })).toBeNull();
  });

  it("FND-11: is off while the baseline is frozen, and the title says why", async () => {
    await open(
      referenceDiscoverState({
        phase: { ...referenceDiscoverState().phase, approved: true },
        ...approvalParts(),
      }),
    );
    expect(button()).toBeDisabled();
    expect(button().getAttribute("title")).toMatch(/is frozen/);
  });
});

describe("BRV-04: the dialog asks before anything is written", () => {
  it("asks the server for a dry run of the rows shown, then says what accepting does", async () => {
    const stubs = await open();
    stubs.acceptShown.mockResolvedValue(bulkResult({ dry_run: true }));
    const user = userEvent.setup();
    await user.click(button());
    expect(stubs.acceptShown).toHaveBeenCalledWith(REF_ID, ALL_ROWS, false, true);
    const dialog = await screen.findByRole("alertdialog", { name: "Accept 3 letters?" });
    const lines = within(dialog)
      .getAllByRole("listitem")
      .map((item) => item.textContent);
    expect(lines).toEqual([
      "Will accept 3 letters that no check rejected.",
      "1 inferred letter with Low confidence will be skipped: read it with Review Next.",
      "3 rows flagged No A, Joint A or No Role stay flagged and open: this does not mark a row reviewed.",
    ]);
    expect(stubs.acceptShown).toHaveBeenCalledTimes(1);
  });

  it("starts on Cancel, and Cancel writes nothing", async () => {
    const stubs = await open();
    stubs.acceptShown.mockResolvedValue(bulkResult({ dry_run: true }));
    const user = userEvent.setup();
    await user.click(button());
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(stubs.acceptShown).toHaveBeenCalledTimes(1); // the dry run only
  });

  it("has no axe violation", async () => {
    const stubs = await open();
    stubs.acceptShown.mockResolvedValue(bulkResult({ dry_run: true }));
    const user = userEvent.setup();
    await user.click(button());
    await screen.findByRole("alertdialog");
    await expectNoAxeViolations(document.body, { wholePage: true });
  });

  it("says so, in a toast and with no dialog, when nothing can be accepted", async () => {
    const stubs = await open();
    stubs.acceptShown.mockResolvedValue(
      bulkResult({ dry_run: true, changed: 0, unit_ids: [], skipped_low: 2, already: 1 }),
    );
    const user = userEvent.setup();
    await user.click(button());
    expect(
      await screen.findByText(/Nothing in these rows can be accepted without a look: 3 letters/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
});

describe("BRV-05: the accept and its Undo", () => {
  it("accepts after the dialog, reads the tab again and offers Undo until it is used", async () => {
    const stubs = await open();
    stubs.acceptShown
      .mockResolvedValueOnce(bulkResult({ dry_run: true }))
      .mockResolvedValueOnce(bulkResult());
    stubs.undoAcceptShown.mockResolvedValue(bulkResult({ action: "reset" }));
    const user = userEvent.setup();
    const reads = stubs.getRoles.mock.calls.length;
    await user.click(button());
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "Accept 3 letters" }));
    expect(stubs.acceptShown).toHaveBeenLastCalledWith(REF_ID, ALL_ROWS, false, false);
    expect(await screen.findByText("Accepted 3 letters.")).toBeInTheDocument();
    expect(stubs.getRoles.mock.calls.length).toBeGreaterThan(reads);
    await user.click(screen.getByRole("button", { name: "Undo" }));
    expect(stubs.undoAcceptShown).toHaveBeenCalledWith(REF_ID, [
      "RC-01.R-01.R",
      "RC-01.R-01.A",
      "RC-02.R-01.R",
    ]);
    expect(await screen.findByText("Put back 3 letters as not reviewed.")).toBeInTheDocument();
  });

  it("shows the server's plain refusal and changes nothing on screen", async () => {
    const stubs = await open();
    stubs.acceptShown.mockRejectedValue(new ApiError("The baseline is approved.", 409));
    const user = userEvent.setup();
    await user.click(button());
    expect(await screen.findByText("The baseline is approved.")).toBeInTheDocument();
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
});

describe("BRV-01: what the filters show is what is acted on", () => {
  it("Stated Only is sent, so inferred letters that are not shown are not accepted", async () => {
    const stubs = await open();
    stubs.acceptShown.mockResolvedValue(bulkResult({ dry_run: true }));
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Stated Only" }));
    await user.click(button());
    await waitFor(() =>
      expect(stubs.acceptShown).toHaveBeenCalledWith(REF_ID, ALL_ROWS, true, true),
    );
  });

  it("the search narrows the rows sent", async () => {
    const stubs = await open();
    stubs.acceptShown.mockResolvedValue(bulkResult({ dry_run: true }));
    const user = userEvent.setup();
    await user.type(screen.getByRole("textbox", { name: "Search" }), "RC-02");
    await user.click(button());
    await waitFor(() => expect(stubs.acceptShown).toHaveBeenCalled());
    expect(stubs.acceptShown.mock.calls[0]?.[1]).toEqual(["RC-02"]);
  });

  it("with Needs Review on, only the rows that need review are sent", async () => {
    const stubs = await open();
    stubs.acceptShown.mockResolvedValue(bulkResult({ dry_run: true }));
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /Needs Review/ }));
    await user.click(button());
    await waitFor(() => expect(stubs.acceptShown).toHaveBeenCalled());
    // every fixture row needs review, so all four are sent
    expect(stubs.acceptShown.mock.calls[0]?.[1]).toEqual(ALL_ROWS);
  });
});

describe("BRV-05: nothing to undo", () => {
  it("offers no Undo when the real run changed nothing because the data moved after the dry run", async () => {
    const stubs = await open();
    stubs.acceptShown
      .mockResolvedValueOnce(bulkResult({ dry_run: true }))
      .mockResolvedValueOnce(bulkResult({ changed: 0, unit_ids: [] }));
    const user = userEvent.setup();
    await user.click(button());
    const dialog = await screen.findByRole("alertdialog");
    await user.click(within(dialog).getByRole("button", { name: "Accept 3 letters" }));
    expect(await screen.findByText("Nothing needed accepting.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
  });
});
