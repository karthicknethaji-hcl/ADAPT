// Home (spec 03): stories H1 to H6 and requirements HOM-01 to HOM-14, through the real routes with
// the backend stubbed. Test data is synthetic. H1 scenario 2, H4 and H5 need screens that later
// milestones build, so they reach a page that says which milestone builds it (change request D6).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import { expectNoAxeViolations } from "../../test/axe";
import { overviewState, stubDeliverables } from "../../test/deliverablesFixtures";
import { homeEntry, referenceEntry, response } from "../../test/fixtures";
import { frameState, stubFrame } from "../../test/frameFixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

const alpha = homeEntry({
  id: "ini-00000002",
  name: "Alpha",
  industry: "Insurance",
  open_items: null,
  has_map: false,
  phases: ["current", "todo", "todo", "todo", "todo"],
  next: "Generate the capability map",
  updated_at: "2026-11-20T10:00:00.000Z",
});
const bravo = homeEntry({
  id: "ini-00000003",
  name: "Bravo",
  industry: "Retail",
  open_items: 0,
  updated_at: "2026-11-21T09:00:00.000Z",
});

/** The initiatives list, not the attention panel's buttons of the same name. */
const cards = () => screen.getByRole("list", { name: "Initiatives" });
const tile = (label: string) => screen.getByText(label, { selector: "dt" }).nextElementSibling;

async function menuOf(name: string) {
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: `Actions for ${name}` }));
  return user;
}

describe("H1 First visit", () => {
  it("shows No Initiatives Yet and Create Your First Initiative, and no counts, filters or cards", async () => {
    stubBackend(response([]));
    renderApp();
    expect(await screen.findByRole("heading", { name: "No Initiatives Yet" })).toBeInTheDocument();
    expect(
      screen.getByText(/An initiative holds everything for one discovery exercise/),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Create Your First Initiative" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Initiatives", { selector: "dt" })).toBeNull();
    expect(screen.queryByText("Where They Are")).toBeNull();
    expect(screen.queryByLabelText("Search initiatives")).toBeNull();
    expect(screen.queryByRole("list", { name: "Initiatives" })).toBeNull();
  });

  it("H1 scenario 2: the button opens the New Initiative form", async () => {
    stubBackend(response([]));
    renderApp();
    await userEvent
      .setup()
      .click(await screen.findByRole("button", { name: "Create Your First Initiative" }));
    expect(screen.getByRole("heading", { level: 1, name: "New Initiative" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /Initiative Name/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate Capability Map" })).toBeDisabled();
  });

  it("HOM-01: the title, the line and a New Initiative button are there with and without initiatives", async () => {
    stubBackend(response([bravo]));
    renderApp();
    expect(
      await screen.findByRole("heading", { level: 1, name: "Initiatives" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Everything you are working on, in one place.")).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: "New Initiative" }));
    expect(screen.getByRole("heading", { level: 1, name: "New Initiative" })).toBeInTheDocument();
  });
});

describe("H2 See where everything stands", () => {
  it("HOM-03: it shows the three counts, and what a total is made from when some count is not recorded", async () => {
    stubBackend(response([referenceEntry(), alpha, bravo]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    expect(tile("Initiatives")).toHaveTextContent("3");
    // 49 + 0 are recorded; Alpha's is not, so the total says it is made from two of three.
    expect(tile("Open Items (from 2 of 3 initiatives)")).toHaveTextContent("49");
    expect(tile("Deliverables Generated")).toHaveTextContent("Not recorded");
  });

  it("HOM-03: Where They Are counts the initiatives currently in each phase and how many are in progress", async () => {
    stubBackend(response([referenceEntry(), alpha, bravo]));
    renderApp();
    const where = await screen.findByRole("list", { name: "Initiatives in each phase" });
    expect(
      within(where)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(["1 Frame", "2 Discover", "0 Design and Validate", "0 Decide", "0 Deliver"]);
    expect(screen.getByText("3 in progress")).toBeInTheDocument();
  });

  it("H2: an initiative with no recorded open items shows Not recorded, not 0; a recorded zero shows 0", async () => {
    stubBackend(response([alpha, bravo]));
    renderApp();
    const list = await screen.findByRole("list", { name: "Initiatives" });
    const shown = within(list)
      .getAllByText("Open Items", { selector: "dt" })
      .map((label) => label.nextElementSibling?.textContent);
    expect(shown).toHaveLength(2);
    // the recorded count comes first, then the computed one beside it (M5 R12)
    expect(shown).toContain("Not recorded, computed: Not recorded");
    expect(shown).toContain("0 recorded, computed: Not recorded");
  });

  it("HOM-06: a card shows Capabilities, Open Items and Deliverables, and a blank reads Not recorded, not None", async () => {
    stubBackend(response([alpha, referenceEntry()]));
    renderApp();
    const list = await screen.findByRole("list", { name: "Initiatives" });
    const reference = within(list).getByRole("button", { name: "SWIFT PTW" }).closest("article");
    const count = (label: string) =>
      within(reference as HTMLElement).getByText(label, { selector: "dt" }).nextElementSibling;
    expect(count("Capabilities")).toHaveTextContent("118");
    expect(count("Open Items")).toHaveTextContent("49");
    expect(count("Deliverables")).toHaveTextContent("Not recorded"); // nothing counts them until M8
    expect(screen.queryByText("None")).toBeNull();
  });

  it("HOM-03: Where They Are is one bar with a legend that says each count in words", async () => {
    stubBackend(response([referenceEntry(), bravo]));
    renderApp();
    const bar = await screen.findByRole("img", {
      name: "0 in Frame, 2 in Discover, 0 in Design and Validate, 0 in Decide, 0 in Deliver",
    });
    expect(bar).toBeInTheDocument();
    const legend = screen.getByRole("list", { name: "Initiatives in each phase" });
    expect(
      within(legend)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(["0 Frame", "2 Discover", "0 Design and Validate", "0 Decide", "0 Deliver"]);
  });

  it("HOM-04: with something waiting, the attention panel sits beside the counts, not under them", async () => {
    stubBackend(response([referenceEntry()]));
    renderApp();
    const panel = await screen.findByRole("region", { name: "Needs Your Attention" });
    const where = screen.getByRole("region", { name: "Where They Are" });
    // two columns of one row: each panel is in its own column, and the two columns share a parent
    const sideColumn = panel.parentElement;
    const mainColumn = where.parentElement;
    expect(sideColumn).not.toBe(mainColumn);
    expect(sideColumn?.parentElement).toBe(mainColumn?.parentElement);
    expect(sideColumn?.contains(where)).toBe(false);
  });

  it("HOM-04: with nothing waiting the counts take the whole width and no attention panel is drawn", async () => {
    stubBackend(response([bravo]));
    renderApp();
    await screen.findByRole("region", { name: "Where They Are" });
    expect(screen.queryByRole("region", { name: "Needs Your Attention" })).toBeNull();
  });

  it("HOM-05, FND-17: the search box shows its name as a placeholder and still has a real label", async () => {
    stubBackend(response([alpha]));
    renderApp();
    const box = await screen.findByRole("searchbox", { name: "Search initiatives" });
    expect(box).toHaveAttribute("placeholder", "Search initiatives");
    expect(screen.getByRole("combobox", { name: "Phase" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Sort by" })).toBeInTheDocument();
  });

  it("H2, HOM-04: an initiative waiting on the user is in Needs Your Attention with what is needed", async () => {
    stubBackend(response([referenceEntry(), bravo]));
    renderApp();
    const panel = await screen.findByRole("region", { name: "Needs Your Attention" });
    // the name says what is needed, so it differs from the card's button of the same initiative
    expect(
      within(panel).getByRole("button", { name: "Open SWIFT PTW: Confirm the baseline" }),
    ).toBeInTheDocument();
    expect(within(panel).queryByRole("button", { name: "SWIFT PTW" })).toBeNull();
    expect(within(cards()).getByRole("button", { name: "SWIFT PTW" })).toBeInTheDocument();
    expect(within(panel).getByText("Confirm the baseline")).toBeInTheDocument();
    expect(within(panel).queryByText("Bravo")).toBeNull();
  });

  it("HOM-04: with nothing waiting the panel is hidden, not shown empty", async () => {
    stubBackend(response([bravo]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    expect(screen.queryByRole("region", { name: "Needs Your Attention" })).toBeNull();
  });
});

describe("H3 Find an initiative", () => {
  it("filtering to Discover shows only the initiatives currently in Discover", async () => {
    stubBackend(response([referenceEntry(), alpha, bravo]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    await userEvent.setup().selectOptions(screen.getByLabelText("Phase"), "Discover");
    const names = within(cards()).getAllByRole("button", { name: /^(SWIFT PTW|Alpha|Bravo)$/ });
    expect(names.map((button) => button.textContent).sort()).toEqual(["Bravo", "SWIFT PTW"]);
  });

  it("HOM-05: search matches the name or the industry", async () => {
    stubBackend(response([referenceEntry(), alpha, bravo]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = userEvent.setup();
    await user.type(screen.getByLabelText("Search initiatives"), "insur");
    expect(within(cards()).getByRole("button", { name: "Alpha" })).toBeInTheDocument();
    expect(within(cards()).queryByRole("button", { name: "Bravo" })).toBeNull();
  });

  it("HOM-08: a search that matches nothing says so and one button clears both the search and the filter", async () => {
    stubBackend(response([alpha, bravo]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = userEvent.setup();
    await user.selectOptions(screen.getByLabelText("Phase"), "Decide");
    await user.type(screen.getByLabelText("Search initiatives"), "zzz");
    expect(
      screen.getByText("No initiatives match. Clear the search or the phase filter."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Initiatives" })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Clear Search and Filter" }));
    expect(screen.getByLabelText("Search initiatives")).toHaveValue("");
    expect(screen.getByLabelText("Phase")).toHaveValue("all");
    expect(within(cards()).getByRole("button", { name: "Alpha" })).toBeInTheDocument();
  });

  it("sorting by Name puts the initiatives A to Z; the default is Recently Updated", async () => {
    stubBackend(response([bravo, alpha]));
    renderApp();
    const order = () =>
      within(cards())
        .getAllByRole("button", { name: /^(Alpha|Bravo)$/ })
        .map((b) => b.textContent);
    await screen.findByRole("list", { name: "Initiatives" });
    expect(order()).toEqual(["Bravo", "Alpha"]); // Bravo was updated later
    await userEvent.setup().selectOptions(screen.getByLabelText("Sort by"), "Name");
    expect(order()).toEqual(["Alpha", "Bravo"]);
  });

  it("HOM-07, FND-17: a row's menu opens on the page, not inside the table, so the table does not clip or scroll it", async () => {
    stubBackend(response([referenceEntry()]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "List" }));
    const table = screen.getByRole("table", { name: "Initiatives" });
    await user.click(within(table).getByRole("button", { name: "Actions for SWIFT PTW" }));
    const menu = screen.getByRole("menu", { name: "Actions for SWIFT PTW" });
    expect(within(table).queryByRole("menu")).toBeNull();
    expect(menu.parentElement?.parentElement).toBe(document.body);
    // both items and the reason they are unavailable are there to read
    expect(
      screen.getAllByText("The reference initiative cannot be renamed or deleted."),
    ).toHaveLength(2);
  });

  it("UIR-13, REF-10: the List view of the reference initiative carries no handling line either", async () => {
    stubBackend(response([referenceEntry(), alpha]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    await userEvent.setup().click(screen.getByRole("button", { name: "List" }));
    const table = screen.getByRole("table", { name: "Initiatives" });
    expect(within(table).getByRole("rowheader", { name: /SWIFT PTW/ })).toBeInTheDocument();
    expect(screen.queryByText(/BASF-confidential/)).toBeNull();
  });

  it("HOM-07: List shows the same initiatives as rows with the five columns and the actions", async () => {
    stubBackend(response([referenceEntry(), alpha]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = userEvent.setup();
    expect(screen.getByRole("button", { name: "Cards" })).toHaveAttribute("aria-pressed", "true");
    await user.click(screen.getByRole("button", { name: "List" }));
    expect(screen.getByRole("button", { name: "List" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Cards" })).toHaveAttribute("aria-pressed", "false");
    const table = screen.getByRole("table", { name: "Initiatives" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => h.textContent),
    ).toEqual(["Name", "Industry", "Progress", "Updated", "Open Items", "Actions"]);
    expect(within(table).getByRole("rowheader", { name: /SWIFT PTW/ })).toBeInTheDocument();
    expect(within(table).getByText("Manufacturing")).toBeInTheDocument();
    expect(within(table).getByText("49 recorded, computed: Not recorded")).toBeInTheDocument();
    expect(within(table).getByText("Phase 2 of 5, Discover")).toBeInTheDocument();
    expect(within(table).getAllByText("Not recorded").length).toBeGreaterThan(0); // Alpha's open items
    expect(within(table).getByRole("button", { name: "Actions for Alpha" })).toBeInTheDocument();
  });
});

describe("H4 Open an initiative", () => {
  it("H4: one with no stored map opens the New Initiative form with what was entered", async () => {
    stubBackend(response([alpha, bravo]));
    stubFrame(frameState({ name: "Alpha", industry: "Insurance" }));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    await userEvent.setup().click(within(cards()).getByRole("button", { name: "Alpha" }));
    expect(await screen.findByRole("heading", { level: 1, name: "New Initiative" })).toBeVisible();
    expect(screen.getByRole("heading", { level: 2, name: "Frame" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /Initiative Name/ })).toHaveValue("Alpha");
    expect(screen.getByRole("combobox", { name: /Industry/ })).toHaveValue("Insurance");
    expect(screen.getByRole("textbox", { name: /What the Exercise Is About/ })).toHaveValue(
      "Understand how loans are requested.",
    );
  });

  it("one with a stored map opens Overview", async () => {
    stubBackend(response([alpha, bravo]));
    stubDeliverables({ overview: overviewState({ name: "Bravo" }) });
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    await userEvent.setup().click(within(cards()).getByRole("button", { name: "Bravo" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Bravo" })).toBeInTheDocument();
  });

  it("an initiative listed in Needs Your Attention opens from there too", async () => {
    stubBackend(response([referenceEntry()]));
    stubDeliverables({ overview: overviewState({ name: "SWIFT PTW" }) });
    renderApp();
    const panel = await screen.findByRole("region", { name: "Needs Your Attention" });
    await userEvent
      .setup()
      .click(within(panel).getByRole("button", { name: "Open SWIFT PTW: Confirm the baseline" }));
    expect(await screen.findByRole("heading", { level: 1, name: "SWIFT PTW" })).toBeInTheDocument();
  });
});

describe("H5 Rename and delete", () => {
  it("HOM-10: Rename saves the new name, the card shows it and 'Updated just now', and a toast says so", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-11-21T12:00:00.000Z"));
    const spies = stubBackend(response([alpha, bravo]));
    spies.renameInitiative.mockResolvedValue({
      ...alpha,
      name: "Alpha two",
      updated_at: "2026-11-21T12:00:00.000Z",
    });
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("Alpha");
    await user.click(screen.getByRole("menuitem", { name: "Rename" }));
    const box = screen.getByRole("textbox", { name: "Rename Initiative" });
    expect(box).toHaveValue("Alpha");
    expect(box).toHaveFocus();
    await user.clear(box);
    await user.type(box, "Alpha two");
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(spies.renameInitiative).toHaveBeenCalledWith("ini-00000002", "Alpha two");
    const card = await screen.findByRole("button", { name: "Alpha two" });
    expect(card).toHaveFocus(); // focus goes back to the initiative, not to nothing
    expect(within(cards()).getByText("Updated just now")).toBeInTheDocument();
    expect(screen.getByText("Initiative renamed.")).toBeInTheDocument();
  });

  it("HOM-10: saving an empty name is refused with a message, the name is unchanged and nothing is sent", async () => {
    const spies = stubBackend(response([alpha]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("Alpha");
    await user.click(screen.getByRole("menuitem", { name: "Rename" }));
    await user.clear(screen.getByRole("textbox", { name: "Rename Initiative" }));
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(
      screen.getByText("Enter a name for the initiative. The name was not changed."),
    ).toBeInTheDocument();
    expect(spies.renameInitiative).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(within(cards()).getByRole("button", { name: "Alpha" })).toBeInTheDocument();
  });

  it("HOM-10: a name the backend refuses is shown in the backend's own words and the form stays open", async () => {
    const spies = stubBackend(response([alpha]));
    spies.renameInitiative.mockRejectedValue(
      new ApiError("The backend refused the request (HTTP 422). The name is too long.", 422),
    );
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("Alpha");
    await user.click(screen.getByRole("menuitem", { name: "Rename" }));
    await user.type(screen.getByRole("textbox", { name: "Rename Initiative" }), " more");
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText(/The name is too long/)).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Rename Initiative" })).toBeInTheDocument();
  });

  it("HOM-10, HOM-14: Escape cancels the rename and focus returns to the initiative", async () => {
    stubBackend(response([alpha]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("Alpha");
    await user.click(screen.getByRole("menuitem", { name: "Rename" }));
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("textbox", { name: "Rename Initiative" })).toBeNull();
    expect(screen.getByRole("button", { name: "Alpha" })).toHaveFocus();
  });

  it("HOM-11: Delete asks first, naming the initiative and saying it cannot be undone; Cancel changes nothing", async () => {
    const spies = stubBackend(response([alpha, bravo]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("Alpha");
    await user.click(screen.getByRole("menuitem", { name: "Delete" }));
    const dialog = screen.getByRole("alertdialog", { name: "Delete “Alpha”?" });
    expect(
      within(dialog).getByText(
        "This removes its capability map, documents, findings and deliverables.",
      ),
    ).toBeInTheDocument();
    expect(within(dialog).getByText("This cannot be undone.")).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(spies.deleteInitiative).not.toHaveBeenCalled();
    expect(within(cards()).getByRole("button", { name: "Alpha" })).toBeInTheDocument();
  });

  it("HOM-11: confirming Delete removes the initiative and a toast says so", async () => {
    const spies = stubBackend(response([alpha, bravo]));
    spies.deleteInitiative.mockResolvedValue({ deleted: true, leftover: null });
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("Alpha");
    await user.click(screen.getByRole("menuitem", { name: "Delete" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Delete" }),
    );
    expect(spies.deleteInitiative).toHaveBeenCalledWith("ini-00000002");
    await screen.findByText("Initiative deleted.");
    expect(within(cards()).queryByRole("button", { name: "Alpha" })).toBeNull();
    expect(within(cards()).getByRole("button", { name: "Bravo" })).toBeInTheDocument();
  });

  it("HOM-14, FND-17: after a delete, focus is on the page title, not lost to the page body", async () => {
    const spies = stubBackend(response([alpha, bravo]));
    spies.deleteInitiative.mockResolvedValue({ deleted: true, leftover: null });
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("Alpha");
    await user.click(screen.getByRole("menuitem", { name: "Delete" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Delete" }),
    );
    await screen.findByText("Initiative deleted.");
    await waitFor(() =>
      expect(screen.getByRole("heading", { level: 1, name: "Initiatives" })).toHaveFocus(),
    );
  });

  it("HOM-11: when some files could not be removed yet the toast says they go at the next start", async () => {
    const spies = stubBackend(response([alpha]));
    spies.deleteInitiative.mockResolvedValue({ deleted: true, leftover: "staging/removed-x" });
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("Alpha");
    await user.click(screen.getByRole("menuitem", { name: "Delete" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Delete" }),
    );
    expect(await screen.findByText(/will be removed when the app next starts/)).toBeInTheDocument();
  });

  it("HOM-11: a delete that fails says what happened and leaves the initiative listed", async () => {
    const spies = stubBackend(response([alpha]));
    spies.deleteInitiative.mockRejectedValue(
      new ApiError("The backend refused the request (HTTP 503). Nothing was removed.", 503),
    );
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("Alpha");
    await user.click(screen.getByRole("menuitem", { name: "Delete" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Delete" }),
    );
    expect(await screen.findByText(/Nothing was removed/)).toBeInTheDocument();
    expect(within(cards()).getByRole("button", { name: "Alpha" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByText(/Nothing was removed/)).toBeNull();
    // the button that was pressed is gone, so focus is on the page title, not lost to the body
    expect(screen.getByRole("heading", { level: 1, name: "Initiatives" })).toHaveFocus();
  });
});

describe("HOM-14 Focus never falls to the page body", () => {
  it("Retry after a failed load hands focus to the page title", async () => {
    const answers = [
      () => Promise.reject(new ApiError("The backend could not be reached.", null)),
      () => Promise.resolve(response([alpha])),
    ];
    stubBackend(() => (answers.shift() ?? answers[0] ?? (() => Promise.resolve(response([]))))());
    renderApp();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Retry" }));
    expect(screen.getByRole("heading", { level: 1, name: "Initiatives" })).toHaveFocus();
    await screen.findByRole("list", { name: "Initiatives" });
    expect(screen.getByRole("heading", { level: 1, name: "Initiatives" })).toHaveFocus();
  });

  it("Clear Search and Filter puts the cursor back in the search box", async () => {
    stubBackend(response([alpha, bravo]));
    renderApp();
    const user = userEvent.setup();
    await screen.findByRole("list", { name: "Initiatives" });
    await user.type(screen.getByRole("searchbox", { name: "Search initiatives" }), "zzz-no-match");
    await user.click(await screen.findByRole("button", { name: "Clear Search and Filter" }));
    expect(screen.getByRole("searchbox", { name: "Search initiatives" })).toHaveFocus();
    expect(screen.getByRole("searchbox", { name: "Search initiatives" })).toHaveValue("");
    expect(within(cards()).getByRole("button", { name: "Alpha" })).toBeInTheDocument();
  });

  it("the whole of Home can be used from the keyboard: filters, the view switch, a card's menu, the delete dialog", async () => {
    stubBackend(response([alpha, bravo]));
    renderApp();
    const user = userEvent.setup();
    await screen.findByRole("list", { name: "Initiatives" });

    // search and filter, in tab order
    const search = screen.getByRole("searchbox", { name: "Search initiatives" });
    search.focus();
    await user.keyboard("alp");
    expect(within(cards()).queryByRole("button", { name: "Bravo" })).toBeNull();
    await user.tab();
    expect(screen.getByRole("combobox", { name: "Phase" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("combobox", { name: "Sort by" })).toHaveFocus();

    // the view switch announces which view is on
    await user.tab();
    expect(screen.getByRole("button", { name: "Cards" })).toHaveFocus();
    await user.tab();
    const list = screen.getByRole("button", { name: "List" });
    expect(list).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(list).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Cards" })).toHaveAttribute("aria-pressed", "false");
    await user.keyboard("{Shift>}{Tab}{/Shift}{Enter}");
    expect(screen.getByRole("button", { name: "Cards" })).toHaveAttribute("aria-pressed", "true");

    // a card's menu with the arrow keys, then the delete dialog: it traps focus and gives it back
    const actions = screen.getByRole("button", { name: "Actions for Alpha" });
    actions.focus();
    await user.keyboard("{Enter}");
    const remove = screen.getByRole("menuitem", { name: "Delete" });
    for (let presses = 0; presses < 3 && document.activeElement !== remove; presses += 1) {
      await user.keyboard("{ArrowDown}");
    }
    expect(remove).toHaveFocus();
    await user.keyboard("{Enter}");
    const dialog = screen.getByRole("alertdialog");
    expect(within(dialog).getByRole("button", { name: "Cancel" })).toHaveFocus();
    await user.tab();
    await user.tab();
    expect(dialog).toContainElement(document.activeElement as HTMLElement); // Tab stays inside
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(actions).toHaveFocus();
  });
});

describe("H6 Reference initiative", () => {
  it("HOM-06, HOM-12, UIR-13: it shows the Reference run badge and the values derived from its data, and no handling line", async () => {
    stubBackend(response([referenceEntry(), bravo]));
    renderApp();
    const list = await screen.findByRole("list", { name: "Initiatives" });
    const article = within(list).getByRole("button", { name: "SWIFT PTW" }).closest("article");
    expect(article).not.toBeNull();
    const card = within(article as HTMLElement);
    expect(card.getByText("Reference run")).toBeInTheDocument();
    // UIR-13, REF-10 (changed 23 Nov 2026): the handling line is not shown on the card
    expect(card.queryByText(/BASF-confidential/)).toBeNull();
    expect(card.getByText("Manufacturing")).toBeInTheDocument();
    expect(card.getByText("Phase 2 of 5, Discover")).toBeInTheDocument();
    expect(card.getByText("Open Items", { selector: "dt" }).nextElementSibling).toHaveTextContent(
      "49",
    );
    expect(card.getByText("Next:").parentElement).toHaveTextContent("Next: Confirm the baseline");
    const strip = card.getByRole("list", { name: "Progress by phase for SWIFT PTW" });
    const states = within(strip)
      .getAllByRole("listitem")
      .map((item) => item.textContent);
    expect(states[0]).toBe("Frame: Supplied (imported), not confirmed");
    expect(states[1]).toBe("Discover: Current");
  });

  it("HOM-12: Rename and Delete are disabled with the reason, and choosing one does nothing", async () => {
    const spies = stubBackend(response([referenceEntry()]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("SWIFT PTW");
    const rename = screen.getByRole("menuitem", { name: /Rename/ });
    const remove = screen.getByRole("menuitem", { name: /Delete/ });
    expect(rename).toHaveAttribute("aria-disabled", "true");
    expect(remove).toHaveAttribute("aria-disabled", "true");
    expect(
      screen.getAllByText("The reference initiative cannot be renamed or deleted."),
    ).toHaveLength(2);
    await user.click(rename);
    expect(screen.queryByRole("textbox", { name: "Rename Initiative" })).toBeNull();
    expect(spies.renameInitiative).not.toHaveBeenCalled();
    expect(spies.deleteInitiative).not.toHaveBeenCalled();
  });

  it("H6: opening it shows the Reference run badge on the screen, no handling line, and names it in the rail", async () => {
    stubBackend(response([referenceEntry()]));
    stubDeliverables({ overview: overviewState({ name: "SWIFT PTW", badge: "reference" }) });
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    await userEvent.setup().click(within(cards()).getByRole("button", { name: "SWIFT PTW" }));
    expect(await screen.findByRole("heading", { level: 1, name: "SWIFT PTW" })).toBeInTheDocument();
    expect(screen.getAllByText("Reference run").length).toBeGreaterThan(0);
    expect(screen.queryByText(/BASF-confidential/)).toBeNull(); // UIR-13
    // UIR-07: the rail has no caption; the initiative is in the navigation's name
    expect(screen.getByRole("navigation", { name: "Main, SWIFT PTW" })).not.toHaveTextContent(
      "Initiative:",
    );
    expect(
      within(screen.getByRole("navigation", { name: "Breadcrumb" })).getByText("SWIFT PTW"),
    ).toBeInTheDocument();
  });

  it("R2: a reference initiative that was not fully loaded says so on its card and lists the difference", async () => {
    stubBackend(
      response([
        referenceEntry({
          load: { state: "incomplete", problems: ["evidence_units: expected 336, found 335"] },
        }),
      ]),
    );
    renderApp();
    expect(await screen.findByText("Could not be fully loaded")).toBeInTheDocument();
    expect(screen.getByText("evidence_units: expected 336, found 335")).toBeInTheDocument();
  });

  it("a synthetic initiative shows the Synthetic badge, never Reference run, and can be renamed", async () => {
    stubBackend(response([homeEntry({ name: "Made up", badge: "synthetic" })]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    expect(screen.getByText("Synthetic")).toBeInTheDocument();
    expect(screen.queryByText("Reference run")).toBeNull();
    await menuOf("Made up");
    expect(screen.getByRole("menuitem", { name: "Rename" })).not.toHaveAttribute("aria-disabled");
  });
});

describe("HOM-14, FND-17: accessibility", () => {
  it("the Cards view passes axe as a whole page", async () => {
    stubBackend(response([referenceEntry(), alpha, bravo]));
    const { container } = renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("the List view passes axe as a whole page", async () => {
    stubBackend(response([referenceEntry(), alpha, bravo]));
    const { container } = renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    await userEvent.setup().click(screen.getByRole("button", { name: "List" }));
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("the empty state passes axe as a whole page", async () => {
    stubBackend(response([]));
    const { container } = renderApp();
    await screen.findByRole("heading", { name: "No Initiatives Yet" });
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("the rename form passes axe, and every control has a visible label", async () => {
    stubBackend(response([alpha]));
    const { container } = renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const user = await menuOf("Alpha");
    await user.click(screen.getByRole("menuitem", { name: "Rename" }));
    expect(screen.getByLabelText("Rename Initiative")).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("the page has one level-one heading", async () => {
    stubBackend(response([referenceEntry(), bravo]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  });
});

describe("R12: the recorded and the computed open items", () => {
  const openItemsOf = (card: HTMLElement) =>
    within(card).getByText("Open Items", { selector: "dt" }).nextElementSibling;
  // the tile comes before the cards, and a card has its own Open Items label
  const openTile = () =>
    screen.getAllByText("Open Items", { selector: "dt" })[0]?.nextElementSibling ?? null;
  const cardOf = (name: string) =>
    within(screen.getByRole("list", { name: "Initiatives" }))
      .getByRole("button", { name })
      .closest("article") as HTMLElement;

  it("HOM-06, R12: the reference card keeps 49 recorded and shows the computed count beside it", async () => {
    stubBackend(response([referenceEntry({ computed_open_items: 3 })]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    const shown = openItemsOf(cardOf("SWIFT PTW"));
    expect(shown).toHaveTextContent("49");
    expect(shown?.textContent).toBe("49 recorded, 3 computed");
  });

  it("R12: a computed zero reads None, never 0, and an unknown computed count reads Not recorded", async () => {
    stubBackend(
      response([
        referenceEntry({ computed_open_items: 0 }),
        homeEntry({ id: "ini-00000009", name: "Delta", open_items: 2, computed_open_items: null }),
      ]),
    );
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    expect(openItemsOf(cardOf("SWIFT PTW"))?.textContent).toBe("49 recorded, computed: None");
    expect(openItemsOf(cardOf("Delta"))?.textContent).toBe("2 recorded, computed: Not recorded");
  });

  it("R12: the summary tile shows the recorded sum and says what is computed beneath it", async () => {
    stubBackend(
      response([
        referenceEntry({ computed_open_items: 3 }),
        homeEntry({ id: "ini-00000009", name: "Delta", open_items: 2, computed_open_items: 4 }),
      ]),
    );
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    expect(openTile()).toHaveTextContent("51");
    expect(openTile()?.textContent).toBe("51plus 7 computed");
  });

  it("R12: the tile says what its computed total is made from, and Not recorded when none is computed", async () => {
    stubBackend(response([referenceEntry({ computed_open_items: 3 }), alpha]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    expect(tile("Open Items (from 1 of 2 initiatives)")?.textContent).toBe(
      "49plus 3 computed (from 1 of 2 initiatives)",
    );
  });

  it("R12, FND-06: with no computed count anywhere the tile says Not recorded, not 0", async () => {
    stubBackend(response([referenceEntry(), bravo]));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    expect(openTile()?.textContent).toBe("49computed: Not recorded");
  });
});

describe("H6, R12: the List view words the open items as the card does", () => {
  const listCell = (name: string) =>
    within(screen.getByRole("table", { name: "Initiatives" }))
      .getByRole("rowheader", { name: new RegExp(name) })
      .closest("tr")
      ?.querySelectorAll("td")[3]?.textContent;

  async function openList(entries: ReturnType<typeof homeEntry>[]) {
    stubBackend(response(entries));
    renderApp();
    await screen.findByRole("list", { name: "Initiatives" });
    await userEvent.setup().click(screen.getByRole("button", { name: "List" }));
  }

  it("H6, R12: the recorded count is labelled as recorded and the computed count is beside it", async () => {
    await openList([referenceEntry({ computed_open_items: 3 })]);
    expect(listCell("SWIFT PTW")).toBe("49 recorded, 3 computed");
  });

  it("H6, R12, FND-06: a computed zero reads None, an unknown computed count reads Not recorded, never 0", async () => {
    await openList([
      referenceEntry({ computed_open_items: 0 }),
      homeEntry({ id: "ini-00000009", name: "Delta", open_items: 2, computed_open_items: null }),
    ]);
    expect(listCell("SWIFT PTW")).toBe("49 recorded, computed: None");
    expect(listCell("Delta")).toBe("2 recorded, computed: Not recorded");
  });

  it("H6, FND-06: nothing recorded and nothing computed reads Not recorded", async () => {
    await openList([
      homeEntry({ id: "ini-00000009", name: "Delta", open_items: null, computed_open_items: null }),
    ]);
    expect(listCell("Delta")).toBe("Not recorded");
  });

  it("H6, R12: a computed count with no recorded one is still shown beside Not recorded", async () => {
    await openList([
      homeEntry({ id: "ini-00000009", name: "Delta", open_items: null, computed_open_items: 4 }),
    ]);
    expect(listCell("Delta")).toBe("Not recorded, 4 computed");
  });
});
