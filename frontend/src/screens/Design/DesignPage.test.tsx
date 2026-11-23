// The Design and Validate page of an initiative (spec 06 DSV-01 to DSV-23; stories V1 to V6, S-F5, A3,
// A4, FND-13, FND-17) through the real routes, with the backend and the Design API stubbed. The state
// the backend sends is the screen: the target choice, the target documents, the fit-gap. Nothing is
// counted on this side. A spy that is reached is always given an answer: a spy with none would call
// the real function and reach for the network. Test data is synthetic.
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../api/client";
import type { DesignState } from "../../api/design";
import {
  confirmedState,
  designLine,
  designRun,
  designState,
  documentsStepState,
  lineDetails,
  noTargetState,
  profile,
  stubDesign,
  suggestions,
  tenLines,
} from "../../test/designFixtures";
import { expectNoAxeViolations } from "../../test/axe";
import {
  deliverableRow,
  deliverablesState,
  stubDeliverables,
} from "../../test/deliverablesFixtures";
import { homeEntry, referenceEntry, response } from "../../test/fixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const ID = "ini-00000002";
const REF_ID = "ini-00000001";

type Answer = DesignState | (() => Promise<DesignState>);

/** Render the Design page of the synthetic initiative with getDesign answering as asked. */
function open(answer: Answer, id = ID) {
  const entry = id === REF_ID ? referenceEntry() : homeEntry({ id, name: "Synthetic discovery" });
  stubBackend(response([entry]));
  const stubs = stubDesign(answer);
  const view = renderApp(`/initiatives/${id}/design`);
  return { ...stubs, ...view, user: userEvent.setup({ applyAccept: false }) };
}

const main = () => screen.getByRole("main");
const toasts = () => screen.getByRole("region", { name: "Notifications" });
const ready = () => screen.findByRole("heading", { level: 1, name: "Design and Validate" });
const pdf = (name: string) => new File(["%PDF-1.7"], name, { type: "application/pdf" });
const refusal = (detail: string) =>
  new ApiError(`The backend refused the request. ${detail}`, 422, null, detail);

// --- loading, error ---------------------------------------------------------------------------

describe("FND-13: loading and error", () => {
  it("says it is loading, then shows the page", async () => {
    let release: () => void = () => {};
    open(
      () =>
        new Promise<DesignState>((resolve) => {
          release = () => resolve(noTargetState());
        }),
    );
    expect(await screen.findByText(/Loading the Design and Validate page/)).toBeInTheDocument();
    release();
    await ready();
    expect(screen.queryByText(/Loading the Design and Validate page/)).toBeNull();
  });

  it("names the failure and offers Retry, which loads the page", async () => {
    let attempts = 0;
    const { user } = open(() => {
      attempts += 1;
      return attempts === 1
        ? Promise.reject(new Error("The backend could not be reached."))
        : Promise.resolve(noTargetState());
    });
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("The Design and Validate page could not be loaded");
    expect(alert).toHaveTextContent("The backend could not be reached.");
    await user.click(within(alert).getByRole("button", { name: "Retry" }));
    expect(await ready()).toBeInTheDocument();
  });
});

// --- the header -------------------------------------------------------------------------------

describe("FND-03, FND-07: the phase header", () => {
  it("is Design and Validate, the three steps, no status chip, no Download and no Live chip", async () => {
    open(noTargetState());
    await ready();
    // UIR-04: the Target step has no artefact heading, so no status chip is drawn at all
    expect(within(main()).queryByText("In Progress")).toBeNull();
    const steps = within(screen.getByRole("navigation", { name: "Steps in Design and Validate" }));
    expect(steps.getByText("Target Solution").closest("li")).toHaveAttribute(
      "aria-current",
      "step",
    );
    expect(steps.getByText("Target Documents")).toBeInTheDocument();
    expect(steps.getByText("Fit-Gap and Requirements")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Download/ })).toBeNull();
    expect(screen.queryByText("Live")).toBeNull();
    expect(screen.queryByText("Reference run")).toBeNull();
  });

  it("A4: the reference initiative carries the Reference run badge and no Live chip", async () => {
    open(
      designState({
        initiative_id: REF_ID,
        name: "SWIFT PTW",
        reference: true,
        badge: "reference",
      }),
      REF_ID,
    );
    await ready();
    expect(within(main()).getByText("Reference run")).toBeInTheDocument();
    expect(screen.queryByText("Live")).toBeNull();
  });

  it("the status chip is the backend's words", async () => {
    open(designState({ phase: { ...designState().phase, chip: "Draft, Version 0.1" } }));
    await ready();
    expect(within(main()).getByText("Draft, Version 0.1")).toBeInTheDocument();
  });

  it("spec 06 5.5 Stale: an amber Stale chip and the backend's reasons in words", async () => {
    open(
      designState({
        stale: {
          stale: true,
          reasons: ["The as-is findings changed after this fit-gap was made."],
        },
      }),
    );
    await ready();
    expect(within(main()).getAllByText("Stale").length).toBeGreaterThan(0);
    expect(
      screen.getByText("The as-is findings changed after this fit-gap was made."),
    ).toBeInTheDocument();
  });
});

// --- V1: choose a target ----------------------------------------------------------------------

describe("V1, DSV-01 to DSV-04: Which Target Solution?", () => {
  it("asks the question with the two cards, nothing chosen, and Continue off", async () => {
    open(noTargetState());
    await ready();
    expect(
      screen.getByRole("heading", { level: 2, name: "Which Target Solution?" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText("The fit-gap compares today’s process with one target at a time."),
    ).toBeInTheDocument();
    const group = screen.getByRole("radiogroup", { name: "Target solution" });
    expect(within(group).getByRole("radio", { name: "Yes, I Have One" })).not.toBeChecked();
    expect(within(group).getByRole("radio", { name: "No, Suggest Options" })).not.toBeChecked();
    expect(
      screen.getByText("Describe or choose a target solution to continue."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue" })).toBeDisabled();
  });

  it("Yes, I Have One opens Describe the Product, with Vendor and Product required", async () => {
    const { user } = open(noTargetState());
    await ready();
    await user.click(screen.getByRole("radio", { name: "Yes, I Have One" }));
    const panel = screen.getByRole("region", { name: "Describe the Product" });
    expect(
      within(panel).getByText(
        "Many vendors sell several products under one name. These details tell them apart.",
      ),
    ).toBeInTheDocument();
    expect(within(panel).getByRole("textbox", { name: /Vendor/ })).toBeRequired();
    expect(within(panel).getByRole("textbox", { name: /Product/ })).toBeRequired();
    expect(within(panel).getByRole("textbox", { name: "Module or Edition" })).toBeInTheDocument();
    expect(within(panel).getByRole("textbox", { name: "Version or Release" })).toBeInTheDocument();
    const deployment = within(panel).getByRole("combobox", { name: "Deployment" });
    expect(
      within(deployment)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["Not Decided", "Cloud", "On-Premises", "Hybrid"]);
    const stands = within(panel).getByRole("combobox", { name: "Where It Stands" });
    expect(stands).toHaveValue("Selected");
    expect(
      within(stands)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["Already in Use", "Selected", "Shortlisted"]);
    expect(screen.getByRole("button", { name: "Continue" })).toBeDisabled();
  });

  it("Continue waits for both Vendor and Product, then saves the target and opens the documents", async () => {
    const { user, saveTarget } = open(noTargetState());
    saveTarget.mockResolvedValue(documentsStepState());
    await ready();
    await user.click(screen.getByRole("radio", { name: "Yes, I Have One" }));
    await user.type(screen.getByRole("textbox", { name: /Vendor/ }), "Example Vendor");
    expect(screen.getByRole("button", { name: "Continue" })).toBeDisabled();
    await user.type(screen.getByRole("textbox", { name: /Product/ }), "Example Permit Product");
    expect(screen.getByText("Target: Example Vendor Example Permit Product")).toBeInTheDocument();
    await user.selectOptions(screen.getByRole("combobox", { name: "Deployment" }), "Cloud");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(saveTarget).toHaveBeenCalledWith(ID, {
      vendor: "Example Vendor",
      product: "Example Permit Product",
      edition: null,
      version: null,
      deployment: "Cloud",
      stands: "Selected",
    });
    expect(
      await screen.findByRole("heading", {
        level: 2,
        name: "Add Documents for Example Vendor Example Permit Product",
      }),
    ).toBeInTheDocument();
  });

  it("a refusal to save is shown with the backend's reason, and the step stays", async () => {
    const { user, saveTarget } = open(noTargetState());
    saveTarget.mockRejectedValue(refusal("The vendor is too long."));
    await ready();
    await user.click(screen.getByRole("radio", { name: "Yes, I Have One" }));
    await user.type(screen.getByRole("textbox", { name: /Vendor/ }), "V");
    await user.type(screen.getByRole("textbox", { name: /Product/ }), "P");
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The vendor is too long.");
    expect(
      screen.getByRole("heading", { level: 2, name: "Which Target Solution?" }),
    ).toBeInTheDocument();
  });

  it("No, Suggest Options is Suggested solutions, not Recommended products, with the plain line", async () => {
    const { user } = open(noTargetState());
    await ready();
    await user.click(screen.getByRole("radio", { name: "No, Suggest Options" }));
    const panel = screen.getByRole("region", { name: "Suggested solutions" });
    expect(screen.queryByText(/Recommended products/)).toBeNull();
    expect(
      within(panel).getByText(
        "Illustrative names from general knowledge. Verify externally. Choose the one to run the fit-gap against. The model’s knowledge may be out of date.",
      ),
    ).toBeInTheDocument();
    expect(within(panel).getByRole("button", { name: "Suggest Options" })).toBeEnabled();
  });

  it("Suggest Options asks for the suggestions; when it cannot, it says why beside the button", async () => {
    const first = open(noTargetState());
    first.suggestOptions.mockResolvedValue(
      noTargetState({ run_kind: "suggest", run: designRun() }),
    );
    await ready();
    await first.user.click(screen.getByRole("radio", { name: "No, Suggest Options" }));
    await first.user.click(screen.getByRole("button", { name: "Suggest Options" }));
    expect(first.suggestOptions).toHaveBeenCalledWith(ID);
    first.unmount();
    vi.restoreAllMocks();

    const second = open(
      noTargetState({ cannot_suggest_reason: "Live AI is off: nothing was sent." }),
    );
    await ready();
    await second.user.click(screen.getByRole("radio", { name: "No, Suggest Options" }));
    expect(screen.getByRole("button", { name: "Suggest Options" })).toBeDisabled();
    expect(screen.getByText("Live AI is off: nothing was sent.")).toBeInTheDocument();
  });

  it("DSV-03: every suggestion says Basis: General Knowledge and Verify Externally; a kind of solution cannot be chosen", async () => {
    const { user, pickSuggestion } = open(noTargetState({ suggestions: suggestions() }));
    pickSuggestion.mockResolvedValue(
      noTargetState({
        suggestions: suggestions(),
        target: profile({
          vendor: "Example Vendor One",
          product: "Example Permit Suite",
          chosen_from: "suggestion",
          category: "Permit-to-work platforms",
          stands: null,
          label: "Example Vendor One Example Permit Suite",
        }),
      }),
    );
    await ready();
    // the panel is open already: the person had suggestions
    const panel = screen.getByRole("region", { name: "Suggested solutions" });
    expect(
      within(panel).getByRole("heading", { name: "Permit-to-work platforms" }),
    ).toBeInTheDocument();
    expect(
      within(panel).getByText("The findings describe permit issue and closure."),
    ).toBeInTheDocument();
    const card = within(panel).getByRole("radio", { name: "Example Permit Suite" });
    expect(card).toHaveAccessibleDescription(/Basis: General Knowledge.*Verify Externally/);
    expect(within(panel).getByText("Example Vendor One, Cloud (COTS product)")).toBeInTheDocument();
    expect(
      within(panel).getByText("Watch out for: It may need integration with other systems."),
    ).toBeInTheDocument();
    expect(
      within(panel).getByText("Commonly considered for: Permit issue, Isolation"),
    ).toBeInTheDocument();
    // two entries, two pairs of chips; the second is a kind of solution
    expect(within(panel).getAllByText("Basis: General Knowledge")).toHaveLength(2);
    expect(within(panel).getAllByText("Verify Externally")).toHaveLength(2);
    expect(within(panel).getAllByRole("radio")).toHaveLength(1);
    expect(
      within(panel).getByText(
        "A kind of solution, not a named product. Use Yes, I Have One to describe a product.",
      ),
    ).toBeInTheDocument();
    expect(within(panel).getByText("Names are examples, not a ranking.")).toBeInTheDocument();

    await user.click(card);
    expect(pickSuggestion).toHaveBeenCalledWith(ID, "0.0");
    expect(
      await screen.findByText("Target: Example Vendor One Example Permit Suite"),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(
      await screen.findByRole("heading", { level: 2, name: /Add Documents for/ }),
    ).toBeInTheDocument();
  });

  it("a suggestion that is refused leaves nothing chosen and says why", async () => {
    const { user, pickSuggestion } = open(noTargetState({ suggestions: suggestions() }));
    pickSuggestion.mockRejectedValue(refusal("That suggestion is no longer there."));
    await ready();
    await user.click(screen.getByRole("radio", { name: "Example Permit Suite" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "That suggestion is no longer there.",
    );
    expect(screen.getByRole("radio", { name: "Example Permit Suite" })).not.toBeChecked();
    expect(screen.getByRole("button", { name: "Continue" })).toBeDisabled();
  });

  it("A3: a suggestion run going on shows its stages and Cancel", async () => {
    const { user, cancelRun, getDesign } = open(
      noTargetState({
        run_kind: "suggest",
        run: designRun({ stages: [{ name: "Suggesting options", status: "in_progress" }] }),
      }),
    );
    cancelRun.mockResolvedValue(designRun({ status: "cancelling" }));
    await ready();
    const panel = screen.getByRole("region", { name: "Suggested solutions" });
    expect(within(panel).getByRole("heading", { name: "Suggesting Options" })).toBeInTheDocument();
    expect(within(panel).getByText("Suggesting options")).toBeInTheDocument();
    getDesign.mockClear();
    await user.click(within(panel).getByRole("button", { name: "Cancel" }));
    expect(cancelRun).toHaveBeenCalledWith(ID, "run-0003");
    await waitFor(() => expect(getDesign).toHaveBeenCalled());
  });

  it("A3: a suggestion run that failed names what failed and offers Retry, which asks again", async () => {
    const { user, suggestOptions } = open(
      noTargetState({
        run_kind: "suggest",
        run: designRun({
          status: "failed",
          stages: [{ name: "Suggesting options", status: "failed" }],
          error: {
            kind: "gateway",
            message: "The model did not answer.",
            retryable: true,
            kept: "Nothing was kept.",
          },
        }),
      }),
    );
    suggestOptions.mockResolvedValue(noTargetState({ run_kind: "suggest", run: designRun() }));
    await ready();
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("The model did not answer. Nothing was kept.");
    await user.click(within(alert).getByRole("button", { name: "Retry" }));
    expect(suggestOptions).toHaveBeenCalledWith(ID);
  });

  it("going back to the choice from a later step shows the saved target", async () => {
    const { user } = open(documentsStepState());
    await ready();
    await user.click(screen.getByRole("button", { name: /Target Solution/ }));
    expect(screen.getByRole("radio", { name: "Yes, I Have One" })).toBeChecked();
    expect(screen.getByRole("textbox", { name: /Vendor/ })).toHaveValue("Example Vendor");
    expect(screen.getByText("Target: Example Vendor Example Permit Product")).toBeInTheDocument();
    // nothing changed, so Continue does not save again
    await user.click(screen.getByRole("button", { name: "Continue" }));
    expect(
      screen.getByRole("heading", { level: 2, name: /Add Documents for/ }),
    ).toBeInTheDocument();
  });

  it("a confirmed version is read-only on the choice, and says why", async () => {
    open(confirmedState());
    await ready();
    await userEvent.setup().click(screen.getByRole("button", { name: /Target Solution/ }));
    expect(screen.getByText(/Version 0.1 is confirmed and frozen/)).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Yes, I Have One" })).toBeDisabled();
    expect(screen.getByRole("textbox", { name: /Vendor/ })).toBeDisabled();
  });

  it("FND-17: the choice, its two panels and the suggestions pass axe", async () => {
    const { container, user } = open(noTargetState({ suggestions: suggestions() }));
    await ready();
    await expectNoAxeViolations(container, { wholePage: true });
    await user.click(screen.getByRole("radio", { name: "Yes, I Have One" }));
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

// --- V2: target documents ---------------------------------------------------------------------

describe("V2, DSV-05 to DSV-07: Add Documents for the target", () => {
  it("is titled with the target, says what no documents mean, and keeps Run Fit-Gap on", async () => {
    open(documentsStepState());
    await ready();
    expect(
      screen.getByRole("region", {
        name: "Add Documents for Example Vendor Example Permit Product",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "The fit-gap compares today’s process with what the target can do. Without target documents, every line would read “Not Evidenced”.",
      ),
    ).toBeInTheDocument();
    const zone = screen.getByRole("group", { name: "Add the Target Documentation" });
    expect(within(zone).getByRole("button", { name: "Browse Files" })).toBeInTheDocument();
    expect(within(zone).getByText("or drop files here")).toBeInTheDocument();
    // DSV-07: no document, and the person can still go on, with the screen saying what follows
    expect(
      screen.getByText("No target documents added. Every line will read “Not Evidenced”."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run Fit-Gap" })).toBeEnabled();
  });

  it("DSV-06: the target sources are a real table, with Not recorded for what is not known", async () => {
    open(
      documentsStepState({
        documents: [
          {
            id: "T1",
            file: "target-guide.pdf",
            role: "Target",
            pages: "60",
            origin: "design",
            units: 120,
          },
          { id: "T2", file: null, role: "Target", pages: null, origin: "reference", units: null },
        ],
      }),
    );
    await ready();
    const table = screen.getByRole("table", { name: "Target documents" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((header) => header.textContent),
    ).toEqual(["Source", "File", "Role", "Pages", "Units"]);
    const rows = within(table).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("T1target-guide.pdfTarget60120");
    expect(rows[2]).toHaveTextContent("T2Not recordedTargetNot recordedNot recorded");
    expect(within(rows[1] as HTMLElement).getByText("Target")).toBeInTheDocument();
    expect(screen.getByText("2 target documents added.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add More Files" })).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Add the Target Documentation" })).toBeNull();
  });

  it("adds files one after another, and shows a file the backend refuses with its plain reason", async () => {
    const { user, addTargetDocument, container } = open(documentsStepState());
    await ready();
    addTargetDocument.mockImplementation((_id, file) =>
      file.name === "notes.docx"
        ? Promise.reject(refusal("Only PDF files can be added in this version."))
        : Promise.resolve(documentsStepState()),
    );
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (input === null) throw new Error("the file input is missing");
    await user.upload(input, [pdf("one.pdf"), new File(["x"], "notes.docx")]);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("notes.docx was not added");
    expect(alert).toHaveTextContent("Only PDF files can be added in this version.");
    expect(addTargetDocument.mock.calls.map((call) => call[1].name)).toEqual([
      "one.pdf",
      "notes.docx",
    ]);
    await user.click(within(alert).getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("says how the reading went, and names the pages that could not be read", async () => {
    open(
      documentsStepState({
        documents: [
          {
            id: "T1",
            file: "target-guide.pdf",
            role: "Target",
            pages: "60",
            origin: "design",
            units: 118,
          },
        ],
        reading: {
          sentence: "118 units were made from 58 pages.",
          not_read: ["T1: pages 3, 4"],
          units: 118,
        },
      }),
    );
    await ready();
    expect(screen.getByText("118 units were made from 58 pages.")).toBeInTheDocument();
    expect(screen.getByText("T1: pages 3, 4.")).toBeInTheDocument();
  });

  it("Run Fit-Gap starts it and opens the fit-gap", async () => {
    const { user, runFitgap } = open(documentsStepState());
    runFitgap.mockResolvedValue(
      designState({ lines: [], generated: null, run_kind: "fitgap", run: designRun() }),
    );
    await ready();
    await user.click(screen.getByRole("button", { name: "Run Fit-Gap" }));
    expect(runFitgap).toHaveBeenCalledWith(ID);
    expect(await screen.findByRole("heading", { name: "Running the Fit-Gap" })).toBeInTheDocument();
  });

  it("when it cannot run, the backend's reason is the hint and the button is off", async () => {
    open(documentsStepState({ cannot_run_reason: "Live AI is off: nothing was sent." }));
    await ready();
    expect(screen.getByText("Live AI is off: nothing was sent.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run Fit-Gap" })).toBeDisabled();
  });

  it("a refusal to start is shown and the step stays", async () => {
    const { user, runFitgap } = open(documentsStepState());
    runFitgap.mockRejectedValue(refusal("A run is already going."));
    await ready();
    await user.click(screen.getByRole("button", { name: "Run Fit-Gap" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("A run is already going.");
    expect(screen.getByRole("button", { name: "Run Fit-Gap" })).toBeInTheDocument();
  });

  it("FND-17: the documents step passes axe, empty and with a table", async () => {
    const empty = open(documentsStepState());
    await ready();
    await expectNoAxeViolations(empty.container, { wholePage: true });
    empty.unmount();
    vi.restoreAllMocks();
    const full = open(
      documentsStepState({
        documents: [
          {
            id: "T1",
            file: "guide.pdf",
            role: "Target",
            pages: "60",
            origin: "design",
            units: 120,
          },
        ],
      }),
    );
    await screen.findByRole("table", { name: "Target documents" });
    await expectNoAxeViolations(full.container, { wholePage: true });
  });
});

// --- V3: the run ------------------------------------------------------------------------------

describe("V3, A3, DSV-09, DSV-10: the fit-gap run", () => {
  it("shows the stages the backend names and the counts, with Not recorded for what is not known", async () => {
    const { user, cancelRun } = open(
      designState({
        run_kind: "fitgap",
        run: designRun({ counts: { proposed: 12, verified: null, rejected: null } }),
      }),
    );
    cancelRun.mockResolvedValue(designRun({ status: "cancelling" }));
    await ready();
    expect(screen.getByRole("heading", { name: "Running the Fit-Gap" })).toBeInTheDocument();
    const stages = screen.getByRole("list", { name: "Progress of this run" });
    expect(
      within(stages)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual([
      expect.stringContaining("Reading the target documents"),
      expect.stringContaining("Drafting requirement text"),
      expect.stringContaining("Classifying each requirement"),
    ]);
    expect(screen.getByText(/Proposed:/)).toHaveTextContent("Proposed: 12");
    expect(screen.getByText(/Verified:/)).toHaveTextContent("Verified: Not recorded");
    expect(screen.getByText(/Rejected:/)).toHaveTextContent("Rejected: Not recorded");
    expect(screen.queryByText("Time taken by each stage")).toBeNull();
    expect(screen.queryByRole("tablist")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(cancelRun).toHaveBeenCalledWith(ID, "run-0003");
  });

  it("asks for the state again while the run goes on, and shows the lines when it completes", async () => {
    let reads = 0;
    open(() => {
      reads += 1;
      return Promise.resolve(
        reads === 1
          ? designState({ run_kind: "fitgap", run: designRun() })
          : designState({ run_kind: "fitgap", run: designRun({ status: "completed" }) }),
      );
    });
    expect(await screen.findByRole("heading", { name: "Running the Fit-Gap" })).toBeInTheDocument();
    expect(
      await screen.findByRole("tab", { name: "Fit-Gap" }, { timeout: 4000 }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Running the Fit-Gap" })).toBeNull();
    expect(reads).toBeGreaterThan(1);
  });

  it("A3: a failed run says what failed and what was kept, offers Retry, and the lines it kept stay", async () => {
    const { user, runFitgap } = open(
      designState({
        run_kind: "fitgap",
        can_retry: true,
        run: designRun({
          status: "failed",
          stages: [
            { name: "Reading the target documents", status: "done" },
            { name: "Drafting requirement text", status: "failed" },
            { name: "Classifying each requirement", status: "not_run" },
          ],
          error: {
            kind: "gateway",
            message: "The model did not answer in time.",
            retryable: true,
            kept: "The reading was kept.",
          },
        }),
      }),
    );
    runFitgap.mockResolvedValue(designState({ run_kind: "fitgap", run: designRun() }));
    await ready();
    const alert = screen.getByRole("alert", { name: "" });
    expect(alert).toHaveTextContent("This run failed");
    expect(alert).toHaveTextContent("The model did not answer in time. The reading was kept.");
    // the lines are still there under it
    expect(screen.getByRole("table", { name: "Fit-gap lines" })).toBeInTheDocument();
    await user.click(within(alert).getByRole("button", { name: "Retry" }));
    expect(runFitgap).toHaveBeenCalledWith(ID, undefined);
  });

  it("V3: a failed stage offers Retry from this stage, told to the backend by its place", async () => {
    const { user, runFitgap } = open(
      designState({
        run_kind: "fitgap",
        can_retry: true,
        run: designRun({
          status: "failed",
          stages: [
            { name: "Reading the target documents", status: "done" },
            { name: "Drafting requirement text", status: "failed" },
            { name: "Classifying each requirement", status: "not_run" },
          ],
          error: {
            kind: "gateway",
            message: "Failed.",
            retryable: true,
            kept: "Nothing was kept.",
          },
        }),
      }),
    );
    runFitgap.mockResolvedValue(designState({ run_kind: "fitgap", run: designRun() }));
    await ready();
    const group = screen.getByRole("group", { name: "Drafting requirement text" });
    await user.click(within(group).getByRole("button", { name: "Retry from this stage" }));
    expect(runFitgap).toHaveBeenCalledWith(ID, "drafting");
  });

  it("A3: a run stopped by the person is partial: what was kept, and what the checks did not keep", async () => {
    open(
      designState({
        run_kind: "fitgap",
        can_retry: true,
        run: designRun({
          status: "partial",
          kept: 7,
          warnings: ["One batch was asked about again in smaller parts."],
          rejections: [
            {
              unit: "REQ-004",
              verifier: "unsupported_has_explicit_quote",
              reason: "Unsupported needs a quote from the target documents.",
            },
          ],
        }),
      }),
    );
    await ready();
    expect(screen.getByText("Stopped by you: this result is partial")).toBeInTheDocument();
    expect(screen.getByText("7 verified units were kept.")).toBeInTheDocument();
    expect(
      screen.getByText("One batch was asked about again in smaller parts."),
    ).toBeInTheDocument();
    const rejected = screen.getByRole("list", { name: "Proposals the checks did not keep" });
    expect(rejected).toHaveTextContent(
      "REQ-004: unsupported_has_explicit_quote: Unsupported needs a quote from the target documents.",
    );
    expect(screen.getAllByRole("button", { name: "Retry" }).length).toBeGreaterThan(0);
  });

  it("a completed run with proposals the checks did not keep says so in a toast, not above the table", async () => {
    const { user } = open(
      designState({
        run_kind: "fitgap",
        run: designRun({
          run_id: "run-toast-1",
          status: "completed",
          rejections: [
            {
              unit: "REQ-005",
              verifier: "trigger_words_in_unit",
              reason: "The words are not in the unit.",
            },
          ],
        }),
      }),
    );
    await ready();
    const region = toasts();
    expect(await within(region).findByText("Some proposals were not kept")).toBeInTheDocument();
    expect(
      within(region).getByText(/REQ-005: trigger_words_in_unit: The words are not in the unit\./),
    ).toBeInTheDocument();
    // nothing of it stands above the table, which is there at once
    expect(within(main()).queryByText("Some proposals were not kept")).toBeNull();
    expect(screen.getByRole("table", { name: "Fit-gap lines" })).toBeInTheDocument();
    await user.click(within(region).getByRole("button", { name: "Dismiss" }));
    expect(within(region).queryByText("Some proposals were not kept")).toBeNull();
  });

  it("the toast about proposals not kept goes away by itself after ten seconds", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      open(
        designState({
          run_kind: "fitgap",
          run: designRun({
            run_id: "run-toast-2",
            status: "completed",
            rejections: [{ unit: "REQ-006", verifier: "scope_scan", reason: "Out of scope." }],
          }),
        }),
      );
      await ready();
      expect(await within(toasts()).findByText("Some proposals were not kept")).toBeInTheDocument();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(10_500);
      });
      expect(within(toasts()).queryByText("Some proposals were not kept")).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("A3: a run of the reference replay says Reference run on its card", async () => {
    open(designState({ run_kind: "fitgap", run: designRun({ mode: "reference" }) }));
    await ready();
    const card = screen.getByRole("region", { name: "Running the Fit-Gap" });
    expect(within(card).getByText("Reference run")).toBeInTheDocument();
    expect(within(card).getByText(/Replaying a recorded run\./)).toBeInTheDocument();
  });

  it("FND-17: a run on screen passes axe", async () => {
    const { container } = open(designState({ run_kind: "fitgap", run: designRun() }));
    await screen.findByRole("heading", { name: "Running the Fit-Gap" });
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

// --- V4: review the lines ---------------------------------------------------------------------

const lineRows = () =>
  within(screen.getByRole("table", { name: "Fit-gap lines" }))
    .getAllByRole("row")
    .slice(1);

describe("V4, DSV-11, DSV-17, DSV-18: the Fit-Gap tab", () => {
  it("shows the table first: no note and no generated line above it, the chips with their counts", async () => {
    open(designState());
    await ready();
    expect(screen.queryByText(/Where the target documents are silent/)).toBeNull();
    expect(screen.queryByText(/^Generated /)).toBeNull();
    const chips = screen.getByRole("group", { name: "Filter by disposition" });
    expect(
      within(chips)
        .getAllByRole("button")
        .map((b) => b.textContent),
    ).toEqual([
      "Standard Fit 1",
      "Configurable 1",
      "Local Process Change 1",
      "Unsupported 1",
      "Not Evidenced 0",
      "Not Recorded 6",
    ]);
    expect(screen.getByText("10 of 10 lines")).toBeInTheDocument();
    const table = screen.getByRole("table", { name: "Fit-gap lines" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => h.textContent),
    ).toEqual([
      "Fit-Gap",
      "Requirement",
      "Description",
      "Disposition",
      "Gap Type",
      "Target Source",
    ]);
    expect(screen.getByRole("tab", { name: "Fit-Gap" })).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByRole("button", { name: /Download/ })).toBeNull();
  });

  it("A2, FND-06: a line with no disposition, gap type or target source says Not recorded", async () => {
    open(designState());
    await ready();
    const row = lineRows()[4] as HTMLElement;
    expect(row).toHaveTextContent("FG-005");
    expect(within(row).getAllByText("Not recorded")).toHaveLength(3);
  });

  it("there is no sixth chip when every line has a disposition", async () => {
    open(designState({ lines: tenLines().slice(0, 4) }));
    await ready();
    const chips = screen.getByRole("group", { name: "Filter by disposition" });
    expect(within(chips).getAllByRole("button")).toHaveLength(5);
    expect(within(chips).queryByRole("button", { name: /Not Recorded/ })).toBeNull();
  });

  it("DSV-17: Not Evidenced keeps its own dashed chip and its own count", async () => {
    open(
      designState({
        lines: [
          designLine(1, {
            disposition: "Not Evidenced",
            gap_type: "Feature",
            target_source: null,
            target_units: [],
          }),
        ],
      }),
    );
    await ready();
    expect(screen.getByRole("button", { name: "Not Evidenced 1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Standard Fit 0" })).toBeInTheDocument();
  });

  it("V4: choosing the Unsupported chip shows only those lines, and Clear Filters restores them", async () => {
    const { user } = open(designState());
    await ready();
    expect(screen.queryByRole("button", { name: "Clear Filters" })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Unsupported 1" }));
    expect(screen.getByRole("button", { name: "Unsupported 1" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(lineRows()).toHaveLength(1);
    expect(lineRows()[0]).toHaveTextContent("FG-004");
    expect(screen.getByText("1 of 10 lines")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Clear Filters" }));
    expect(lineRows()).toHaveLength(10);
    expect(screen.getByText("10 of 10 lines")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Unsupported 1" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("V4: filtering to Compliance or Control shows only those lines, and Clear Filters restores them", async () => {
    const { user } = open(designState());
    await ready();
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Filter by gap type" }),
      "Compliance or Control",
    );
    expect(lineRows()).toHaveLength(1);
    expect(lineRows()[0]).toHaveTextContent("FG-002");
    await user.click(screen.getByRole("button", { name: "Clear Filters" }));
    expect(lineRows()).toHaveLength(10);
  });

  it("the gap types include Migration Blocker, and the search finds a line by its words", async () => {
    const { user } = open(designState());
    await ready();
    const select = screen.getByRole("combobox", { name: "Filter by gap type" });
    expect(
      within(select)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual([
      "All Gap Types",
      "Process",
      "Compliance or Control",
      "Feature",
      "Migration Blocker",
      "None",
    ]);
    await user.type(screen.getByRole("textbox", { name: "Search lines" }), "requirement 003");
    expect(lineRows()).toHaveLength(1);
    expect(lineRows()[0]).toHaveTextContent("FG-003");
  });

  it("an edited line says Edited, and a line a verifier turned down says what was proposed and why", async () => {
    open(
      designState({
        lines: [
          designLine(1, { edited: true }),
          designLine(2, {
            disposition: "Not Evidenced",
            gap_type: "Feature",
            target_source: null,
            target_units: [],
            proposed_disposition: "Unsupported",
            rejected_reason: "Unsupported needs a quote from the target documents.",
          }),
        ],
      }),
    );
    await ready();
    expect(within(lineRows()[0] as HTMLElement).getByText("Edited")).toBeInTheDocument();
    expect(lineRows()[1]).toHaveTextContent(
      "The model proposed Unsupported; it was not kept: Unsupported needs a quote from the target documents.",
    );
  });

  it("DSV-20: a partial search says so in the note and on each Not Evidenced line", async () => {
    open(
      designState({
        search_partial: true,
        lines: [
          designLine(1, {
            disposition: "Not Evidenced",
            gap_type: "Feature",
            target_source: null,
            target_units: [],
            search_partial: true,
          }),
        ],
      }),
    );
    await ready();
    expect(
      screen.getByText(
        /The search of the target documents was partial, so a Not Evidenced line does not mean the documents are silent\./,
      ),
    ).toBeInTheDocument();
    expect(within(lineRows()[0] as HTMLElement).getByText("Partial search")).toBeInTheDocument();
  });

  it("FND-17: the fit-gap tab passes axe, with and without a line chosen", async () => {
    const { container, user } = open(designState());
    await ready();
    await expectNoAxeViolations(container, { wholePage: true });
    await user.click(screen.getByRole("button", { name: "Select FG-002" }));
    await screen.findByRole("textbox", { name: "Requirement" });
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("V4, S-F5, DSV-13 to DSV-15: a line's Details", () => {
  async function openLine(state = designState()) {
    const view = open(state);
    await ready();
    await view.user.click(screen.getByRole("button", { name: "Select FG-002" }));
    const panel = screen.getByRole("complementary");
    await within(panel).findByRole("textbox", { name: "Requirement" });
    return { ...view, panel };
  }

  it("opens in the right-hand panel, titled with both ids and the description", async () => {
    const { panel } = await openLine();
    expect(within(panel).getByText("FG-002 / REQ-002")).toBeInTheDocument();
    expect(within(panel).getAllByText("Synthetic requirement 002").length).toBeGreaterThan(0);
    expect(within(panel).getByRole("textbox", { name: "Requirement" })).toHaveValue(
      "Synthetic requirement 002",
    );
    expect(within(panel).getByRole("combobox", { name: "Disposition" })).toHaveValue(
      "Configurable",
    );
    expect(within(panel).getByRole("combobox", { name: "Gap Type" })).toHaveValue(
      "Compliance or Control",
    );
    const must = within(panel).getByRole("combobox", { name: "Must-Have" });
    expect(
      within(must)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["Yes (proposed)", "No (proposed)", "Not recorded"]);
    expect(
      within(panel).getByRole("combobox", { name: "Disposition" }).querySelectorAll("option"),
    ).toHaveLength(5);
  });

  it("shows the evidence, where it sits, the steps, what the sources say and the history", async () => {
    const { panel } = await openLine();
    expect(within(panel).getByRole("heading", { name: "Evidence" })).toBeInTheDocument();
    expect(
      within(panel).getByText(/A mandatory field can be added to a permit type\./),
    ).toBeInTheDocument();
    expect(within(panel).getByText("T1, page 12")).toBeInTheDocument();
    expect(
      within(panel).getByText("As-is: Gas levels are recorded before issue (ST-06)"),
    ).toBeInTheDocument();
    expect(within(panel).getByText("1.1 Plan the work")).toBeInTheDocument();
    expect(within(panel).getByText("Evidenced")).toBeInTheDocument();
    expect(within(panel).getByText("Record gas levels before issue")).toBeInTheDocument();
    expect(within(panel).getByText("Gas levels are recorded before issue.")).toBeInTheDocument();
    expect(within(panel).getByText("Nothing has been done to this line yet.")).toBeInTheDocument();
    // no Question to Ask or Reading when the line has none
    expect(within(panel).queryByRole("heading", { name: "Question to Ask" })).toBeNull();
    expect(within(panel).queryByRole("heading", { name: "Reading" })).toBeNull();
  });

  it("says Not recorded for evidence, places, steps and sources that are not there", async () => {
    const view = open(designState());
    view.getLineDetails.mockResolvedValue(
      lineDetails(
        designLine(5, {
          disposition: null,
          gap_type: null,
          target_units: [],
          question: "Which target page covers it?",
        }),
        {
          where_it_sits: [],
          steps: [],
          sources_say: [],
          as_is: null,
          citable: [],
        },
      ),
    );
    await ready();
    await view.user.click(screen.getByRole("button", { name: "Select FG-005" }));
    const panel = screen.getByRole("complementary");
    await within(panel).findByRole("textbox", { name: "Requirement" });
    for (const heading of [
      "Evidence",
      "Where It Sits",
      "Steps That Support It",
      "What the Sources Say",
    ]) {
      const section = within(panel).getByRole("heading", { name: heading });
      expect(section.nextElementSibling).toHaveTextContent("Not recorded");
    }
    expect(within(panel).getByText("As-is: Not recorded")).toBeInTheDocument();
    expect(within(panel).getByRole("combobox", { name: "Disposition" })).toHaveValue("");
    expect(within(panel).getByRole("heading", { name: "Question to Ask" })).toBeInTheDocument();
    expect(within(panel).getByText("Which target page covers it?")).toBeInTheDocument();
  });

  it("S-F5: Save Changes needs a reason, sends only what changed, and the change is logged", async () => {
    const { user, panel, editLine, getDesign } = await openLine();
    const saved = lineDetails(
      designLine(2, { disposition: "Local Process Change", gap_type: "Process", edited: true }),
      {
        history: [
          {
            at: "2026-11-22T11:00:00Z",
            actor: "local",
            action: "edit",
            note: "The guide says so.",
            changes: ["fit_gap"],
          },
        ],
      },
    );
    editLine.mockResolvedValue(saved);
    const save = within(panel).getByRole("button", { name: "Save Changes" });
    expect(save).toBeDisabled();
    await user.selectOptions(
      within(panel).getByRole("combobox", { name: "Disposition" }),
      "Local Process Change",
    );
    expect(save).toBeDisabled();
    await user.type(within(panel).getByRole("textbox", { name: /Reason/ }), "The guide says so.");
    expect(save).toBeEnabled();
    getDesign.mockClear();
    await user.click(save);
    expect(editLine).toHaveBeenCalledWith(ID, "REQ-002", {
      reason: "The guide says so.",
      disposition: "Local Process Change",
    });
    await waitFor(() => expect(toasts()).toHaveTextContent("FG-002 and REQ-002 saved."));
    await waitFor(() => expect(getDesign).toHaveBeenCalled());
    // the original proposal is in the history, in words
    expect(await within(panel).findByText(/Edited/, { selector: "strong" })).toBeInTheDocument();
    expect(
      within(panel).getByText(/Reason: The guide says so\. \(changed: Fit-gap line\)/),
    ).toBeInTheDocument();
  });

  it("DSV-10: a refusal is shown in the panel in the backend's own sentence, and nothing is saved", async () => {
    const { user, panel, editLine } = await openLine();
    editLine.mockRejectedValue(
      refusal("Unsupported needs a quote from the target documents. Nothing was changed."),
    );
    await user.selectOptions(
      within(panel).getByRole("combobox", { name: "Disposition" }),
      "Unsupported",
    );
    await user.type(within(panel).getByRole("textbox", { name: /Reason/ }), "No quote yet.");
    await user.click(within(panel).getByRole("button", { name: "Save Changes" }));
    const alert = await within(panel).findByRole("alert");
    expect(alert).toHaveTextContent("Nothing was changed");
    expect(alert).toHaveTextContent(
      "Unsupported needs a quote from the target documents. Nothing was changed.",
    );
  });

  it("DSV-14: choosing a disposition that cites evidence offers the target units and the words that show it", async () => {
    const { user, panel, editLine } = await openLine();
    editLine.mockResolvedValue(lineDetails(designLine(2)));
    expect(within(panel).queryByRole("combobox", { name: "Cite target unit" })).toBeNull();
    await user.selectOptions(
      within(panel).getByRole("combobox", { name: "Disposition" }),
      "Unsupported",
    );
    const cite = within(panel).getByRole("combobox", { name: "Cite target unit" });
    expect(
      within(cite)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["Not chosen", "TU-001: T1, page 12", "TU-002: T1, page 15"]);
    await user.selectOptions(cite, "TU-002");
    await user.type(
      within(panel).getByRole("textbox", { name: "Words that show it" }),
      "cannot, does not",
    );
    await user.type(
      within(panel).getByRole("textbox", { name: /Reason/ }),
      "The guide says it cannot.",
    );
    await user.click(within(panel).getByRole("button", { name: "Save Changes" }));
    expect(editLine).toHaveBeenCalledWith(ID, "REQ-002", {
      reason: "The guide says it cannot.",
      disposition: "Unsupported",
      cite_unit_ids: ["TU-002"],
      trigger_words: ["cannot", "does not"],
    });
  });

  it("the requirement text and Must-Have can be changed too", async () => {
    const { user, panel, editLine } = await openLine();
    editLine.mockResolvedValue(lineDetails(designLine(2)));
    const text = within(panel).getByRole("textbox", { name: "Requirement" });
    await user.clear(text);
    await user.type(text, "A reworded requirement");
    await user.selectOptions(
      within(panel).getByRole("combobox", { name: "Must-Have" }),
      "Yes (proposed)",
    );
    await user.type(within(panel).getByRole("textbox", { name: /Reason/ }), "Reworded.");
    await user.click(within(panel).getByRole("button", { name: "Save Changes" }));
    expect(editLine).toHaveBeenCalledWith(ID, "REQ-002", {
      reason: "Reworded.",
      description: "A reworded requirement",
      must_have: "yes",
    });
  });

  it("DSV-15: Delete asks first, in the panel, and Keep leaves the line as it was", async () => {
    const { user, panel, deleteRequirement } = await openLine();
    await user.click(within(panel).getByRole("button", { name: "Delete" }));
    expect(
      within(panel).getByText("Delete FG-002 and REQ-002?", { exact: false }),
    ).toBeInTheDocument();
    expect(
      within(panel).getByText("This removes the requirement and its fit-gap line."),
    ).toBeInTheDocument();
    await user.click(within(panel).getByRole("button", { name: "Keep" }));
    expect(deleteRequirement).not.toHaveBeenCalled();
    expect(
      within(panel).queryByText("This removes the requirement and its fit-gap line."),
    ).toBeNull();
    expect(lineRows()).toHaveLength(10);
  });

  it("DSV-15: confirming Delete removes the requirement and its line", async () => {
    const { user, panel, deleteRequirement } = await openLine();
    deleteRequirement.mockResolvedValue(
      designState({ lines: tenLines().filter((line) => line.req_id !== "REQ-002") }),
    );
    await user.click(within(panel).getByRole("button", { name: "Delete" }));
    await user.type(
      within(panel).getByRole("textbox", { name: "Reason (optional)" }),
      "A duplicate.",
    );
    await user.click(within(panel).getByRole("button", { name: "Delete" }));
    expect(deleteRequirement).toHaveBeenCalledWith(ID, "REQ-002", "A duplicate.");
    await waitFor(() => expect(lineRows()).toHaveLength(9));
    expect(screen.queryByText("FG-002")).toBeNull();
    await waitFor(() => expect(toasts()).toHaveTextContent("FG-002 and REQ-002 deleted."));
  });

  it("a confirmed version is read-only in the panel, and says why", async () => {
    const { panel } = await openLine(confirmedState());
    expect(within(panel).getByText(/Version 0.1 is confirmed and frozen/)).toBeInTheDocument();
    for (const name of ["Requirement", "Disposition", "Gap Type", "Must-Have"]) {
      expect(
        within(panel).getByRole(name === "Requirement" ? "textbox" : "combobox", { name }),
      ).toBeDisabled();
    }
    expect(within(panel).getByRole("button", { name: "Save Changes" })).toBeDisabled();
    expect(within(panel).getByRole("button", { name: "Delete" })).toBeDisabled();
  });

  it("the details that cannot be loaded say so with Retry", async () => {
    const view = open(designState());
    view.getLineDetails.mockRejectedValueOnce(new Error("The details could not be read."));
    await ready();
    await view.user.click(screen.getByRole("button", { name: "Select FG-002" }));
    const panel = screen.getByRole("complementary");
    expect(await within(panel).findByRole("alert")).toHaveTextContent(
      "The details could not be read.",
    );
    await view.user.click(within(panel).getByRole("button", { name: "Retry" }));
    expect(await within(panel).findByRole("textbox", { name: "Requirement" })).toBeInTheDocument();
  });
});

// --- V5: requirements -------------------------------------------------------------------------

describe("V5, DSV-12, DSV-16, DSV-21: the Requirements tab", () => {
  async function openRequirements(state = designState()) {
    const view = open(state);
    await ready();
    await view.user.click(screen.getByRole("tab", { name: "Requirements" }));
    return view;
  }

  it("V5: 10 requirements and 4 with a disposition are shown apart", async () => {
    await openRequirements();
    expect(screen.getByText("10 requirements, 4 with a disposition")).toBeInTheDocument();
  });

  it("shows the columns of the prototype, the note under the table and the same amber note", async () => {
    await openRequirements();
    const table = screen.getByRole("table", { name: "Requirements" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => h.textContent),
    ).toEqual([
      "Requirement",
      "Description",
      "Today (As-Is)",
      "Needed (Target)",
      "Must-Have",
      "Fit-Gap",
    ]);
    const first = within(table).getAllByRole("row")[1] as HTMLElement;
    expect(first).toHaveTextContent("REQ-001");
    expect(first).toHaveTextContent("Synthetic rule words 001.");
    expect(first).toHaveTextContent("A synthetic neutral need 001.");
    expect(first).toHaveTextContent("No (proposed)");
    expect(first).toHaveTextContent("FG-001");
    expect(
      screen.getByText("Must-have is proposed until the client defines it."),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Fit-gap for Example Vendor/)).toBeNull();
  });

  it("FND-06: Today and Needed that are not recorded say Not recorded", async () => {
    await openRequirements(
      designState({
        lines: [
          designLine(1, {
            today: null,
            needed: null,
            must_have: null,
            must_have_word: "Not recorded",
          }),
        ],
      }),
    );
    const row = within(screen.getByRole("table", { name: "Requirements" })).getAllByRole(
      "row",
    )[1] as HTMLElement;
    expect(within(row).getAllByText("Not recorded")).toHaveLength(3);
  });

  it("the Must-Have select splits the requirements, and Clear Filters restores them", async () => {
    const view = await openRequirements();
    const rows = () =>
      within(screen.getByRole("table", { name: "Requirements" }))
        .getAllByRole("row")
        .slice(1);
    await view.user.selectOptions(
      screen.getByRole("combobox", { name: "Filter by Must-Have" }),
      "Must-Have",
    );
    expect(rows()).toHaveLength(1);
    expect(rows()[0]).toHaveTextContent("REQ-004");
    expect(screen.getByText("1 of 10 requirements, 4 with a disposition")).toBeInTheDocument();
    await view.user.click(screen.getByRole("button", { name: "Clear Filters" }));
    expect(rows()).toHaveLength(10);
  });

  it("DSV-16: choosing a requirement opens the same Details, with its rule as the source", async () => {
    const view = await openRequirements();
    await view.user.click(screen.getByRole("button", { name: "Select REQ-003" }));
    const panel = screen.getByRole("complementary");
    expect(await within(panel).findByText("FG-003 / REQ-003")).toBeInTheDocument();
    expect(await within(panel).findByText("SD-3")).toBeInTheDocument();
  });

  it("the empty state says what makes requirements, on both tabs", async () => {
    open(designState({ lines: [] }));
    await ready();
    const text =
      "No requirements yet. Requirements are made from rules: open Roles and RACI in Discover, choose a rule and select Send to Requirements.";
    expect(
      within(screen.getByRole("tabpanel", { name: "Fit-Gap" })).getByText(text),
    ).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("tab", { name: "Requirements" }));
    expect(
      within(screen.getByRole("tabpanel", { name: "Requirements" })).getByText(text),
    ).toBeInTheDocument();
    expect(screen.getByText("0 requirements, 0 with a disposition")).toBeInTheDocument();
  });

  it("FND-17: the requirements tab passes axe", async () => {
    const view = await openRequirements();
    await expectNoAxeViolations(view.container, { wholePage: true });
  });
});

// --- V6: the gate -----------------------------------------------------------------------------

describe("V6, DSV-19, DSV-23: the foot and the gate", () => {
  it("is blocked while a Must-Have has no recorded disposition, and names the requirement", async () => {
    open(designState());
    await ready();
    expect(
      screen.getByText(
        "Fit-gap drafted: 10 lines. REQ-004 is a Must-Have with no recorded disposition.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirm Fit-Gap" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Continue to Decide" })).toBeNull();
  });

  it("DSV-23: the sampled review says 0 lines read and Reviewer agreement: Not recorded, selected by code", async () => {
    open(
      designState({
        sample: {
          line_ids: ["FG-001", "FG-004"],
          selected_at: "2026-11-22T10:00:00Z",
          rule: "every fifth line",
          agreement: "Not recorded",
          read: 0,
        },
      }),
    );
    await ready();
    expect(
      screen.getByText(
        /Sampled review: 0 of 2 lines read\. Reviewer agreement: Not recorded\. Selected by code\./,
      ),
    ).toBeInTheDocument();
  });

  it("confirms when the gate is open, freezes the version and says so", async () => {
    const { user, confirmFitgap } = open(
      designState({ gate: { can_confirm: true, blocker: null, must_have_open: [] } }),
    );
    confirmFitgap.mockResolvedValue(confirmedState());
    await ready();
    const button = screen.getByRole("button", { name: "Confirm Fit-Gap" });
    expect(button).toBeEnabled();
    await user.click(button);
    expect(confirmFitgap).toHaveBeenCalledWith(ID);
    await waitFor(() =>
      expect(toasts()).toHaveTextContent("Fit-gap confirmed. Version 0.1 is frozen."),
    );
    expect(screen.queryByRole("button", { name: "Confirm Fit-Gap" })).toBeNull();
    expect(screen.getByRole("button", { name: "Continue to Decide" })).toBeInTheDocument();
    expect(
      screen.getByText("Fit-gap confirmed. Version 0.1 is frozen.", { selector: "span" }),
    ).toBeInTheDocument();
  });

  it("UIR-01, UIR-03: the confirm toast closes by itself after ten seconds", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const { confirmFitgap } = open(
        designState({ gate: { can_confirm: true, blocker: null, must_have_open: [] } }),
      );
      confirmFitgap.mockResolvedValue(confirmedState());
      await ready();
      screen.getByRole("button", { name: "Confirm Fit-Gap" }).click();
      await waitFor(() =>
        expect(toasts()).toHaveTextContent("Fit-gap confirmed. Version 0.1 is frozen."),
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(10_500);
      });
      expect(toasts()).not.toHaveTextContent("Fit-gap confirmed. Version 0.1 is frozen.");
    } finally {
      vi.useRealTimers();
    }
  });

  it("UIR-01, UIR-03: the confirm toast has a Dismiss button that closes it", async () => {
    const { user, confirmFitgap } = open(
      designState({ gate: { can_confirm: true, blocker: null, must_have_open: [] } }),
    );
    confirmFitgap.mockResolvedValue(confirmedState());
    await ready();
    await user.click(screen.getByRole("button", { name: "Confirm Fit-Gap" }));
    await waitFor(() =>
      expect(toasts()).toHaveTextContent("Fit-gap confirmed. Version 0.1 is frozen."),
    );
    await user.click(within(toasts()).getByRole("button", { name: "Dismiss" }));
    expect(toasts()).not.toHaveTextContent("Fit-gap confirmed. Version 0.1 is frozen.");
  });

  it("UIR-04: the chip sits at the right end of the tab strip, not in the phase header", async () => {
    open(confirmedState());
    await ready();
    const chip = within(main()).getByText("Confirmed, Version 0.1");
    const tablist = screen.getByRole("tablist", { name: "Fit-gap and requirements" });
    expect(tablist.nextElementSibling).toContainElement(chip);
    const phaseHeader = screen
      .getByRole("heading", { level: 1, name: "Design and Validate" })
      .closest("header");
    if (phaseHeader === null) throw new Error("The phase header was not found.");
    expect(within(phaseHeader).queryByText("Confirmed, Version 0.1")).toBeNull();
    // the chip is named by its group, and is green when confirmed
    expect(screen.getByRole("group", { name: "State of the fit-gap" })).toContainElement(chip);
    expect(chip.className).toContain("green");
  });

  it("UIR-04: while the fit-gap is open the chip is purple, and it stays on the Requirements tab", async () => {
    const { user } = open(designState());
    await ready();
    const chip = within(main()).getByText("In Progress");
    expect(chip.className).toContain("purple");
    await user.click(screen.getByRole("tab", { name: "Requirements" }));
    expect(within(main()).getByText("In Progress")).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "State of the fit-gap" })).toHaveTextContent(
      "In Progress",
    );
  });

  it("a refusal to confirm is shown with the backend's reason", async () => {
    const { user, confirmFitgap } = open(
      designState({ gate: { can_confirm: true, blocker: null, must_have_open: [] } }),
    );
    confirmFitgap.mockRejectedValue(refusal("A run is going."));
    await ready();
    await user.click(screen.getByRole("button", { name: "Confirm Fit-Gap" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("A run is going.");
  });

  it("A4, spec 06 5.5 Approved: a confirmed version says it is frozen and offers Open Version 0.2", async () => {
    const { user, openNextDesignVersion } = open(confirmedState());
    openNextDesignVersion.mockResolvedValue(
      designState({
        phase: { ...designState().phase, chip: "Draft, Version 0.2", version: "0.2", draft: "0.2" },
      }),
    );
    await ready();
    expect(within(main()).getByText("Confirmed, Version 0.1")).toBeInTheDocument();
    // The foot says it is frozen and holds Open Version; nothing sits above the table: no standing
    // success box (UIR-01, UIR-03), and the chip is green at the end of the tab strip.
    expect(
      within(main())
        .queryAllByRole("status")
        .filter((node) => /frozen|approved|confirmed/i.test(node.textContent ?? "")),
    ).toEqual([]);
    expect(within(main()).getByText("Confirmed, Version 0.1").className).toContain("green");
    expect(screen.getByText("Fit-gap confirmed. Version 0.1 is frozen.")).toBeInTheDocument();
    expect(screen.queryByText(/Version 0.1 is confirmed and frozen/)).toBeNull();
    await user.click(screen.getByRole("button", { name: "Open Version 0.2" }));
    expect(openNextDesignVersion).toHaveBeenCalledWith(ID);
    await waitFor(() =>
      expect(toasts()).toHaveTextContent("Version 0.2 is open. Version 0.1 stays frozen."),
    );
    expect(within(main()).getByText("Draft, Version 0.2")).toBeInTheDocument();
    expect(screen.queryByText(/Version 0.1 is confirmed and frozen/)).toBeNull();
    expect(screen.getByRole("button", { name: "Confirm Fit-Gap" })).toBeInTheDocument();
  });

  it("M8b, DLV-05: the header Download follows the tab: Fit-Gap, then Requirements", async () => {
    stubDeliverables({
      deliverables: deliverablesState([
        deliverableRow("fitgap", {
          exists: true,
          ready: true,
          reason: null,
          formats: [{ id: "xlsx", label: "Excel Workbook (.xlsx)" }],
        }),
        deliverableRow("requirements", {
          exists: true,
          ready: true,
          reason: null,
          formats: [
            { id: "xlsx", label: "Excel Workbook (.xlsx)" },
            { id: "docx", label: "Word Document (.docx)" },
          ],
        }),
      ]),
    });
    const { user } = open(confirmedState());
    await ready();
    await user.click(await screen.findByRole("button", { name: "Download" }));
    expect(screen.getByRole("menu", { name: "Fit-Gap Analysis" })).toBeInTheDocument();
    await user.keyboard("{Escape}");
    await user.click(screen.getByRole("tab", { name: "Requirements" }));
    await user.click(await screen.findByRole("button", { name: "Download" }));
    expect(screen.getByRole("menu", { name: "Requirements" })).toBeInTheDocument();
  });

  it("Continue to Decide goes to Decide", async () => {
    const { user } = open(confirmedState());
    await ready();
    await user.click(screen.getByRole("button", { name: "Continue to Decide" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Decide" })).toBeInTheDocument();
  });

  it("Retry is in the foot while the backend says it can start again", async () => {
    const { user, runFitgap } = open(designState({ can_retry: true }));
    runFitgap.mockResolvedValue(designState({ run_kind: "fitgap", run: designRun() }));
    await ready();
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(runFitgap).toHaveBeenCalledWith(ID, undefined);
  });
});

// --- the steps of the header ------------------------------------------------------------------

describe("FND-03: the steps of the header", () => {
  it("a finished step goes back to its screen, and the fit-gap can be reached again from them", async () => {
    const { user } = open(designState());
    await ready();
    await user.click(screen.getByRole("button", { name: /Target Documents/ }));
    expect(
      screen.getByRole("heading", { level: 2, name: /Add Documents for/ }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Fit-Gap and Requirements/ }));
    expect(screen.getByRole("tab", { name: "Fit-Gap" })).toBeInTheDocument();
  });

  it("opens on the documents when there is a target and no fit-gap yet", async () => {
    open(documentsStepState());
    await ready();
    const steps = within(screen.getByRole("navigation", { name: "Steps in Design and Validate" }));
    expect(steps.getByText("Target Documents").closest("li")).toHaveAttribute(
      "aria-current",
      "step",
    );
    expect(steps.getByText("Target Solution").closest("li")).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("button", { name: /Target Solution/ })).toBeInTheDocument();
  });

  it("the Help panel says something for each step", async () => {
    const { user } = open(noTargetState());
    await ready();
    await user.click(screen.getByRole("button", { name: /Help/ }));
    expect(screen.getByRole("complementary")).toHaveTextContent("The fit-gap compares today");
  });
});
