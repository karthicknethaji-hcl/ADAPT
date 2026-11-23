// The screens of an initiative (Overview, Decide, Deliver and Deliverables are M8), and the shell around
// them: FND-01 and FND-02 (the breadcrumb and the rail name the open initiative), FND-07 (the badge
// on every screen that shows an initiative), HOM-09 (opening), FND-17 (focus on a route change).
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import { expectNoAxeViolations } from "../../test/axe";
import { homeEntry, referenceEntry, response } from "../../test/fixtures";
import {
  decideState,
  deliverablesState,
  deliverState,
  overviewState,
  stubDeliverables,
} from "../../test/deliverablesFixtures";
import { designState, stubDesign } from "../../test/designFixtures";
import { frameState, stubFrame } from "../../test/frameFixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const REFERENCE_ID = "ini-00000001";

describe("the screens of an initiative", () => {
  const REFERENCE_SCREENS = [
    { segment: "overview", title: "SWIFT PTW", tab: "Overview" },
    { segment: "decide", title: "Decide", tab: "Decide" },
    { segment: "deliver", title: "Deliver", tab: "Deliver" },
    { segment: "deliverables", title: "Deliverables", tab: "Deliverables" },
  ];

  function stubReferenceScreens() {
    stubDeliverables({
      overview: overviewState({ name: "SWIFT PTW", badge: "reference" }),
      deliverables: deliverablesState(undefined, { name: "SWIFT PTW", badge: "reference" }),
      decide: decideState({ name: "SWIFT PTW", badge: "reference" }),
      deliver: deliverState({ name: "SWIFT PTW", badge: "reference" }),
    });
  }

  it.each(REFERENCE_SCREENS)(
    "$tab: it is a page of its own, titled in the tab with the initiative's name",
    async (page) => {
      stubBackend(response([referenceEntry()]));
      stubReferenceScreens();
      renderApp(`/initiatives/${REFERENCE_ID}/${page.segment}`);
      expect(
        await screen.findByRole("heading", { level: 1, name: page.title }),
      ).toBeInTheDocument();
      await waitFor(() =>
        expect(document.title).toBe(`${page.tab} - SWIFT PTW - Blueprint Studio`),
      );
    },
  );

  it("FND-07: every one of them shows the Reference run badge for the reference initiative", async () => {
    for (const page of REFERENCE_SCREENS) {
      stubBackend(response([referenceEntry()]));
      stubReferenceScreens();
      const { unmount } = renderApp(`/initiatives/${REFERENCE_ID}/${page.segment}`);
      await screen.findByRole("heading", { level: 1, name: page.title });
      // the badge sits in the screen's own header, not only somewhere on the page
      expect(within(screen.getByRole("main")).getByText("Reference run")).toBeInTheDocument();
      // UIR-13, REF-10 (changed 23 Nov 2026): no screen shows the handling line
      expect(screen.queryByText(/BASF-confidential/)).toBeNull();
      unmount();
      vi.restoreAllMocks();
    }
  });

  it("FND-07: an initiative with no badge shows none, and a synthetic one shows Synthetic only", async () => {
    stubBackend(
      response([
        homeEntry(),
        homeEntry({ id: "ini-00000009", name: "Made up", badge: "synthetic" }),
      ]),
    );
    stubDeliverables({ overview: overviewState({ name: "Plain" }) });
    const first = renderApp("/initiatives/ini-00000002/overview");
    await screen.findByRole("heading", { level: 1, name: "Plain" });
    expect(screen.queryByText("Reference run")).toBeNull();
    expect(screen.queryByText("Synthetic")).toBeNull();
    first.unmount();
    vi.restoreAllMocks();
    stubBackend(
      response([
        homeEntry(),
        homeEntry({ id: "ini-00000009", name: "Made up", badge: "synthetic" }),
      ]),
    );
    stubDeliverables({ overview: overviewState({ name: "Made up", badge: "synthetic" }) });
    renderApp("/initiatives/ini-00000009/overview");
    await screen.findByRole("heading", { level: 1, name: "Made up" });
    expect(screen.getByText("Synthetic")).toBeInTheDocument();
    expect(screen.queryByText("Reference run")).toBeNull();
    expect(screen.queryByText("BASF-confidential working data; not hosted.")).toBeNull();
  });

  it("FND-01, FND-02: the rail lists Home and the seven screens in order, and the breadcrumb names it", async () => {
    stubBackend(response([referenceEntry()]));
    stubDeliverables({ overview: overviewState({ name: "SWIFT PTW" }) });
    renderApp(`/initiatives/${REFERENCE_ID}/overview`);
    await screen.findByRole("heading", { level: 1, name: "SWIFT PTW" });
    const rail = screen.getByRole("navigation", { name: /^Main/ });
    const links = within(rail).getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual([
      "Home",
      "Overview",
      "Frame",
      "Discover",
      "Design and Validate",
      "Decide",
      "Deliver",
      "Deliverables",
    ]);
    expect(links[1]).toHaveAttribute("href", `/initiatives/${REFERENCE_ID}/overview`);
    expect(links[1]).toHaveAttribute("aria-current", "page");
    expect(
      within(screen.getByRole("navigation", { name: "Breadcrumb" })).getByText("SWIFT PTW"),
    ).toBeInTheDocument();
  });

  it("FND-17: opening a screen from the rail moves focus to its title", async () => {
    stubBackend(response([referenceEntry()]));
    stubDesign(designState({ initiative_id: REFERENCE_ID, name: "SWIFT PTW" }));
    stubDeliverables({ overview: overviewState({ name: "SWIFT PTW" }) });
    renderApp(`/initiatives/${REFERENCE_ID}/overview`);
    await screen.findByRole("heading", { level: 1, name: "SWIFT PTW" });
    await userEvent.setup().click(
      within(screen.getByRole("navigation", { name: /^Main/ })).getByRole("link", {
        name: "Design and Validate",
      }),
    );
    expect(screen.getByRole("heading", { level: 1, name: "Design and Validate" })).toHaveFocus();
  });

  it("each screen has exactly one level-one heading, so a route change has a title to land on", async () => {
    stubBackend(response([referenceEntry()]));
    stubDesign(designState({ initiative_id: REFERENCE_ID, name: "SWIFT PTW" }));
    renderApp(`/initiatives/${REFERENCE_ID}/design`);
    await screen.findByRole("heading", { level: 1, name: "Design and Validate" });
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  });

  it("a screen of an initiative passes axe as a whole page", async () => {
    stubBackend(response([referenceEntry()]));
    stubDesign(designState({ initiative_id: REFERENCE_ID, name: "SWIFT PTW" }));
    const { container } = renderApp(`/initiatives/${REFERENCE_ID}/design`);
    await screen.findByRole("heading", { level: 1, name: "Design and Validate" });
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("HOM-09: /initiatives/<id> on its own", () => {
  it("goes to Overview when a map is stored", async () => {
    stubBackend(response([referenceEntry()]));
    stubDeliverables({ overview: overviewState({ name: "SWIFT PTW" }) });
    renderApp(`/initiatives/${REFERENCE_ID}`);
    expect(await screen.findByRole("heading", { level: 1, name: "SWIFT PTW" })).toBeInTheDocument();
  });

  it("H4, HOM-09: goes to Frame, where the New Initiative form is, when none is stored", async () => {
    stubBackend(
      response([
        homeEntry({ has_map: false, phases: ["current", "todo", "todo", "todo", "todo"] }),
      ]),
    );
    stubFrame(frameState());
    renderApp("/initiatives/ini-00000002");
    expect(
      await screen.findByRole("heading", { level: 1, name: "New Initiative" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /Initiative Name/ })).toHaveValue(
      "Synthetic discovery",
    );
  });
});

describe("addresses that lead nowhere", () => {
  it("an id that is not in the list is Page not found, with the shell around it", async () => {
    stubBackend(response([referenceEntry()]));
    renderApp("/initiatives/ini-0000ffff/overview");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Page not found" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to Home" })).toHaveAttribute("href", "/");
    // no initiative is open, so the rail shows Home only (FND-02)
    expect(
      within(screen.getByRole("navigation", { name: /^Main/ })).getAllByRole("link"),
    ).toHaveLength(1);
  });

  it("while the reference data is still loading its address says so, not Page not found", async () => {
    stubBackend(response([], { reference: { state: "loading", step: "Reading the data blocks" } }));
    renderApp(`/initiatives/${REFERENCE_ID}/overview`);
    expect(
      await screen.findByRole("heading", { level: 1, name: "Opening the initiative" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/This page opens when it is ready/)).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Page not found" })).toBeNull();
  });

  it("an id that is still missing once the reference load has failed is Page not found", async () => {
    stubBackend(response([], { reference: { state: "failed", message: "Nothing was created." } }));
    renderApp(`/initiatives/${REFERENCE_ID}/overview`);
    expect(
      await screen.findByRole("heading", { level: 1, name: "Page not found" }),
    ).toBeInTheDocument();
  });

  it("Retry on an initiative's address hands focus to the content, not the page body", async () => {
    const answers = [
      () => Promise.reject(new ApiError("The backend could not be reached.", null)),
      () => Promise.resolve(response([referenceEntry()])),
    ];
    stubBackend(() => (answers.shift() ?? answers[0] ?? (() => Promise.resolve(response([]))))());
    stubDeliverables({ overview: overviewState({ name: "SWIFT PTW" }) });
    renderApp(`/initiatives/${REFERENCE_ID}/overview`);
    await userEvent.setup().click(await screen.findByRole("button", { name: "Retry" }));
    expect(screen.getByRole("main")).toHaveFocus();
    expect(await screen.findByRole("heading", { level: 1, name: "SWIFT PTW" })).toBeInTheDocument();
  });

  it("a screen that does not exist under an initiative is Page not found", async () => {
    stubBackend(response([referenceEntry()]));
    renderApp(`/initiatives/${REFERENCE_ID}/nothing-here`);
    expect(
      await screen.findByRole("heading", { level: 1, name: "Page not found" }),
    ).toBeInTheDocument();
  });

  it("when the list cannot be loaded the initiative's address says so and offers Retry", async () => {
    stubBackend(() => Promise.reject(new ApiError("The backend could not be reached.", null)));
    renderApp(`/initiatives/${REFERENCE_ID}/overview`);
    expect(await screen.findByText("The initiative could not be loaded")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });

  it("FRM-01, FND-17: New Initiative is the form, with its own title in the tab", async () => {
    stubBackend(response([]));
    renderApp("/initiatives/new");
    expect(
      await screen.findByRole("heading", { level: 1, name: "New Initiative" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /Initiative Name/ })).toBeInTheDocument();
    expect(document.title).toBe("New Initiative - Blueprint Studio");
  });
});
