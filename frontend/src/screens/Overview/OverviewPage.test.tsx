// The Overview (spec 07 OVW-01 to OVW-06; story O1). The state is the backend's; these tests check what
// the screen makes of it: the next action, the pipeline in words, a blank as "Not recorded", a decision
// that leads to where it is made, and a time on every activity line. Synthetic data only.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { overviewState, stubDeliverables } from "../../test/deliverablesFixtures";
import { referenceEntry, response } from "../../test/fixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const PATH = "/initiatives/ini-00000001/overview";

async function open(overrides = {}) {
  stubBackend(response([referenceEntry()]));
  stubDeliverables({ overview: overviewState({ name: "SWIFT PTW", ...overrides }) });
  const view = renderApp(PATH);
  await screen.findByRole("heading", { level: 1, name: "SWIFT PTW" });
  return view;
}

describe("O1: the Overview", () => {
  it("OVW-01, OVW-02: names the initiative and gives one next action with one button", async () => {
    await open();
    expect(
      screen.getByText("Everything for this discovery initiative lives here."),
    ).toBeInTheDocument();
    const card = screen.getByRole("region", { name: "Confirm the baseline" });
    expect(within(card).getByRole("button", { name: "Open the Map" })).toBeInTheDocument();
  });

  it("OVW-03: the Pipeline lists the five phases in order, each with its state in words", async () => {
    await open();
    const list = screen.getByRole("list", { name: "Pipeline of this initiative" });
    const tiles = within(list).getAllByRole("listitem");
    const expected = [
      ["Frame", "Map to Confirm"],
      ["Discover", "Waits for Frame"],
      ["Design and Validate", "Waits for Discover"],
      ["Decide", "Upcoming"],
      ["Deliver", "Upcoming"],
    ];
    expect(tiles).toHaveLength(5);
    tiles.forEach((tile, index) => {
      expect(tile).toHaveTextContent(expected[index]?.[0] ?? "");
      expect(tile).toHaveTextContent(expected[index]?.[1] ?? "");
      expect(within(tile).getByRole("button")).toBeInTheDocument();
    });
  });

  it("OVW-04: a count that was not produced reads Not recorded, never zero", async () => {
    await open();
    const panel = screen.getByRole("region", { name: "In This Initiative" });
    expect(within(panel).getByText("Process Steps").nextElementSibling).toHaveTextContent(
      "Not recorded",
    );
    expect(within(panel).getByText("Open Items").nextElementSibling).toHaveTextContent(
      "Not recorded",
    );
    expect(within(panel).queryByText("0")).toBeNull();
  });

  it("OVW-05: a decision waiting is a button that goes to where it is made", async () => {
    await open();
    const panel = screen.getByRole("region", { name: "Needs Your Decision" });
    expect(within(panel).getByRole("button", { name: "Confirm the baseline" })).toBeInTheDocument();
  });

  it("OVW-05: with none waiting the same box says so and is not a button", async () => {
    await open({ decisions: [] });
    const panel = screen.getByRole("region", { name: "Needs Your Decision" });
    expect(within(panel).getByText("Nothing needs you right now")).toBeInTheDocument();
    expect(within(panel).queryByRole("button")).toBeNull();
  });

  it("a check that did not run is said in words, not shown as nothing waiting", async () => {
    await open({
      decisions: [],
      not_evaluated: ["Role conflicts are not evaluated for this initiative."],
    });
    const panel = screen.getByRole("region", { name: "Needs Your Decision" });
    expect(
      within(panel).getByText("Role conflicts are not evaluated for this initiative."),
    ).toBeInTheDocument();
  });

  it("OVW-06: every activity line has a time; with none the panel says so", async () => {
    const first = await open();
    const panel = screen.getByRole("region", { name: "Recent Activity" });
    expect(within(panel).getByText("22 Nov 2026, 14:05 UTC")).toBeInTheDocument();
    first.unmount();
    vi.restoreAllMocks();
    await open({ activity: [] });
    expect(
      within(screen.getByRole("region", { name: "Recent Activity" })).getByText("No activity yet"),
    ).toBeInTheDocument();
  });

  it("FND-07: the reference initiative carries the Reference run badge and its handling note", async () => {
    await open({ badge: "reference" });
    expect(screen.getByText("Reference run")).toBeInTheDocument();
    expect(screen.getByText("BASF-confidential working data; not hosted.")).toBeInTheDocument();
  });

  it("S-F3, FND-07 (M9): an initiative with live content carries the Live badge, once, and no handling note", async () => {
    await open({ badge: null, live: true });
    expect(screen.getAllByText("Live")).toHaveLength(1);
    expect(screen.queryByText("Reference run")).toBeNull();
    expect(screen.queryByText("BASF-confidential working data; not hosted.")).toBeNull();
  });

  it("S-F3, REF-09: the reference initiative with live runs carries both badges", async () => {
    await open({ badge: "reference", live: true });
    expect(screen.getAllByText("Reference run")).toHaveLength(1);
    expect(screen.getAllByText("Live")).toHaveLength(1);
  });

  it("S-F3: an initiative with no live content carries no Live badge", async () => {
    await open({ badge: null, live: false });
    expect(screen.queryByText("Live")).toBeNull();
  });

  it("a state that cannot be loaded says so and offers Retry", async () => {
    stubBackend(response([referenceEntry()]));
    stubDeliverables({
      overview: () => Promise.reject(new Error("The backend could not be reached.")),
    });
    renderApp(PATH);
    expect(await screen.findByText("The Overview could not be loaded")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });

  it("passes axe as a whole page", async () => {
    const { container } = await open({ badge: "reference" });
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("OVW-02, OVW-03, OVW-05: the next action, a pipeline tile and a decision each go where they say", async () => {
    const user = userEvent.setup();
    const next = await open({
      next_action: {
        title: "Open your deliverables",
        body: "Everything recorded so far is listed with its status.",
        button: "Open Deliverables",
        path: "deliverables",
      },
    });
    await user.click(screen.getByRole("button", { name: "Open Deliverables" }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Deliverables" }),
    ).toBeInTheDocument();
    next.unmount();
    vi.restoreAllMocks();
    const tile = await open();
    await user.click(
      within(screen.getByRole("list", { name: "Pipeline of this initiative" })).getAllByRole(
        "button",
      )[3] as HTMLElement,
    );
    expect(await screen.findByRole("heading", { level: 1, name: "Decide" })).toBeInTheDocument();
    tile.unmount();
    vi.restoreAllMocks();
    await open({ decisions: [{ text: "Look at the list", path: "deliverables" }] });
    await user.click(screen.getByRole("button", { name: "Look at the list" }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Deliverables" }),
    ).toBeInTheDocument();
  });
});
