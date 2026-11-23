// Decide and Deliver (spec 07 DCD-01 to DCD-05, RDM-01 to RDM-04; story L3): honest stubs. Both say they
// are upcoming, hold no field that saves and no Generate action, show Not recorded for what is not
// recorded, and Deliver places a card by its recorded disposition and never defaults one to Later.
import { screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { decideState, deliverState, stubDeliverables } from "../../test/deliverablesFixtures";
import { referenceEntry, response } from "../../test/fixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

async function open(segment: "decide" | "deliver", title: string, answers = {}) {
  stubBackend(response([referenceEntry()]));
  stubDeliverables(answers);
  const view = renderApp(`/initiatives/ini-00000001/${segment}`);
  await screen.findByRole("heading", { level: 1, name: title });
  return view;
}

describe("L3: Decide", () => {
  it("DCD-01: says it is upcoming and that nothing is generated or saved in this version", async () => {
    await open("decide", "Decide");
    expect(screen.getByText("Upcoming in a Future Release")).toBeInTheDocument();
    expect(
      screen.getByText(/Nothing here is generated or saved in this version/),
    ).toBeInTheDocument();
  });

  it("DCD-02: lists the seven parts of the template, each with a status chip", async () => {
    await open("decide", "Decide");
    const list = screen.getByRole("list", { name: "Parts of the business case template" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(7);
    expect(within(list).getByText("Pending Your Decision")).toBeInTheDocument();
    expect(within(list).getByText("Not Started")).toBeInTheDocument();
  });

  it("DCD-03: Cost and Effort and Benefits read Not recorded", async () => {
    await open("decide", "Decide");
    const panel = screen.getByRole("region", { name: "Pulled in from Earlier Phases" });
    for (const label of ["Cost and Effort", "Benefits", "Requirements"]) {
      expect(within(panel).getByText(label).nextElementSibling).toHaveTextContent("Not recorded");
    }
  });

  it("DCD-04, DCD-05: says what comes later, and has no field that saves and no Generate action", async () => {
    await open("decide", "Decide");
    expect(screen.getByText("Compare options on cost, risk and fit.")).toBeInTheDocument();
    const main = screen.getByRole("main");
    expect(within(main).queryAllByRole("textbox")).toHaveLength(0);
    expect(within(main).queryAllByRole("combobox")).toHaveLength(0);
    expect(within(main).queryByRole("button", { name: /generate|save/i })).toBeNull();
  });

  it("S-F3, FND-07 (Live badge removed, 23 Nov 2026): Decide carries no Live badge even when the initiative has live content", async () => {
    await open("decide", "Decide", { decide: decideState({ badge: null, live: true }) });
    expect(screen.queryByText("Live")).toBeNull();
  });

  it("S-F3, FND-07 (Live badge removed, 23 Nov 2026): Deliver carries no Live badge even when the initiative has live content", async () => {
    await open("deliver", "Deliver", { deliver: deliverState({ badge: null, live: true }) });
    expect(screen.queryByText("Live")).toBeNull();
  });

  it("passes axe as a whole page", async () => {
    const { container } = await open("decide", "Decide", {
      decide: decideState({ badge: "reference" }),
    });
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

const CARDS = {
  now: [{ id: "REQ-001", title: "Synthetic one (REQ-001)", text: "Standard Fit." }],
  later: [{ id: "REQ-004", title: "Synthetic four (REQ-004)", text: "Unsupported. Who decides?" }],
  unplaced: [{ id: "REQ-006", title: "Synthetic six (REQ-006)", text: "" }],
};

function withCards() {
  const base = deliverState();
  return deliverState({
    from_requirements: true,
    columns: base.columns.map((column) => ({
      ...column,
      cards: CARDS[column.key as keyof typeof CARDS] ?? [],
    })),
    release_plan: [
      { label: "Release Dates", value: null },
      { label: "Team and Owners", value: null },
      { label: "Features in Scope", value: "3 requirements feed the feature list" },
    ],
  });
}

describe("L3: Deliver", () => {
  it("RDM-01: says it is upcoming and that the mapping is proposed", async () => {
    await open("deliver", "Deliver");
    expect(screen.getByText("Upcoming in a Future Release")).toBeInTheDocument();
    expect(screen.getByText("Proposed mapping, not a rule.")).toBeInTheDocument();
  });

  it("RDM-02: with no requirement the columns show an empty state in words", async () => {
    await open("deliver", "Deliver");
    for (const name of ["Now", "Next", "Later"]) {
      const column = screen.getByRole("region", { name });
      expect(
        within(column).getByText("No requirement has a recorded disposition yet."),
      ).toBeInTheDocument();
    }
    expect(screen.queryByRole("region", { name: "No disposition recorded" })).toBeNull();
  });

  it("RDM-02: cards land by disposition; one with none is in its own column, not in Later", async () => {
    await open("deliver", "Deliver", { deliver: withCards() });
    expect(
      within(screen.getByRole("region", { name: "Now" })).getByText("Synthetic one (REQ-001)"),
    ).toBeInTheDocument();
    const later = screen.getByRole("region", { name: "Later" });
    expect(within(later).getByText("Synthetic four (REQ-004)")).toBeInTheDocument();
    expect(within(later).queryByText("Synthetic six (REQ-006)")).toBeNull();
    expect(
      within(screen.getByRole("region", { name: "No disposition recorded" })).getByText(
        "Synthetic six (REQ-006)",
      ),
    ).toBeInTheDocument();
    expect(screen.getAllByText("Illustrative").length).toBeGreaterThan(0);
  });

  it("RDM-03: Release Dates and Team and Owners read Not recorded; Features in Scope is counted", async () => {
    await open("deliver", "Deliver", { deliver: withCards() });
    const plan = screen.getByRole("region", { name: "Release Plan" });
    expect(within(plan).getByText("Release Dates").nextElementSibling).toHaveTextContent(
      "Not recorded",
    );
    expect(within(plan).getByText("Team and Owners").nextElementSibling).toHaveTextContent(
      "Not recorded",
    );
    expect(within(plan).getByText("3 requirements feed the feature list")).toBeInTheDocument();
  });

  it("RDM-04: has no field that saves", async () => {
    await open("deliver", "Deliver");
    const main = screen.getByRole("main");
    expect(within(main).queryAllByRole("textbox")).toHaveLength(0);
    expect(within(main).queryAllByRole("combobox")).toHaveLength(0);
  });

  it("passes axe as a whole page", async () => {
    const { container } = await open("deliver", "Deliver", { deliver: withCards() });
    await expectNoAxeViolations(container, { wholePage: true });
  });
});
