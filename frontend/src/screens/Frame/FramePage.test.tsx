// The Frame page of an initiative (spec 04 FRM-09 to FRM-23; stories F1, F2, F4, F5, S-F2, S-F3,
// S-F7, H4, A3 and A4) through the real routes, with the backend and the Frame API stubbed. The
// stage the stored state calls for is the screen: the form, the staged card, the failure, the map
// to review and the frozen baseline. A spy that is reached is always given an answer: a spy with
// none would call the real function and reach for the network. Test data is synthetic.
import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as frameApi from "../../api/frame";
import { ApiError, type FrameState, type MapNode, type MapView } from "../../api/frame";
import { expectNoAxeViolations } from "../../test/axe";
import { discoverState, stubDiscover } from "../../test/discoverFixtures";
import { homeEntry, referenceEntry, response } from "../../test/fixtures";
import {
  confirmedState,
  frameState,
  mapNodes,
  mapView,
  reviewState,
  runView,
  stubFrame,
} from "../../test/frameFixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

const ID = "ini-00000002";
const REF_ID = "ini-00000001";
const ENTRY = homeEntry({
  id: ID,
  name: "Synthetic discovery",
  has_map: false,
  phases: ["current", "todo", "todo", "todo", "todo"],
});

type User = ReturnType<typeof userEvent.setup>;
type Answer = FrameState | ((id: string) => Promise<FrameState>);

/** Render the Frame page of ENTRY, with getFrame answering as asked (before the first read). */
function open(answer: Answer, entries = [ENTRY], id = ID) {
  stubBackend(response(entries));
  const stubs = stubFrame(frameState());
  stubs.getFrame.mockImplementation(
    typeof answer === "function" ? answer : () => Promise.resolve(answer),
  );
  const view = renderApp(`/initiatives/${id}/frame`);
  return { ...stubs, ...view, user: userEvent.setup() };
}

/** The state of the screen, changed in the test as the backend would change it. */
function stateful(first: FrameState) {
  const box = { current: first };
  return { box, read: () => Promise.resolve(box.current) };
}

function mapOf(state: FrameState): MapView {
  if (state.map === null) throw new Error("the state has no map");
  return state.map;
}

const suppliedNodes = (): MapNode[] =>
  mapNodes({
    origin: "supplied",
    status: "supplied",
    basis: "Stated",
    provenance: "Manual",
    why: null,
    source: { kind: "file", ref: "model.xlsx", location: null },
  });

const generatingState = (overrides: Partial<FrameState> = {}) =>
  frameState({ stage: "generating", run: runView(), badge: "live", ...overrides });

const failedState = (overrides: Partial<FrameState> = {}) =>
  frameState({
    stage: "failed",
    badge: "live",
    run: runView({
      status: "failed",
      stages: [
        { name: "Reading what you wrote", status: "done" },
        { name: "Building the map", status: "failed" },
        { name: "Reading the reply", status: "not_run" },
        { name: "Checking the structure", status: "not_run" },
        { name: "Saving the map", status: "not_run" },
      ],
      error: {
        kind: "timeout",
        message: "The model did not answer in time.",
        retryable: true,
        kept: "No map was kept.",
      },
    }),
    ...overrides,
  });

const importedState = (overrides: Partial<FrameState> = {}) =>
  reviewState({
    mode: "import",
    badge: null,
    inputs: null,
    map: mapView({ mode: "imported", framework: null, run_id: null, nodes: suppliedNodes() }),
    ...overrides,
  });

const referenceState = (overrides: Partial<FrameState> = {}) =>
  reviewState({
    name: "SWIFT PTW",
    mode: "import",
    inputs: null,
    reference: true,
    badge: "reference",
    map: mapView({ mode: "reference", framework: null, run_id: null, nodes: suppliedNodes() }),
    ...overrides,
  });

const main = () => screen.getByRole("main");
const toasts = () => screen.getByRole("region", { name: "Notifications" });
const detailsPanel = () =>
  screen.findByRole("complementary", { name: "Details of the selected item" });

/** A tree row's own button, found by the id its name starts with (the toggle's name does not). */
const pick = (id: string) =>
  screen.getByRole("button", { name: (name) => name.startsWith(`${id} `) });

async function select(user: User, id: string) {
  await user.click(
    await screen.findByRole("button", { name: (name) => name.startsWith(`${id} `) }),
  );
  return detailsPanel();
}

async function openChangeMenu(user: User, aside: HTMLElement) {
  await user.click(within(aside).getByRole("button", { name: "Change This Item" }));
  return screen.getByRole("menu", { name: "Change This Item" });
}

async function choose(user: User, aside: HTMLElement, item: string) {
  const menu = await openChangeMenu(user, aside);
  await user.click(within(menu).getByRole("menuitem", { name: item }));
}

const COUNTS = "2 groups, 3 capabilities, 3 sub-capabilities";

describe("H4, F1 The Frame page of an initiative with no map", () => {
  it("H4: it opens the form with what was already entered", async () => {
    open(frameState());
    expect(
      await screen.findByRole("heading", { level: 1, name: "New Initiative" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Initiative Name (required)")).toHaveValue("Synthetic discovery");
    expect(screen.getByLabelText("Industry (required)")).toHaveValue("Insurance");
    expect(screen.getByLabelText("What the Exercise Is About (required)")).toHaveValue(
      "Understand how loans are requested.",
    );
    expect(screen.getByRole("button", { name: "Remove Borrower" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Remove Turnaround" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate Capability Map" })).toBeEnabled();
  });

  it("H4: an import that was started comes back in Import mode", async () => {
    open(frameState({ mode: "import", inputs: null }));
    expect(await screen.findByRole("button", { name: "I Already Have One" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("group", { name: "Add Your Capability Model" })).toBeInTheDocument();
    expect(screen.getByLabelText("Initiative Name (required)")).toHaveValue("Synthetic discovery");
  });

  it("F1: the phase header says Frame, with no status chip and Describe as the current step", async () => {
    open(frameState());
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    expect(screen.getByRole("heading", { level: 2, name: "Frame" })).toBeInTheDocument();
    expect(screen.queryByText("In Progress")).toBeNull(); // UIR-04
    const steps = within(screen.getByRole("navigation", { name: "Steps in Frame" }));
    expect(steps.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Describe: current",
      "Generate: not reached yet",
      "Review and Confirm: not reached yet",
    ]);
  });

  it("F1, FRM-05: the form is the one on New Initiative: the button holds until it is valid", async () => {
    open(frameState({ inputs: { exercise_about: "", who_for: [], kpis: [], extra_context: "" } }));
    const button = await screen.findByRole("button", { name: "Generate Capability Map" });
    expect(button).toBeDisabled();
    expect(screen.getByText("Describe the exercise to continue.")).toBeInTheDocument();
  });

  it("F2, FRM-09: Generate Capability Map starts the run with the form and reads the state again", async () => {
    const { user, startGeneration, getFrame } = open(frameState());
    startGeneration.mockResolvedValue(runView());
    await user.click(await screen.findByRole("button", { name: "Generate Capability Map" }));
    expect(startGeneration).toHaveBeenCalledExactlyOnceWith(ID, {
      mode: "generate",
      name: "Synthetic discovery",
      industry: "Insurance",
      exercise_about: "Understand how loans are requested.",
      who_for: ["Borrower"],
      kpis: ["Turnaround"],
      extra_context: "",
    });
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2));
  });

  it("S-F7: a refusal of the run is said above the form, with the form kept", async () => {
    const { user, startGeneration } = open(frameState());
    startGeneration.mockRejectedValue(new ApiError("Live AI is switched off.", 409));
    await user.click(await screen.findByRole("button", { name: "Generate Capability Map" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Nothing was saved");
    expect(screen.getByRole("alert")).toHaveTextContent("Live AI is switched off.");
    expect(screen.getByLabelText("Initiative Name (required)")).toHaveValue("Synthetic discovery");
  });

  it("F3, FRM-06: choosing Import Model keeps the workbook on this initiative and reads the state again", async () => {
    const { user, importInto, getFrame, container } = open(frameState());
    vi.spyOn(frameApi, "checkImport").mockResolvedValue({
      ok: true,
      summary: COUNTS,
      counts: { "1": 1, "2": 2, "3": 3, "4": 3 },
      declared: { "1": 1, "2": 2, "3": 3, "4": 3 },
      not_imported: [],
      warnings: [],
      problems: [],
    });
    importInto.mockResolvedValue(importedState());
    await user.click(await screen.findByRole("button", { name: "I Already Have One" }));
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (input === null) throw new Error("the file input is missing");
    const file = new File(["x"], "model.xlsx");
    await user.upload(input, file);
    await user.click(await screen.findByRole("button", { name: "Import Model" }));
    expect(importInto).toHaveBeenCalledExactlyOnceWith(
      ID,
      file,
      "Synthetic discovery",
      "Insurance",
    );
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2));
  });

  it("S-F7: a state that cannot be loaded is said with Retry, and Retry loads it", async () => {
    const answers: (() => Promise<FrameState>)[] = [
      () => Promise.reject(new ApiError("The backend could not be reached.", null)),
      () => Promise.resolve(frameState()),
    ];
    const { user, getFrame } = open(() =>
      (answers.shift() ?? answers[0] ?? (() => Promise.resolve(frameState())))(),
    );
    expect(await screen.findByText("The Frame page could not be loaded")).toBeInTheDocument();
    expect(screen.getByText("The backend could not be reached.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "New Initiative" }),
    ).toBeInTheDocument();
    expect(getFrame).toHaveBeenCalledTimes(2);
  });

  it("S-F7: while the state is on its way the page says it is loading", async () => {
    let release: (state: FrameState) => void = () => undefined;
    open(
      () =>
        new Promise<FrameState>((resolve) => {
          release = resolve;
        }),
    );
    expect(await screen.findByText("Loading the Frame page…")).toBeInTheDocument();
    release(frameState());
    expect(
      await screen.findByRole("heading", { level: 1, name: "New Initiative" }),
    ).toBeInTheDocument();
  });
});

describe("F2, A3 Generating", () => {
  it("F2, FRM-09, FRM-23: the card names the five real steps with Done, In progress and Waiting, and offers Cancel", async () => {
    open(generatingState());
    expect(await screen.findByText("Generating Your Capability Map")).toBeInTheDocument();
    expect(screen.getByText("The map is built in stages, then checked.")).toBeInTheDocument();
    const list = screen.getByRole("list", { name: "Progress of this run" });
    expect(
      within(list)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual([
      "Reading what you wroteDone",
      "2Building the mapIn progress",
      "3Reading the replyWaiting",
      "4Checking the structureWaiting",
      "5Saving the mapWaiting",
    ]);
    expect(screen.getByText("Done")).toBeInTheDocument();
    expect(screen.getByText("In progress")).toBeInTheDocument();
    expect(screen.getAllByText("Waiting")).toHaveLength(3);
    expect(screen.getByRole("button", { name: "Cancel" })).toBeEnabled();
  });

  it("F2: the phase header shows Generate as the current step with Describe done, and no map yet", async () => {
    open(generatingState());
    await screen.findByText("Generating Your Capability Map");
    const steps = within(screen.getByRole("navigation", { name: "Steps in Frame" }));
    expect(steps.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Describe: done",
      "Generate: current",
      "Review and Confirm: not reached yet",
    ]);
    // while it runs, Describe is not a way back
    expect(steps.queryByRole("button")).toBeNull();
    expect(screen.queryByText("In Progress")).toBeNull(); // UIR-04: no map yet, so no status chip
    expect(screen.queryByRole("list", { name: "Capability map" })).toBeNull();
    expect(screen.queryByText("This map is a hypothesis.")).toBeNull();
  });

  it("S-F3, A3: a live run carries no badge (Live badge removed, 23 Nov 2026) and never says it is replaying a recorded run", async () => {
    open(generatingState());
    await screen.findByText("Generating Your Capability Map");
    expect(within(main()).queryByText("Live")).toBeNull();
    expect(within(main()).queryByText("Reference run")).toBeNull();
    expect(screen.queryByText(/Replaying a recorded run/)).toBeNull();
  });

  it("S-F3: a replayed run shows the Reference run badge and says it is a replay, not Live", async () => {
    open(generatingState({ badge: null, run: runView({ mode: "reference" }) }));
    await screen.findByText("Generating Your Capability Map");
    expect(within(main()).getAllByText("Reference run").length).toBeGreaterThan(0);
    expect(within(main()).queryByText("Live")).toBeNull();
    expect(screen.getByText(/Replaying a recorded run\./)).toBeInTheDocument();
  });

  it("F2, FRM-10: Cancel stops the run, reads the state again and returns to the form with the inputs kept", async () => {
    const { box, read } = stateful(generatingState());
    const { user, cancelRun, getFrame } = open(read);
    cancelRun.mockImplementation(async () => {
      box.current = frameState();
      return runView({ status: "cancelled" });
    });
    await user.click(await screen.findByRole("button", { name: "Cancel" }));
    expect(cancelRun).toHaveBeenCalledExactlyOnceWith(ID, "run-0001");
    expect(
      await screen.findByRole("heading", { level: 1, name: "New Initiative" }),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("What the Exercise Is About (required)")).toHaveValue(
      "Understand how loans are requested.",
    );
    expect(screen.getByRole("button", { name: "Remove Borrower" })).toBeInTheDocument();
    expect(getFrame.mock.calls.length).toBeGreaterThanOrEqual(2);
    // the order: the run was asked to stop first, the state was read after it
    const stopped = cancelRun.mock.invocationCallOrder[0] ?? 0;
    const readAfter = getFrame.mock.invocationCallOrder[1] ?? 0;
    expect(stopped).toBeLessThan(readAfter);
  });

  it("F2, FRM-10: a toast says Cancelled generation. when the state goes from generating to describe", async () => {
    const { box, read } = stateful(generatingState());
    const { user, cancelRun } = open(read);
    cancelRun.mockImplementation(async () => {
      box.current = frameState();
      return runView({ status: "cancelled" });
    });
    expect(screen.queryByText("Cancelled generation.")).toBeNull();
    await user.click(await screen.findByRole("button", { name: "Cancel" }));
    expect(await within(toasts()).findByText("Cancelled generation.")).toBeInTheDocument();
  });

  it("F2: no toast is shown when the form is simply opened", async () => {
    open(frameState());
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    expect(screen.queryByText("Cancelled generation.")).toBeNull();
  });

  it("A3, S-F7: if the run ended in the instant before Cancel, the refusal is dropped and the state is read again", async () => {
    const { box, read } = stateful(generatingState());
    const { user, cancelRun, getFrame } = open(read);
    cancelRun.mockImplementation(async () => {
      box.current = reviewState();
      throw new ApiError("The run has already ended.", 409);
    });
    await user.click(await screen.findByRole("button", { name: "Cancel" }));
    expect(await screen.findByText("This map is a hypothesis.")).toBeInTheDocument();
    expect(getFrame).toHaveBeenCalledTimes(2);
    expect(screen.queryByText("The run has already ended.")).toBeNull();
  });

  it("A3, S-F7: while it runs the state is asked for again about once a second, and the screen follows it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const second = generatingState({
      run: runView({
        stages: [
          { name: "Reading what you wrote", status: "done" },
          { name: "Building the map", status: "done" },
          { name: "Reading the reply", status: "in_progress" },
          { name: "Checking the structure", status: "waiting" },
          { name: "Saving the map", status: "waiting" },
        ],
      }),
    });
    const answers = [generatingState(), second, reviewState()];
    const { getFrame } = open(() => Promise.resolve(answers.shift() ?? reviewState()));
    expect(await screen.findByText("Generating Your Capability Map")).toBeInTheDocument();
    expect(getFrame).toHaveBeenCalledTimes(1);
    expect(screen.getAllByText("Waiting")).toHaveLength(3);

    // a second later it asks again, and the new stage word is on screen
    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2), { timeout: 3000 });
    await waitFor(() => expect(screen.getAllByText("Waiting")).toHaveLength(2), { timeout: 3000 });
    expect(screen.getAllByText("Done")).toHaveLength(2);

    // and again; this time the map is ready, so the review replaces the card
    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    expect(
      await screen.findByText("This map is a hypothesis.", {}, { timeout: 3000 }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Generating Your Capability Map")).toBeNull();
    expect(getFrame).toHaveBeenCalledTimes(3);

    // it stops asking once the run is over
    await act(async () => {
      vi.advanceTimersByTime(3000);
    });
    expect(getFrame).toHaveBeenCalledTimes(3);
  });

  it("A3: a run that is being cancelled says so and does not offer Cancel again", async () => {
    open(generatingState({ run: runView({ status: "cancelling" }) }));
    const button = await screen.findByRole("button", { name: "Cancelling…" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(screen.getByText(/Stopping at the next safe point\./)).toBeInTheDocument();
  });
});

describe("A4, S-F7 A run that failed", () => {
  it("A4, S-F7: it names what failed and what was kept, shows no map and offers Retry", async () => {
    open(failedState());
    expect(await screen.findByText("This run failed")).toBeInTheDocument();
    expect(
      screen.getByText("The model did not answer in time. No map was kept."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeEnabled();
    expect(screen.getByText("Failed")).toBeInTheDocument();
    expect(screen.getAllByText("Not run")).toHaveLength(3);
    // nothing is shown as complete
    expect(screen.queryByRole("list", { name: "Capability map" })).toBeNull();
    expect(screen.queryByText("This map is a hypothesis.")).toBeNull();
    expect(screen.queryByRole("button", { name: "Confirm as Baseline" })).toBeNull();
    // there is no run to cancel
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
  });

  it("A4: a failure that a repeat may not fix says so beside what was kept", async () => {
    open(
      failedState({
        run: runView({
          status: "failed",
          error: {
            kind: "auth",
            message: "The key was refused.",
            retryable: false,
            kept: "No map was kept.",
          },
        }),
      }),
    );
    expect(
      await screen.findByText(
        "The key was refused. No map was kept. A repeat may fail the same way until the cause is fixed.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });

  it("A4, F2: Retry starts the run again with the inputs that were kept, then reads the state again", async () => {
    const { user, startGeneration, getFrame } = open(failedState());
    startGeneration.mockResolvedValue(runView());
    await user.click(await screen.findByRole("button", { name: "Retry" }));
    expect(startGeneration).toHaveBeenCalledExactlyOnceWith(ID, {
      mode: "generate",
      name: "Synthetic discovery",
      industry: "Insurance",
      exercise_about: "Understand how loans are requested.",
      who_for: ["Borrower"],
      kpis: ["Turnaround"],
      extra_context: "",
    });
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2));
  });

  it("A4, S-F7: a Retry that is refused says so above the card and the failure stays", async () => {
    const { user, startGeneration } = open(failedState());
    startGeneration.mockRejectedValue(new ApiError("Live AI is switched off.", 409));
    await user.click(await screen.findByRole("button", { name: "Retry" }));
    const banner = await screen.findByText("The map was not started again");
    expect(banner.closest('[role="alert"]')).toHaveTextContent("Live AI is switched off.");
    expect(screen.getByText("This run failed")).toBeInTheDocument();
  });

  it("F2, FRM-10: Describe is a button that returns to the form with the inputs kept", async () => {
    const { user } = open(failedState());
    await screen.findByText("This run failed");
    await user.click(screen.getByRole("button", { name: /^Describe/ }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "New Initiative" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("This run failed")).toBeNull();
    expect(screen.getByLabelText("What the Exercise Is About (required)")).toHaveValue(
      "Understand how loans are requested.",
    );
    expect(screen.getByRole("button", { name: "Remove Borrower" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Remove Turnaround" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate Capability Map" })).toBeEnabled();
  });

  it("A4: with the reference initiative loaded, Open reference data opens it, with the Reference run badge and no Live badge", async () => {
    const reference = referenceState();
    const { user } = open(
      (id) => Promise.resolve(id === REF_ID ? reference : failedState()),
      [ENTRY, referenceEntry()],
    );
    await user.click(await screen.findByRole("button", { name: "Open reference data" }));
    expect(await screen.findByText("Supplied model, imported as given.")).toBeInTheDocument();
    expect(within(main()).getByText("Reference run")).toBeInTheDocument();
    expect(within(main()).queryByText("Live")).toBeNull();
    expect(screen.queryByText("BASF-confidential working data; not hosted.")).toBeNull(); // removed on request
  });

  it("A4: with no reference initiative loaded, there is no Open reference data button", async () => {
    open(failedState());
    await screen.findByText("This run failed");
    expect(screen.queryByRole("button", { name: "Open reference data" })).toBeNull();
  });
});

describe("F4 Review the map", () => {
  it("F4, FRM-12, FRM-14: the amber note says the map is a hypothesis, with the counts per level and the checked-by-a-script line", async () => {
    open(reviewState());
    expect(await screen.findByText("This map is a hypothesis.")).toBeInTheDocument();
    expect(
      screen.getByText(
        /It comes from industry knowledge, not from evidence\. Review it, refine it with AI, then confirm it as the baseline\. Discover tests it against your documents\./,
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Capability Map")).toBeInTheDocument();
    expect(screen.getByText(new RegExp(COUNTS))).toBeInTheDocument();
    expect(screen.queryByText(/Counts checked/)).toBeNull(); // removed on request
    expect(screen.getByRole("button", { name: /Refine with AI/ })).toBeInTheDocument();
  });

  it("F4, FRM-22: the framework line says Structured using the named framework, as general knowledge to verify externally", async () => {
    open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    expect(
      screen.getByText(
        /Structured using A public framework: general knowledge, verify externally\./,
      ),
    ).toBeInTheDocument();
  });

  it("F4, FRM-22: with no framework named the line says No recognised framework used, and never invents one", async () => {
    open(
      reviewState({
        map: mapView({
          framework: {
            name: null,
            why: "None fits.",
            basis: "General knowledge",
            verify_externally: true,
          },
        }),
      }),
    );
    await screen.findByText("This map is a hypothesis.");
    expect(screen.getByText(/No recognised framework used\./)).toBeInTheDocument();
    expect(screen.queryByText(/Structured using/)).toBeNull();
  });

  it("F4, FRM-14: the phase header says Map to Confirm with Review and Confirm current, and there is no Download yet", async () => {
    open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    expect(screen.getByText("Map to Confirm")).toBeInTheDocument();
    const steps = within(screen.getByRole("navigation", { name: "Steps in Frame" }));
    expect(steps.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Describe: done",
      "Generate: done",
      "Review and Confirm: current",
    ]);
    expect(screen.queryByRole("button", { name: "Download" })).toBeNull();
    expect(
      screen.getByText("Review the map, refine it if needed, then confirm it as the baseline."),
    ).toBeInTheDocument();
  });

  it("F4: a map with no conversation to refine in does not promise Refine with AI", async () => {
    open(reviewState({ chat: null }));
    expect(await screen.findByText("This map is a hypothesis.")).toBeInTheDocument();
    expect(screen.queryByText(/refine it with AI/i)).toBeNull();
    expect(
      screen.getByText("Review the map, then confirm it as the baseline."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Refine with AI/ })).toBeNull();
  });

  it("F4, FRM-14: the top level has no row, and the first group is open with its capabilities under it", async () => {
    open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    const tree = screen.getByRole("list", { name: "Capability map" });
    expect(within(tree).queryByText("Equipment loans")).toBeNull();
    expect(pick("1.1")).toBeInTheDocument();
    expect(pick("1.2")).toBeInTheDocument();
    expect(pick("1.1.1")).toBeInTheDocument();
    expect(pick("1.1.2")).toBeInTheDocument();
    // the second group and the sub-capabilities are closed
    expect(screen.queryByRole("button", { name: (name) => name.startsWith("1.2.1 ") })).toBeNull();
    expect(
      screen.queryByRole("button", { name: (name) => name.startsWith("1.1.1.1 ") }),
    ).toBeNull();
    expect(within(tree).getByText("2 capabilities")).toBeInTheDocument();
  });

  it("F4, FRM-14: Expand All opens every level and Collapse All closes them", async () => {
    const { user } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    for (const id of ["1.1", "1.1.1", "1.1.1.1", "1.1.2", "1.1.2.1", "1.2", "1.2.1", "1.2.1.1"]) {
      expect(pick(id)).toBeInTheDocument();
    }
    expect(screen.getByRole("button", { name: "Collapse Request" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    await user.click(screen.getByRole("button", { name: "Collapse All" }));
    expect(pick("1.1")).toBeInTheDocument();
    expect(pick("1.2")).toBeInTheDocument();
    for (const id of ["1.1.1", "1.1.1.1", "1.1.2", "1.1.2.1", "1.2.1", "1.2.1.1"]) {
      expect(
        screen.queryByRole("button", { name: (name) => name.startsWith(`${id} `) }),
      ).toBeNull();
    }
    expect(screen.getByRole("button", { name: "Expand Request" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });

  it("F4, FRM-15: selecting a node opens the Details panel with where it sits, its status and basis, why it is here and what supports it", async () => {
    const { user } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    expect(
      screen.queryByRole("complementary", { name: "Details of the selected item" }),
    ).toBeNull();
    const aside = await select(user, "1.1.1.1");
    expect(pick("1.1.1.1")).toHaveAttribute("aria-current", "true");
    expect(
      within(aside).getByRole("heading", { level: 2, name: "Note the item" }),
    ).toBeInTheDocument();
    expect(within(aside).getByText("1.1.1.1")).toBeInTheDocument();
    expect(
      within(aside).getByRole("heading", { level: 3, name: "Where It Sits" }),
    ).toBeInTheDocument();
    expect(
      within(aside).getByText(
        "Level 4, sub-capability. Equipment loans / 1.1 Request / 1.1.1 Describe the need / 1.1.1.1 Note the item",
      ),
    ).toBeInTheDocument();
    expect(
      within(aside).getByRole("heading", { level: 3, name: "Status and Basis" }),
    ).toBeInTheDocument();
    expect(
      within(aside).getByText("Status", { selector: "dt" }).nextElementSibling,
    ).toHaveTextContent("Hypothesis");
    expect(
      within(aside).getByText("Basis", { selector: "dt" }).nextElementSibling,
    ).toHaveTextContent("Inferred from industry knowledge. Not from your documents.");
    expect(
      within(aside).getByText("Why It Is Here", { selector: "dt" }).nextElementSibling,
    ).toHaveTextContent("It belongs here.");
    expect(
      within(aside).getByRole("heading", { level: 3, name: "What Supports It" }),
    ).toBeInTheDocument();
    expect(
      within(aside).getByText("None yet. Discover links steps to the map."),
    ).toBeInTheDocument();
  });

  it("F4: selecting another node moves the panel to it", async () => {
    const { user } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    await select(user, "1.1");
    const aside = await select(user, "1.2");
    expect(within(aside).getByRole("heading", { level: 2, name: "Issue" })).toBeInTheDocument();
    expect(
      within(aside).getByText("Level 2, group. Equipment loans / 1.2 Issue"),
    ).toBeInTheDocument();
    expect(pick("1.2")).toHaveAttribute("aria-current", "true");
    expect(pick("1.1")).not.toHaveAttribute("aria-current");
  });

  it("S-F2, F4, FRM-15: a node with no recorded why says Not recorded, not a blank or a dash", async () => {
    const nodes = mapNodes().map((node) => {
      if (node.id === "1.1") return { ...node, why: null };
      // a why that is only spaces is not a recorded reason either
      if (node.id === "1.2") return { ...node, why: "   " };
      return node;
    });
    const { user } = open(reviewState({ map: mapView({ nodes }) }));
    await screen.findByText("This map is a hypothesis.");
    const first = await select(user, "1.1");
    expect(
      within(first).getByText("Why It Is Here", { selector: "dt" }).nextElementSibling,
    ).toHaveTextContent("Not recorded");
    const second = await select(user, "1.2");
    expect(
      within(second).getByText("Why It Is Here", { selector: "dt" }).nextElementSibling,
    ).toHaveTextContent("Not recorded");
    // a node that has one still shows it
    const third = await select(user, "1.1.1");
    expect(
      within(third).getByText("Why It Is Here", { selector: "dt" }).nextElementSibling,
    ).toHaveTextContent("It belongs here.");
  });

  it("S-F2, F4: a supplied model has no reason, and its Details say Not recorded for it", async () => {
    const { user } = open(importedState());
    await screen.findByText("Supplied model, imported as given.");
    const aside = await select(user, "1.1");
    expect(
      within(aside).getByText("Why It Is Here", { selector: "dt" }).nextElementSibling,
    ).toHaveTextContent("Not recorded");
    expect(
      within(aside).getByText("Basis", { selector: "dt" }).nextElementSibling,
    ).toHaveTextContent("Stated in the supplied model.");
  });

  it("F4, DR-6: a supplied map says Supplied model, imported as given, never hypothesis, and its nodes are Supplied", async () => {
    const { user } = open(importedState());
    expect(await screen.findByText("Supplied model, imported as given.")).toBeInTheDocument();
    expect(
      screen.getByText(
        /Review it, then confirm it as the baseline\. Discover tests it against your documents\./,
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(/hypothesis/i)).toBeNull();
    expect(
      screen.queryByText("It comes from industry knowledge, not from evidence.", { exact: false }),
    ).toBeNull();
    expect(screen.queryByText(/Structured using|No recognised framework/)).toBeNull();
    const tree = screen.getByRole("list", { name: "Capability map" });
    expect(within(tree).getAllByText("Supplied").length).toBeGreaterThan(0);
    expect(within(tree).queryByText("Hypothesis")).toBeNull();
    // the counts line has no note under it (removed on request)
    expect(screen.getByText(new RegExp(COUNTS))).toBeInTheDocument();
    expect(screen.queryByText(/Counts (match|checked)/)).toBeNull();
    // and the panel shows the status as Supplied
    const aside = await select(user, "1.1");
    expect(
      within(aside).getByText("Status", { selector: "dt" }).nextElementSibling,
    ).toHaveTextContent("Supplied");
    expect(within(aside).queryByText("Hypothesis")).toBeNull();
  });

  it("F4, DR-6: a generated map's nodes show the Hypothesis chip, and a node a person added shows no origin chip", async () => {
    const nodes = mapNodes().map((node) =>
      node.id === "1.2" ? { ...node, origin: "added" as const, status: "edited" as const } : node,
    );
    open(reviewState({ map: mapView({ nodes }) }));
    await screen.findByText("This map is a hypothesis.");
    expect(within(pick("1.1")).getByText("Hypothesis")).toBeInTheDocument();
    expect(within(pick("1.2")).queryByText("Hypothesis")).toBeNull();
    expect(within(pick("1.2")).getByText("Edited")).toBeInTheDocument();
  });

  it("S-F3, REF-10: the reference initiative shows the Reference run badge and the handling note, as a supplied model", async () => {
    open(referenceState(), [referenceEntry()], REF_ID);
    expect(await screen.findByText("Supplied model, imported as given.")).toBeInTheDocument();
    expect(within(main()).getByText("Reference run")).toBeInTheDocument();
    expect(within(main()).queryByText("Live")).toBeNull();
    expect(screen.queryByText("BASF-confidential working data; not hosted.")).toBeNull(); // removed on request
    expect(screen.queryByText(/Counts checked/)).toBeNull(); // removed on request
  });

  it("S-F3, M4 plan 3.2: the reference Frame screen never carries the generated-map wording", async () => {
    const { user } = open(referenceState(), [referenceEntry()], REF_ID);
    await screen.findByText("Supplied model, imported as given.");
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    expect(screen.queryByText("This map is a hypothesis.")).toBeNull();
    expect(screen.queryByText(/hypothesis/i)).toBeNull();
    expect(screen.queryByText(/industry knowledge/i)).toBeNull();
    expect(screen.queryByText(/generated/i)).toBeNull();
    expect(screen.queryByText("Hypothesis")).toBeNull();
    const aside = await select(user, "1.1.1.1");
    expect(within(aside).queryByText(/Inferred/)).toBeNull();
    expect(within(aside).getByText("Stated in the supplied model.")).toBeInTheDocument();
  });

  it("S-F3: a generated map carries no badge (Live badge removed, 23 Nov 2026), and not Reference run", async () => {
    open(reviewState({ badge: "live" }));
    await screen.findByText("This map is a hypothesis.");
    expect(within(main()).queryByText("Live")).toBeNull();
    expect(within(main()).queryByText("Reference run")).toBeNull();
    expect(screen.queryByText("BASF-confidential working data; not hosted.")).toBeNull();
  });

  it("S-F3: an imported map shows neither badge", async () => {
    open(importedState());
    await screen.findByText("Supplied model, imported as given.");
    expect(within(main()).queryByText("Live")).toBeNull();
    expect(within(main()).queryByText("Reference run")).toBeNull();
    expect(screen.queryByText("BASF-confidential working data; not hosted.")).toBeNull();
  });
});

describe("F5 Confirm the baseline", () => {
  it("F5, FRM-18: Confirm as Baseline confirms, reads the state again and says Baseline confirmed. Version 0.1 is frozen. in a toast", async () => {
    const { box, read } = stateful(reviewState());
    const { user, confirmBaseline, getFrame } = open(read);
    confirmBaseline.mockImplementation(async () => {
      box.current = confirmedState();
      return mapOf(box.current);
    });
    expect(screen.queryByText("Baseline confirmed. Version 0.1 is frozen.")).toBeNull();
    await user.click(await screen.findByRole("button", { name: "Confirm as Baseline" }));
    expect(confirmBaseline).toHaveBeenCalledExactlyOnceWith(ID);
    expect(
      await within(toasts()).findByText("Baseline confirmed. Version 0.1 is frozen."),
    ).toBeInTheDocument();
    expect(getFrame).toHaveBeenCalledTimes(2);
    // the screen is the frozen baseline now
    expect(await screen.findByRole("button", { name: "Continue to Discover" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Confirm as Baseline" })).toBeNull();
    // confirming asked first, then read
    const confirmed = confirmBaseline.mock.invocationCallOrder[0] ?? 0;
    const readAfter = getFrame.mock.invocationCallOrder[1] ?? 0;
    expect(confirmed).toBeLessThan(readAfter);
  });

  it("F5, S-F7: a refused confirm is shown in an error banner, and the map stays to be reviewed", async () => {
    const { user, confirmBaseline } = open(reviewState());
    confirmBaseline.mockRejectedValue(
      new ApiError("The structure check failed: no top level.", 409),
    );
    await user.click(await screen.findByRole("button", { name: "Confirm as Baseline" }));
    const banner = (await screen.findByText("That did not work")).closest('[role="alert"]');
    expect(banner).toHaveTextContent("The structure check failed: no top level.");
    expect(screen.getByRole("button", { name: "Confirm as Baseline" })).toBeEnabled();
    expect(screen.getByText("This map is a hypothesis.")).toBeInTheDocument();
    expect(screen.queryByText("Baseline confirmed. Version 0.1 is frozen.")).toBeNull();
  });

  it("F5: the foot of a map to review is a hint and one primary button, Confirm as Baseline", async () => {
    open(reviewState());
    expect(await screen.findByRole("button", { name: "Confirm as Baseline" })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Continue to Discover" })).toBeNull();
  });

  describe("the frozen baseline", () => {
    it("F5, FRM-18, UIR-01, UIR-04: the chip says Baseline Version 0.1 beside the Capability Map heading, not in the header, and no green box stays on the screen", async () => {
      open(confirmedState());
      const chip = await screen.findByText("Baseline Version 0.1");
      const heading = screen.getByRole("heading", { level: 2, name: "Capability Map" });
      // the same row, the heading first
      expect(chip.parentElement).toBe(heading.parentElement);
      expect(heading.compareDocumentPosition(chip) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
      // not in the phase header
      const phaseHeader = screen
        .getByRole("heading", { level: 1, name: "Frame" })
        .closest("header");
      if (phaseHeader === null) throw new Error("The phase header was not found.");
      expect(within(phaseHeader).queryByText("Baseline Version 0.1")).toBeNull();
      // the confirmation is a toast and nothing else: no green box on a later visit
      expect(screen.queryByText("Baseline confirmed. Version 0.1 is frozen.")).toBeNull();
      expect(screen.queryByText(/A later change creates version/)).toBeNull();
      // the amber note stays as the standing caution: a generated map is still a hypothesis until
      // Discover tests it, and it no longer opens with "Baseline confirmed."
      expect(screen.getByText("This map is a hypothesis.")).toBeInTheDocument();
      expect(screen.queryByText("Baseline confirmed.")).toBeNull();
      expect(
        screen.getByText(
          /It comes from industry knowledge, not from evidence\. Discover tests it against your documents\./,
        ),
      ).toBeInTheDocument();
      expect(screen.queryByText(/Review it/)).toBeNull();
    });

    it("F5, UIR-01, UIR-03: the confirm toast closes by itself after ten seconds", async () => {
      vi.useFakeTimers({ shouldAdvanceTime: true });
      try {
        const { box, read } = stateful(reviewState());
        const { confirmBaseline } = open(read);
        confirmBaseline.mockImplementation(async () => {
          box.current = confirmedState();
          return mapOf(box.current);
        });
        fireEvent.click(await screen.findByRole("button", { name: "Confirm as Baseline" }));
        expect(
          await within(toasts()).findByText("Baseline confirmed. Version 0.1 is frozen."),
        ).toBeInTheDocument();
        await act(async () => {
          await vi.advanceTimersByTimeAsync(10_500);
        });
        expect(
          within(toasts()).queryByText("Baseline confirmed. Version 0.1 is frozen."),
        ).toBeNull();
      } finally {
        vi.useRealTimers();
      }
    });

    it("F5, UIR-01, UIR-03: the confirm toast has a Dismiss button that closes it", async () => {
      const { box, read } = stateful(reviewState());
      const { user, confirmBaseline } = open(read);
      confirmBaseline.mockImplementation(async () => {
        box.current = confirmedState();
        return mapOf(box.current);
      });
      await user.click(await screen.findByRole("button", { name: "Confirm as Baseline" }));
      await within(toasts()).findByText("Baseline confirmed. Version 0.1 is frozen.");
      await user.click(within(toasts()).getByRole("button", { name: "Dismiss" }));
      expect(within(toasts()).queryByText("Baseline confirmed. Version 0.1 is frozen.")).toBeNull();
    });
    it("F5, FRM-18: the phase header has all three steps done and no Refine bar is drawn", async () => {
      open(confirmedState());
      await screen.findByText("Baseline Version 0.1");
      const steps = within(screen.getByRole("navigation", { name: "Steps in Frame" }));
      expect(steps.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
        "Describe: done",
        "Generate: done",
        "Review and Confirm: done",
      ]);
      expect(screen.queryByText(/Refine with AI/)).toBeNull();
      expect(screen.queryByRole("button", { name: /Refine/ })).toBeNull();
      expect(screen.queryByText(/Nothing changes until you apply/)).toBeNull();
    });

    it("F5: the foot says Baseline version 0.1 is frozen. with Continue to Discover as the primary action", async () => {
      const { user } = open(confirmedState());
      expect(await screen.findByText("Baseline version 0.1 is frozen.")).toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Confirm as Baseline" })).toBeNull();
      // Discover is a real screen now: it reads its own state
      stubDiscover(discoverState());
      await user.click(screen.getByRole("button", { name: "Continue to Discover" }));
      expect(
        await screen.findByRole("heading", { level: 1, name: "Discover" }),
      ).toBeInTheDocument();
    });

    it("F5, FRM-21: Download opens a menu titled Capability Map, Version 0.1 with the two formats, Excel and PDF", async () => {
      const { user, downloadMapWorkbook, downloadMapPdf } = open(confirmedState());
      downloadMapWorkbook.mockResolvedValue();
      downloadMapPdf.mockResolvedValue();
      await user.click(await screen.findByRole("button", { name: "Download" }));
      const menu = screen.getByRole("menu", { name: "Capability Map, Version 0.1" });
      // the title line is above the items, and it is the menu's name
      expect(screen.getByText("Capability Map, Version 0.1")).toBeInTheDocument();
      const items = within(menu).getAllByRole("menuitem");
      expect(items.map((item) => item.textContent)).toEqual([
        "Excel Workbook (.xlsx)",
        "PDF (.pdf)",
      ]);
      await user.click(items[0] ?? menu);
      expect(downloadMapWorkbook).toHaveBeenCalledExactlyOnceWith(ID);
      expect(downloadMapPdf).not.toHaveBeenCalled();
      await user.click(await screen.findByRole("button", { name: "Download" }));
      await user.click(screen.getByRole("menuitem", { name: "PDF (.pdf)" }));
      expect(downloadMapPdf).toHaveBeenCalledExactlyOnceWith(ID);
    });

    it("F5, S-F7: a PDF that cannot be made says so in an error banner", async () => {
      const { user, downloadMapPdf } = open(confirmedState());
      downloadMapPdf.mockRejectedValue(new ApiError("The PDF could not be made.", 500));
      await user.click(await screen.findByRole("button", { name: "Download" }));
      await user.click(screen.getByRole("menuitem", { name: "PDF (.pdf)" }));
      const banner = (await screen.findByText("That did not work")).closest('[role="alert"]');
      expect(banner).toHaveTextContent("The PDF could not be made.");
    });

    it("F5, S-F7: a download that fails says so in an error banner", async () => {
      const { user, downloadMapWorkbook } = open(confirmedState());
      downloadMapWorkbook.mockRejectedValue(new ApiError("The workbook could not be made.", 500));
      await user.click(await screen.findByRole("button", { name: "Download" }));
      await user.click(screen.getByRole("menuitem", { name: "Excel Workbook (.xlsx)" }));
      const banner = (await screen.findByText("That did not work")).closest('[role="alert"]');
      expect(banner).toHaveTextContent("The workbook could not be made.");
    });

    it("F5: the tree is the same four levels, and its nodes carry no extra chip once confirmed", async () => {
      const { user } = open(confirmedState());
      await screen.findByText("Baseline Version 0.1");
      await user.click(screen.getByRole("button", { name: "Expand All" }));
      expect(pick("1.1.1.1")).toBeInTheDocument();
      expect(within(pick("1.1")).queryByText("Confirmed")).toBeNull();
      const aside = await select(user, "1.1");
      expect(
        within(aside).getByText("Status", { selector: "dt" }).nextElementSibling,
      ).toHaveTextContent("Confirmed");
    });

    it("F5, S-F3, UIR-02: a confirmed supplied model keeps the note Supplied model, imported as given, and the chip says Baseline Version 0.1", async () => {
      open(
        importedState({
          stage: "confirmed",
          map: mapView({
            mode: "imported",
            framework: null,
            run_id: null,
            state: "confirmed",
            version: "0.1",
            nodes: mapNodes({ origin: "supplied", status: "confirmed", why: null }),
          }),
          versions: [
            { version: "0.1", confirmed_at: "2026-11-21T12:00:00.000Z", confirmed_by: "local" },
          ],
        }),
      );
      expect(await screen.findByText("Baseline Version 0.1")).toBeInTheDocument();
      expect(screen.getByText(/Supplied model, imported as given\./)).toBeInTheDocument();
      expect(screen.queryByText(/hypothesis/i)).toBeNull();
      expect(within(main()).queryByText("Live")).toBeNull();
    });
  });

  describe("a change to a frozen map (FRM-19)", () => {
    const v1 = { version: "0.1", confirmed_at: "2026-11-21T12:00:00.000Z", confirmed_by: "local" };

    it("F5, FRM-19: Change This Item opens a dialog, Create version 0.2?, that says nothing is removed and what goes stale", async () => {
      const { user, openNewVersion } = open(confirmedState({ stale: ["Step links to the map"] }));
      const aside = await select(user, "1.1");
      // a frozen map has no menu: there is one way to change it
      const change = within(aside).getByRole("button", { name: "Change This Item" });
      expect(change).not.toHaveAttribute("aria-haspopup");
      await user.click(change);
      const dialog = screen.getByRole("alertdialog", { name: "Create version 0.2?" });
      expect(dialog).toHaveTextContent("Nothing is removed.");
      expect(dialog).not.toHaveTextContent("This removes");
      expect(dialog).toHaveTextContent("Version 0.1 stays frozen as it is");
      expect(dialog).toHaveTextContent(
        "This creates version 0.2 and lists what depends on this map as stale: Step links to the map.",
      );
      expect(
        within(dialog).getByRole("button", { name: "Create Version 0.2" }),
      ).toBeInTheDocument();
      // Cancel changes nothing
      await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
      expect(screen.queryByRole("alertdialog")).toBeNull();
      expect(openNewVersion).not.toHaveBeenCalled();
    });

    it("F5, FRM-19: with nothing depending on the map the dialog says so", async () => {
      const { user } = open(confirmedState());
      const aside = await select(user, "1.1");
      await user.click(within(aside).getByRole("button", { name: "Change This Item" }));
      expect(screen.getByRole("alertdialog", { name: "Create version 0.2?" })).toHaveTextContent(
        "Nothing depends on this map yet.",
      );
    });

    it("F5, FRM-19: confirming opens version 0.2, then the state is read again and the draft is shown", async () => {
      const { box, read } = stateful(confirmedState());
      const { user, openNewVersion, getFrame } = open(read);
      openNewVersion.mockImplementation(async () => {
        box.current = reviewState({
          map: mapView({ version: "0.2", from_baseline: true, changes: 0 }),
          versions: [v1],
        });
        return mapOf(box.current);
      });
      const aside = await select(user, "1.1");
      await user.click(within(aside).getByRole("button", { name: "Change This Item" }));
      await user.click(
        within(screen.getByRole("alertdialog")).getByRole("button", { name: "Create Version 0.2" }),
      );
      expect(openNewVersion).toHaveBeenCalledExactlyOnceWith(ID);
      await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2));
      // the draft: its chip, its note, the foot and the button
      expect(await screen.findByText("Version 0.2, Draft")).toBeInTheDocument();
      expect(screen.getByText("Version 0.2 is a draft.")).toBeInTheDocument();
      expect(screen.getByText(/Version 0\.1 stays frozen as it was\./)).toBeInTheDocument();
      expect(
        screen.getByText("Version 0.2 is a draft. Review the changes, then confirm it."),
      ).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Confirm Version 0.2" })).toBeEnabled();
      expect(screen.queryByRole("button", { name: "Continue to Discover" })).toBeNull();
      const asked = openNewVersion.mock.invocationCallOrder[0] ?? 0;
      expect(asked).toBeLessThan(getFrame.mock.invocationCallOrder[1] ?? 0);
    });

    it("F5, FRM-19: the draft lists what the new version listed as stale", async () => {
      open(
        reviewState({
          map: mapView({ version: "0.2", from_baseline: true }),
          versions: [v1],
          stale: ["Step links to the map", "Coverage of the steps"],
        }),
      );
      expect(await screen.findByText("Version 0.2 is a draft.")).toBeInTheDocument();
      expect(
        screen.getByText(
          /Listed as stale by this version: Step links to the map; Coverage of the steps\./,
        ),
      ).toBeInTheDocument();
    });

    it("F5, S-F7: a new version that cannot be made says why in the panel and the map stays frozen", async () => {
      const { user, openNewVersion } = open(confirmedState());
      openNewVersion.mockRejectedValue(new ApiError("Version 0.2 could not be opened.", 409));
      const aside = await select(user, "1.1");
      await user.click(within(aside).getByRole("button", { name: "Change This Item" }));
      await user.click(
        within(screen.getByRole("alertdialog")).getByRole("button", { name: "Create Version 0.2" }),
      );
      const banner = (await within(aside).findByText("Nothing was changed")).closest(
        '[role="alert"]',
      );
      expect(banner).toHaveTextContent("Version 0.2 could not be opened.");
      expect(screen.getByText("Baseline Version 0.1")).toBeInTheDocument();
    });
  });
});

describe("F4 Change an item in a draft map (FRM-17)", () => {
  it("F4, FRM-17: for a group, Change This Item offers Edit, Add Below, Move and Remove", async () => {
    const { user } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    const menu = await openChangeMenu(user, aside);
    expect(
      within(menu)
        .getAllByRole("menuitem")
        .map((item) => item.textContent),
    ).toEqual(["Edit", "Add Below", "Add Group", "Move", "Remove"]);
  });

  it("F4, FRM-17: a sub-capability, which has no level below it, has no Add Below", async () => {
    const { user } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    const aside = await select(user, "1.1.1.1");
    const menu = await openChangeMenu(user, aside);
    expect(
      within(menu)
        .getAllByRole("menuitem")
        .map((item) => item.textContent),
    ).toEqual(["Edit", "Move", "Remove"]);
  });

  it("F4, FRM-17: the top level has no row, so a group is added from any group and goes under it", async () => {
    const { user, addNode, getFrame } = open(reviewState());
    addNode.mockResolvedValue(mapView());
    await screen.findByText("This map is a hypothesis.");
    // the top level is not in the tree (as in the prototype): it cannot be selected
    expect(screen.queryByRole("button", { name: /^Equipment loans/ })).toBeNull();
    const aside = await select(user, "1.2");
    await choose(user, aside, "Add Group");
    expect(
      within(aside).getByRole("heading", { level: 2, name: "Add a Group" }),
    ).toBeInTheDocument();
    expect(
      within(aside).getByText(/Add a group under Equipment loans\. It is marked as yours/),
    ).toBeInTheDocument();
    await user.type(within(aside).getByLabelText("Name (required)"), "Maintain");
    await user.type(
      within(aside).getByLabelText("Why It Belongs on the Map (required)"),
      "Upkeep.",
    );
    await user.click(within(aside).getByRole("button", { name: "Add Item" }));
    expect(addNode).toHaveBeenCalledExactlyOnceWith(ID, {
      parent_id: "1",
      name: "Maintain",
      why: "Upkeep.",
    });
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2));
    expect(await within(toasts()).findByText("Added a group. The change is logged.")).toBeVisible();
  });

  it("F4, FRM-17: Edit asks for a name and a reason, and Save is off until the reason is given", async () => {
    const { user, editNode } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    const aside = await select(user, "1.1.1.1");
    await choose(user, aside, "Edit");
    expect(
      within(aside).getByText(
        "Change the name, or why the item is here. Your reason is logged and the original is kept.",
      ),
    ).toBeInTheDocument();
    expect(within(aside).getByLabelText("Name (required)")).toHaveValue("Note the item");
    expect(within(aside).getByLabelText("Why It Is Here (optional)")).toHaveValue(
      "It belongs here.",
    );
    const save = within(aside).getByRole("button", { name: "Save Changes" });
    await user.clear(within(aside).getByLabelText("Name (required)"));
    await user.type(within(aside).getByLabelText("Name (required)"), "Note the equipment item");
    // the name alone is not enough
    expect(save).toBeDisabled();
    await user.type(within(aside).getByLabelText("Reason for the Change (required)"), "   ");
    expect(save).toBeDisabled();
    await user.type(
      within(aside).getByLabelText("Reason for the Change (required)"),
      "Clearer wording",
    );
    expect(save).toBeEnabled();
    expect(editNode).not.toHaveBeenCalled();
  });

  it("F4, FRM-17: Escape in an open form gives the form up and leaves the panel open", async () => {
    const { user, editNode } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    const aside = await select(user, "1.1.1.1");
    await choose(user, aside, "Edit");
    await user.type(within(aside).getByLabelText("Reason for the Change (required)"), "Typed");
    await user.keyboard("{Escape}");
    expect(within(aside).queryByLabelText("Reason for the Change (required)")).toBeNull();
    expect(within(aside).getByRole("button", { name: "Change This Item" })).toBeVisible();
    expect(await detailsPanel()).toBeVisible();
    expect(editNode).not.toHaveBeenCalled();
    // a second Escape, with no form open, closes the panel
    await user.keyboard("{Escape}");
    expect(
      screen.queryByRole("complementary", { name: "Details of the selected item" }),
    ).toBeNull();
  });

  it("F4, FRM-17: Save Changes sends only what changed and the reason, then the form closes and the state is read again", async () => {
    const { user, editNode, getFrame } = open(reviewState());
    editNode.mockResolvedValue(mapView());
    await screen.findByText("This map is a hypothesis.");
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    const aside = await select(user, "1.1.1.1");
    await choose(user, aside, "Edit");
    await user.clear(within(aside).getByLabelText("Name (required)"));
    await user.type(within(aside).getByLabelText("Name (required)"), "Note the equipment item");
    await user.type(
      within(aside).getByLabelText("Reason for the Change (required)"),
      "Clearer wording",
    );
    await user.click(within(aside).getByRole("button", { name: "Save Changes" }));
    expect(editNode).toHaveBeenCalledExactlyOnceWith(ID, "1.1.1.1", {
      name: "Note the equipment item",
      reason: "Clearer wording",
    });
    // the form is gone, the way to change is back, and the state was read again
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2));
    expect(
      await within(aside).findByRole("button", { name: "Change This Item" }),
    ).toBeInTheDocument();
    expect(within(aside).queryByRole("button", { name: "Save Changes" })).toBeNull();
  });

  it("F4, FRM-17: changing only why sends only why and the reason", async () => {
    const { user, editNode } = open(reviewState());
    editNode.mockResolvedValue(mapView());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Edit");
    const why = within(aside).getByLabelText("Why It Is Here (optional)");
    await user.clear(why);
    await user.type(why, "Items are handed over here.");
    await user.type(within(aside).getByLabelText("Reason for the Change (required)"), "More exact");
    await user.click(within(aside).getByRole("button", { name: "Save Changes" }));
    expect(editNode).toHaveBeenCalledExactlyOnceWith(ID, "1.2", {
      why: "Items are handed over here.",
      reason: "More exact",
    });
  });

  it("F4, FRM-17: Cancel closes the form and changes nothing", async () => {
    const { user, editNode } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Edit");
    await user.click(within(aside).getByRole("button", { name: "Cancel" }));
    expect(within(aside).queryByLabelText("Name (required)")).toBeNull();
    expect(within(aside).getByRole("button", { name: "Change This Item" })).toBeInTheDocument();
    expect(editNode).not.toHaveBeenCalled();
  });

  it("F4, S-F7: a refused Edit says Nothing was changed with the message, and the form keeps what was typed", async () => {
    const { user, editNode } = open(reviewState());
    editNode.mockRejectedValue(new ApiError("A sibling already has that name.", 409));
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Edit");
    await user.clear(within(aside).getByLabelText("Name (required)"));
    await user.type(within(aside).getByLabelText("Name (required)"), "Request");
    await user.type(
      within(aside).getByLabelText("Reason for the Change (required)"),
      "Same as before",
    );
    await user.click(within(aside).getByRole("button", { name: "Save Changes" }));
    const banner = (await within(aside).findByText("Nothing was changed")).closest(
      '[role="alert"]',
    );
    expect(banner).toHaveTextContent("A sibling already has that name.");
    // the form is still there with its fields
    expect(within(aside).getByLabelText("Name (required)")).toHaveValue("Request");
    expect(within(aside).getByLabelText("Reason for the Change (required)")).toHaveValue(
      "Same as before",
    );
    expect(within(aside).getByRole("button", { name: "Save Changes" })).toBeEnabled();
    // and Cancel clears the message with the form
    await user.click(within(aside).getByRole("button", { name: "Cancel" }));
    expect(within(aside).queryByText("Nothing was changed")).toBeNull();
  });

  it("F4, FRM-17: Add Below asks for a name and why, and sends the parent, the name and why", async () => {
    const { user, addNode, getFrame } = open(reviewState());
    addNode.mockResolvedValue(mapView());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Add Below");
    expect(
      within(aside).getByText(
        /Add a capability under 1\.2 Issue\. It is marked as yours, not from your documents\./,
      ),
    ).toBeInTheDocument();
    const add = within(aside).getByRole("button", { name: "Add Item" });
    expect(add).toBeDisabled();
    await user.type(within(aside).getByLabelText("Name (required)"), "Return the item");
    expect(add).toBeDisabled();
    await user.type(
      within(aside).getByLabelText("Why It Belongs on the Map (required)"),
      "Items come back.",
    );
    expect(add).toBeEnabled();
    await user.click(add);
    expect(addNode).toHaveBeenCalledExactlyOnceWith(ID, {
      parent_id: "1.2",
      name: "Return the item",
      why: "Items come back.",
    });
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2));
  });

  it("F4, FRM-17: Move lists only the other nodes one level up, and sends the new parent and the reason", async () => {
    const { user, moveNode } = open(reviewState());
    moveNode.mockResolvedValue(mapView());
    await screen.findByText("This map is a hypothesis.");
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    const aside = await select(user, "1.1.1.1");
    await choose(user, aside, "Move");
    expect(
      within(aside).getByText(
        "Move this item, and everything below it, under another capability. It keeps its id.",
      ),
    ).toBeInTheDocument();
    const parent = within(aside).getByLabelText("New Parent (required)");
    // 1.1.1 is where it is now; the capabilities elsewhere are the choices, and nothing else is
    expect(
      within(parent)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["1.1.2 Check availability", "1.2.1 Hand over"]);
    const move = within(aside).getByRole("button", { name: "Move Item" });
    expect(move).toBeDisabled();
    await user.selectOptions(parent, "1.2.1");
    await user.type(
      within(aside).getByLabelText("Reason for the Move (required)"),
      "It happens at handover",
    );
    expect(move).toBeEnabled();
    await user.click(move);
    expect(moveNode).toHaveBeenCalledExactlyOnceWith(ID, "1.1.1.1", {
      parent_id: "1.2.1",
      reason: "It happens at handover",
    });
  });

  it("F4, FRM-17: a group that has no other top level to move under says so, and Move Item stays off", async () => {
    const { user, moveNode } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Move");
    expect(
      within(aside).getByText("There is no other top level to move it under."),
    ).toBeInTheDocument();
    expect(within(aside).queryByLabelText("New Parent (required)")).toBeNull();
    await user.type(within(aside).getByLabelText("Reason for the Move (required)"), "Because");
    expect(within(aside).getByRole("button", { name: "Move Item" })).toBeDisabled();
    expect(moveNode).not.toHaveBeenCalled();
  });

  it("F4, FRM-17: Remove asks for a reason, then a dialog names how many items go, then removes and clears the selection", async () => {
    const { box, read } = stateful(reviewState());
    const { user, removeNode, getFrame } = open(read);
    removeNode.mockImplementation(async () => {
      const kept = mapNodes().filter((node) => !node.id.startsWith("1.2"));
      box.current = reviewState({
        map: mapView({ nodes: kept, counts: { "1": 1, "2": 1, "3": 2, "4": 2 } }),
      });
      return mapOf(box.current);
    });
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Remove");
    expect(
      within(aside).getByText(
        "Remove this item and the 2 items below it. The change history keeps them.",
      ),
    ).toBeInTheDocument();
    const remove = within(aside).getByRole("button", { name: "Remove Item" });
    expect(remove).toBeDisabled();
    await user.type(
      within(aside).getByLabelText("Reason for Removing It (required)"),
      "Out of scope",
    );
    expect(remove).toBeEnabled();
    await user.click(remove);
    // nothing has been removed yet: a dialog asks, naming what goes
    expect(removeNode).not.toHaveBeenCalled();
    const dialog = screen.getByRole("alertdialog", { name: "Remove 1.2 Issue?" });
    expect(dialog).toHaveTextContent("3 items from the map: Issue and everything below it.");
    expect(dialog).toHaveTextContent("They stay in the change history.");
    expect(dialog).not.toHaveTextContent("history..");
    expect(dialog).toHaveTextContent("This cannot be undone.");
    await user.click(within(dialog).getByRole("button", { name: "Remove" }));
    expect(removeNode).toHaveBeenCalledExactlyOnceWith(ID, "1.2", { reason: "Out of scope" });
    // the state is read again, the row is gone and nothing is selected any more
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2));
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: (name) => name.startsWith("1.2 ") })).toBeNull(),
    );
    expect(screen.getByText(/1 group, 2 capabilities, 2 sub-capabilities/)).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.queryByRole("heading", { name: "Where It Sits" })).toBeNull(),
    );
    expect(pick("1.1")).not.toHaveAttribute("aria-current");
    // the panel does not stay open, empty, under the name of an item that is gone
    expect(
      screen.queryByRole("complementary", { name: "Details of the selected item" }),
    ).toBeNull();
  });

  it("F4, FRM-17: Cancel in the Remove dialog removes nothing and leaves the form", async () => {
    const { user, removeNode } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Remove");
    await user.type(
      within(aside).getByLabelText("Reason for Removing It (required)"),
      "Out of scope",
    );
    await user.click(within(aside).getByRole("button", { name: "Remove Item" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Cancel" }),
    );
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(removeNode).not.toHaveBeenCalled();
    expect(within(aside).getByLabelText("Reason for Removing It (required)")).toHaveValue(
      "Out of scope",
    );
  });

  it("F4, FRM-17: removing a single item says 1 item, not a count of items below it", async () => {
    const { user, removeNode } = open(reviewState());
    removeNode.mockResolvedValue(mapView());
    await screen.findByText("This map is a hypothesis.");
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    const aside = await select(user, "1.1.1.1");
    await choose(user, aside, "Remove");
    expect(
      within(aside).getByText("Remove this item. The change history keeps them."),
    ).toBeInTheDocument();
    await user.type(within(aside).getByLabelText("Reason for Removing It (required)"), "Duplicate");
    await user.click(within(aside).getByRole("button", { name: "Remove Item" }));
    const dialog = screen.getByRole("alertdialog", { name: "Remove 1.1.1.1 Note the item?" });
    expect(dialog).toHaveTextContent("1 item from the map: Note the item.");
    expect(dialog).not.toHaveTextContent("and everything below it");
  });

  it("F4, S-F7: a refused Remove says Nothing was changed with the message, keeps the form and the item", async () => {
    const { user, removeNode } = open(reviewState());
    removeNode.mockRejectedValue(
      new ApiError("Removing it would leave a group with nothing under it.", 409),
    );
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Remove");
    await user.type(
      within(aside).getByLabelText("Reason for Removing It (required)"),
      "Out of scope",
    );
    await user.click(within(aside).getByRole("button", { name: "Remove Item" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Remove" }),
    );
    const banner = (await within(aside).findByText("Nothing was changed")).closest(
      '[role="alert"]',
    );
    expect(banner).toHaveTextContent("Removing it would leave a group with nothing under it.");
    expect(within(aside).getByLabelText("Reason for Removing It (required)")).toHaveValue(
      "Out of scope",
    );
    // the item is still on the map and still selected
    expect(pick("1.2")).toHaveAttribute("aria-current", "true");
    // the form is still open, so it still has the panel's body and title
    expect(
      within(aside).getByRole("heading", { level: 2, name: "Remove This Item" }),
    ).toBeInTheDocument();
  });

  it("F4, S-F7: a refused Add and a refused Move keep their forms with the message", async () => {
    const { user, addNode, moveNode } = open(reviewState());
    addNode.mockRejectedValue(new ApiError("A sibling already has that name.", 409));
    moveNode.mockRejectedValue(new ApiError("That would break the four levels.", 409));
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Add Below");
    await user.type(within(aside).getByLabelText("Name (required)"), "Hand over");
    await user.type(
      within(aside).getByLabelText("Why It Belongs on the Map (required)"),
      "Because",
    );
    await user.click(within(aside).getByRole("button", { name: "Add Item" }));
    expect(await within(aside).findByText("A sibling already has that name.")).toBeInTheDocument();
    expect(within(aside).getByLabelText("Name (required)")).toHaveValue("Hand over");
    await user.click(within(aside).getByRole("button", { name: "Cancel" }));
    // a group moves under another top level; this map has only one, so a capability is used
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    const second = await select(user, "1.1.1.1");
    await choose(user, second, "Move");
    await user.type(within(second).getByLabelText("Reason for the Move (required)"), "Because");
    await user.click(within(second).getByRole("button", { name: "Move Item" }));
    expect(
      await within(second).findByText("That would break the four levels."),
    ).toBeInTheDocument();
    expect(within(second).getByRole("button", { name: "Move Item" })).toBeEnabled();
  });
});

describe("S-F8, FND-17 The Frame screens pass axe and keep one level-one heading", () => {
  it("F1: the form, its phase title a level 2 over the form's own level-one title", async () => {
    const { container } = open(frameState());
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 2, name: "Frame" })).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("F2: the generating page has Frame as its one level-one heading", async () => {
    const { container } = open(generatingState());
    await screen.findByText("Generating Your Capability Map");
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 1, name: "Frame" })).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("A4: the failed page has Frame as its one level-one heading", async () => {
    const { container } = open(failedState());
    await screen.findByText("This run failed");
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("F4: the review page with a node selected has one level-one heading and no violations", async () => {
    const { container, user } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    await user.click(screen.getByRole("button", { name: "Expand All" }));
    await select(user, "1.1.1.1");
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 1, name: "Frame" })).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("F4: the review page with the Change This Item menu open and a form in the panel has no violations", async () => {
    const { container, user } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Edit");
    expect(within(aside).getByLabelText("Name (required)")).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("F5: the confirmed page has one level-one heading and no violations", async () => {
    const { container, user } = open(confirmedState());
    await screen.findByText("Baseline Version 0.1");
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Download" }));
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("S-F3: the reference review page has one level-one heading and no violations", async () => {
    const { container } = open(referenceState(), [referenceEntry()], REF_ID);
    await screen.findByText("Supplied model, imported as given.");
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("Review fixes: Help, run counts, polling, forms, focus and toasts", () => {
  it("FND-04, F1: Help says the KPI check is a guess, that tags are context, and how an import is read", async () => {
    const { user } = open(frameState());
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    await user.click(screen.getByRole("button", { name: "Help" }));
    const help = await screen.findByRole("complementary", { name: "Help" });
    expect(within(help).getByText(/This check is a guess/)).toBeInTheDocument();
    expect(within(help).getByText(/Cost down 12/)).toBeInTheDocument();
    expect(within(help).getByText(/given to the map generator as context/)).toBeInTheDocument();
    expect(within(help).getByText(/named Model/)).toBeInTheDocument();
    expect(within(help).queryByText(/not available for this screen yet/)).toBeNull();
  });

  it("FND-04, F5: on the map review Help names Change This Item and the baseline", async () => {
    const { user } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    await user.click(screen.getByRole("button", { name: "Help" }));
    const help = await screen.findByRole("complementary", { name: "Help" });
    expect(within(help).getByText(/Change This Item lets you/)).toBeInTheDocument();
    expect(within(help).getByText(/Confirm as Baseline freezes/)).toBeInTheDocument();
  });

  it("A3, AIS-11: the run's counts are on the card, and a count not known says Not recorded", async () => {
    open(
      generatingState({
        run: runView({ counts: { proposed: 15, verified: null, rejected: null } }),
      }),
    );
    const counts = await screen.findByRole("group", { name: "Units counted by the verifiers" });
    expect(counts).toHaveTextContent("Proposed: 15");
    expect(counts).toHaveTextContent("Verified: Not recorded");
    expect(counts).toHaveTextContent("Rejected: Not recorded");
  });

  it("A3, S-F7: one missed read does not replace the progress card and the next read still comes", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let call = 0;
    const { getFrame } = open(() => {
      call += 1;
      if (call === 2) return Promise.reject(new Error("The network dropped."));
      return Promise.resolve(call === 1 ? generatingState() : reviewState());
    });
    expect(await screen.findByText("Generating Your Capability Map")).toBeInTheDocument();
    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2), { timeout: 3000 });
    // the card is still there: a single failed read is not "the page could not be loaded"
    expect(screen.getByText("Generating Your Capability Map")).toBeInTheDocument();
    expect(screen.queryByText("The Frame page could not be loaded")).toBeNull();
    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    expect(
      await screen.findByText("This map is a hypothesis.", {}, { timeout: 3000 }),
    ).toBeInTheDocument();
  });

  it("A4: a second click on Retry while the first is on its way starts the run once", async () => {
    const { user, startGeneration } = open(failedState());
    let release: (run: ReturnType<typeof runView>) => void = () => undefined;
    startGeneration.mockImplementation(
      () =>
        new Promise((resolve) => {
          release = resolve;
        }),
    );
    const retry = await screen.findByRole("button", { name: "Retry" });
    await user.dblClick(retry);
    expect(startGeneration).toHaveBeenCalledTimes(1);
    release(runView());
  });

  it("F4, FRM-17: a form takes the place of the body and retitles the panel; Cancel gives focus back to Change This Item", async () => {
    const { user } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    expect(within(aside).getByText("Where It Sits")).toBeInTheDocument();
    await choose(user, aside, "Edit");
    expect(
      within(aside).getByRole("heading", { level: 2, name: "Edit This Item" }),
    ).toBeInTheDocument();
    expect(within(aside).queryByText("Where It Sits")).toBeNull();
    // focus is in the form's first field
    await waitFor(() => expect(within(aside).getByLabelText("Name (required)")).toHaveFocus());
    await user.click(within(aside).getByRole("button", { name: "Cancel" }));
    expect(within(aside).getByRole("heading", { level: 2, name: "Issue" })).toBeInTheDocument();
    expect(within(aside).getByText("Where It Sits")).toBeInTheDocument();
    await waitFor(() =>
      expect(within(aside).getByRole("button", { name: "Change This Item" })).toHaveFocus(),
    );
  });

  it("F4, FND-05: a kept change is said in a toast and focus goes back to Change This Item", async () => {
    const { user, editNode } = open(reviewState());
    editNode.mockResolvedValue(mapView());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Edit");
    await user.clear(within(aside).getByLabelText("Name (required)"));
    await user.type(within(aside).getByLabelText("Name (required)"), "Hand out");
    await user.type(within(aside).getByLabelText("Reason for the Change (required)"), "Clearer");
    await user.click(within(aside).getByRole("button", { name: "Save Changes" }));
    expect(await within(toasts()).findByText("Changed 1.2. The change is logged.")).toBeVisible();
    await waitFor(() =>
      expect(within(aside).getByRole("button", { name: "Change This Item" })).toHaveFocus(),
    );
  });

  it("F4, FND-05: a removal is said in a toast, the panel closes and focus lands in the tree", async () => {
    const { user, removeNode } = open(reviewState());
    removeNode.mockResolvedValue(mapView());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Remove");
    await user.type(within(aside).getByLabelText("Reason for Removing It (required)"), "Out");
    await user.click(within(aside).getByRole("button", { name: "Remove Item" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Remove" }),
    );
    expect(
      await within(toasts()).findByText("Removed 1.2. The change history keeps it."),
    ).toBeVisible();
    await waitFor(() =>
      expect(
        within(screen.getByRole("list", { name: "Capability map" })).getAllByRole("button")[0],
      ).toHaveFocus(),
    );
  });

  it("F5, FND-17: after Confirm as Baseline focus leaves the button, so a held Enter does not go on to Discover", async () => {
    const { box, read } = stateful(reviewState());
    const { user, confirmBaseline } = open(read);
    confirmBaseline.mockImplementation(async () => {
      box.current = confirmedState();
      return mapOf(box.current);
    });
    const button = await screen.findByRole("button", { name: "Confirm as Baseline" });
    await user.click(button);
    await screen.findByRole("button", { name: "Continue to Discover" });
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Continue to Discover" })).not.toHaveFocus(),
    );
    expect(document.activeElement).not.toBe(document.body);
  });

  it("F5, FRM-19: after Create Version the focus is back on Change This Item", async () => {
    const v1 = { version: "0.1", confirmed_at: "2026-11-21T12:00:00.000Z", confirmed_by: "local" };
    const { box, read } = stateful(confirmedState());
    const { user, openNewVersion } = open(read);
    openNewVersion.mockImplementation(async () => {
      box.current = reviewState({
        map: mapView({ version: "0.2", from_baseline: true, changes: 0 }),
        versions: [v1],
      });
      return mapOf(box.current);
    });
    const aside = await select(user, "1.1");
    await user.click(within(aside).getByRole("button", { name: "Change This Item" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Create Version 0.2" }),
    );
    await screen.findByText("Version 0.2, Draft");
    await waitFor(() =>
      expect(within(aside).getByRole("button", { name: "Change This Item" })).toHaveFocus(),
    );
  });

  it("FND-13: the counts line has no note under it, before or after a change (removed on request)", async () => {
    open(
      importedState({
        map: mapView({
          mode: "imported",
          framework: null,
          run_id: null,
          nodes: suppliedNodes(),
          changes: 2,
        }),
      }),
    );
    expect(await screen.findByText("Capability Map")).toBeInTheDocument();
    expect(screen.queryByText(/Counts (read|match|checked)/)).toBeNull();
  });
});

describe("A5, F4 Refine with AI on the map review (FRM-16, AIS-18)", () => {
  const proposalMessage = (status: "pending" | "applied" = "pending", canUndo = true) => ({
    id: "m-2",
    role: "assistant" as const,
    text: "I can split that capability.",
    at: "2026-11-21T10:00:00.000Z",
    clarification: null,
    proposals: [
      {
        id: "p-1",
        op: "rename" as const,
        title: "Rename 1.2 Issue to Hand out",
        detail: "Clearer wording.",
        status,
        can_undo: canUndo,
      },
    ],
  });
  const userMessage = {
    id: "m-1",
    role: "user" as const,
    text: "Use our own terminology",
    at: "2026-11-21T09:59:00.000Z",
    clarification: null,
    proposals: [],
  };
  const withChat = (chat: Partial<NonNullable<FrameState["chat"]>>) => {
    const base = reviewState();
    return reviewState({ chat: { ...(base.chat as NonNullable<FrameState["chat"]>), ...chat } });
  };

  it("A5: a draft map has the Refine bar closed with the prototype's hint and the scope in words", async () => {
    open(reviewState());
    const bar = await screen.findByRole("button", { name: /Refine with AI/ });
    expect(bar).toHaveTextContent("Ask for changes to the map in plain words.");
    expect(bar).toHaveTextContent("Whole map");
  });

  it("A5: a confirmed baseline has no Refine bar", async () => {
    open(confirmedState({ chat: null }));
    await screen.findByText("Baseline Version 0.1");
    expect(screen.queryByRole("button", { name: /Refine with AI/ })).toBeNull();
  });

  it("A5, FRM-16: Ask AI to Refine This sets the scope to the item and opens the chat; Use the Whole Map widens it", async () => {
    const { user } = open(reviewState());
    const aside = await select(user, "1.2");
    await user.click(within(aside).getByRole("button", { name: "Ask AI to Refine This" }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    expect(within(dock).getByText("Scope: 1.2 Issue")).toBeInTheDocument();
    await user.click(within(dock).getByRole("button", { name: "Use the Whole Map" }));
    expect(within(dock).getByText("Scope: Whole map")).toBeInTheDocument();
  });

  it("A5, FRM-16: a request is sent with the message and the scope, then the state is read again", async () => {
    const { user, startRefine, getFrame } = open(reviewState());
    startRefine.mockResolvedValue(runView({ status: "running" }));
    const aside = await select(user, "1.2");
    await user.click(within(aside).getByRole("button", { name: "Ask AI to Refine This" }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.type(within(dock).getByRole("textbox"), "Use our own terminology");
    await user.click(within(dock).getByRole("button", { name: /Send/ }));
    expect(startRefine).toHaveBeenCalledExactlyOnceWith(ID, {
      message: "Use our own terminology",
      scope_ids: ["1.2"],
    });
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2));
  });

  it("A5, S-F7: a send the backend refuses is said under the box and the text is kept", async () => {
    const { user, startRefine } = open(reviewState());
    startRefine.mockRejectedValue(new ApiError("Live AI is switched off.", 409));
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.type(within(dock).getByRole("textbox"), "Merge duplicates");
    await user.click(within(dock).getByRole("button", { name: /Send/ }));
    expect(await within(dock).findByText("Live AI is switched off.")).toBeInTheDocument();
    expect(within(dock).getByRole("textbox")).toHaveValue("Merge duplicates");
  });

  it("A5, FRM-16: a proposal waits for Apply; Apply and Discard call the backend and read the state again", async () => {
    const { user, applyProposal, discardProposal, getFrame } = open(
      withChat({ messages: [userMessage, proposalMessage()] }),
    );
    applyProposal.mockResolvedValue(reviewState());
    discardProposal.mockResolvedValue(reviewState());
    const bar = await screen.findByRole("button", { name: /Refine with AI/ });
    expect(bar).toHaveTextContent("1 to review");
    await user.click(bar);
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    expect(within(dock).getByText("Rename 1.2 Issue to Hand out")).toBeInTheDocument();
    await user.click(within(dock).getByRole("button", { name: "Apply" }));
    expect(applyProposal).toHaveBeenCalledExactlyOnceWith(ID, "p-1");
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2));
    await user.click(within(dock).getByRole("button", { name: "Discard" }));
    expect(discardProposal).toHaveBeenCalledExactlyOnceWith(ID, "p-1");
  });

  it("A5, FRM-16: an applied proposal offers Undo and Undo calls the backend", async () => {
    const { user, undoProposal } = open(
      withChat({ messages: [userMessage, proposalMessage("applied")] }),
    );
    undoProposal.mockResolvedValue(reviewState());
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.click(within(dock).getByRole("button", { name: "Undo" }));
    expect(undoProposal).toHaveBeenCalledExactlyOnceWith(ID, "p-1");
  });

  it("A5, S-F7: a proposal that no longer fits says why in the page and nothing changes", async () => {
    const { user, applyProposal } = open(withChat({ messages: [userMessage, proposalMessage()] }));
    applyProposal.mockRejectedValue(
      new ApiError("The map has changed since this was offered. Nothing was changed.", 409),
    );
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.click(within(dock).getByRole("button", { name: "Apply" }));
    const banner = (await screen.findByText("That did not work")).closest('[role="alert"]');
    expect(banner).toHaveTextContent("The map has changed since this was offered.");
  });

  it("A5, AIS-11: while a request runs the dock says Thinking with the stage, and the state is asked for again", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const asking = withChat({
      messages: [userMessage],
      pending: { run_id: "run-0002", status: "running", stage: "Asking the model" },
    });
    const answers = [asking, withChat({ messages: [userMessage, proposalMessage()] })];
    const { getFrame, user } = open(() => Promise.resolve(answers.shift() ?? answers[0] ?? asking));
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    expect(within(dock).getByText(/Thinking/)).toBeInTheDocument();
    expect(within(dock).getByText(/Asking the model/)).toBeInTheDocument();
    await act(async () => {
      vi.advanceTimersByTime(1000);
    });
    await waitFor(() => expect(getFrame).toHaveBeenCalledTimes(2), { timeout: 3000 });
    expect(await within(dock).findByText("Rename 1.2 Issue to Hand out")).toBeInTheDocument();
  });

  it("A5, AIS-13: a failed request names what failed and what was kept, and Retry sends the last message again", async () => {
    const { user, startRefine } = open(
      withChat({
        messages: [userMessage],
        failed: {
          run_id: "run-0002",
          message: "The model did not answer in time.",
          kept: "Nothing was changed.",
          retryable: true,
        },
      }),
    );
    startRefine.mockResolvedValue(runView({ status: "running" }));
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    expect(within(dock).getByText(/The model did not answer in time\./)).toBeInTheDocument();
    await user.click(within(dock).getByRole("button", { name: "Retry" }));
    expect(startRefine).toHaveBeenCalledExactlyOnceWith(ID, {
      message: "Use our own terminology",
      scope_ids: [],
    });
  });

  it("A5, AIS-18: Cancel on a running request asks the backend to stop that run", async () => {
    const { user, cancelRun } = open(
      withChat({
        messages: [userMessage],
        pending: { run_id: "run-0002", status: "running", stage: null },
      }),
    );
    cancelRun.mockResolvedValue(runView({ status: "cancelling" }));
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.click(within(dock).getByRole("button", { name: "Cancel" }));
    expect(cancelRun).toHaveBeenCalledExactlyOnceWith(ID, "run-0002");
  });
});

describe("Conformance fixes on Refine: Live badge, toasts, focus, Retry scope, notes, Help", () => {
  const userMessage = {
    id: "m-1",
    role: "user" as const,
    text: "Use our own terminology",
    at: "2026-11-21T09:59:00.000Z",
    clarification: null,
    proposals: [],
  };
  const assistant = (status: "pending" | "applied") => ({
    id: "m-2",
    role: "assistant" as const,
    text: "I can rename that.",
    at: "2026-11-21T10:00:00.000Z",
    clarification: null,
    proposals: [
      {
        id: "p-1",
        op: "rename" as const,
        title: "Rename 1.2 Issue to Hand out",
        detail: "Clearer wording.",
        status,
        can_undo: true,
      },
    ],
  });
  const chatWith = (chat: Partial<NonNullable<FrameState["chat"]>>) => {
    const base = reviewState().chat as NonNullable<FrameState["chat"]>;
    return reviewState({ chat: { ...base, ...chat } });
  };

  it("A5: the open Refine panel carries no Live chip (removed on request)", async () => {
    const { user } = open(reviewState());
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    expect(within(dock).queryByText("Live")).toBeNull();
    expect(within(dock).queryByText("Reference run")).toBeNull();
  });
  it("FND-17, A5: after Apply focus moves to Undo, so it is not left on a button that is gone", async () => {
    const { box, read } = stateful(chatWith({ messages: [userMessage, assistant("pending")] }));
    const { user, applyProposal } = open(read);
    applyProposal.mockImplementation(async () => {
      box.current = chatWith({ messages: [userMessage, assistant("applied")] });
      return box.current;
    });
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.click(within(dock).getByRole("button", { name: "Apply" }));
    await waitFor(() => expect(within(dock).getByRole("button", { name: "Undo" })).toHaveFocus());
  });

  it("F4, FRM-16: after Apply the item reads Refined on the map", async () => {
    const { box, read } = stateful(chatWith({ messages: [userMessage, assistant("pending")] }));
    const { user, applyProposal } = open(read);
    applyProposal.mockImplementation(async () => {
      const nodes = mapNodes().map((node) =>
        node.id === "1.2"
          ? { ...node, name: "Hand out", status: "refined" as const, provenance: "Edited" as const }
          : node,
      );
      box.current = reviewState({
        map: mapView({ nodes }),
        chat: chatWith({ messages: [userMessage, assistant("applied")] }).chat,
      });
      return box.current;
    });
    await screen.findByText("This map is a hypothesis.");
    expect(within(pick("1.2")).queryByText("Refined")).toBeNull();
    await user.click(screen.getByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.click(within(dock).getByRole("button", { name: "Apply" }));
    await waitFor(() => expect(within(pick("1.2")).getByText("Refined")).toBeInTheDocument());
    expect(within(pick("1.2")).getByText("Hand out", { exact: false })).toBeInTheDocument();
  });

  it("FRM-16: Retry asks the same of the same part of the map even after the selection moved", async () => {
    const { box, read } = stateful(reviewState());
    const { user, startRefine } = open(read);
    startRefine.mockImplementation(async () => {
      box.current = chatWith({
        messages: [userMessage],
        failed: {
          run_id: "run-0002",
          message: "The model did not answer in time.",
          kept: "Nothing was changed.",
          retryable: true,
        },
      });
      return runView({ status: "failed" });
    });
    const aside = await select(user, "1.2");
    await user.click(within(aside).getByRole("button", { name: "Ask AI to Refine This" }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.type(within(dock).getByRole("textbox"), "Use our own terminology");
    await user.click(within(dock).getByRole("button", { name: /Send/ }));
    await within(dock).findByText(/The model did not answer in time\./);
    // the selection moves to another item: the scope on screen follows it
    await select(user, "1.1");
    expect(within(dock).getByText("Scope: 1.1 Request")).toBeInTheDocument();
    startRefine.mockClear();
    startRefine.mockResolvedValue(runView({ status: "running" }));
    await user.click(within(dock).getByRole("button", { name: "Retry" }));
    expect(startRefine).toHaveBeenCalledExactlyOnceWith(ID, {
      message: "Use our own terminology",
      scope_ids: ["1.2"],
    });
  });

  it("FND-13: the generator's notes are not shown on the review (removed on request)", async () => {
    open(reviewState({ map: mapView({ notes: ["Assumed one site.", "Left out facilities."] }) }));
    await screen.findByText("This map is a hypothesis.");
    expect(screen.queryByText(/Notes from the generator/)).toBeNull();
    expect(screen.queryByText(/Assumed one site/)).toBeNull();
  });
  it("FND-13: the warnings of an import are not shown as a box either (removed on request)", async () => {
    open(
      importedState({
        map: mapView({
          mode: "imported",
          framework: null,
          run_id: null,
          nodes: suppliedNodes(),
          notes: ["Two items in level 3 under 1.1 share a name: ids 1.1.1 and 1.1.2."],
        }),
      }),
    );
    await screen.findByText("Supplied model, imported as given.");
    expect(screen.queryByText("Notes on the model.")).toBeNull();
  });
  it("FND-04, A4: Help on a failed generation explains Cancel, Retry and Open reference data", async () => {
    const { user } = open(failedState());
    await screen.findByText("This run failed");
    await user.click(screen.getByRole("button", { name: "Help" }));
    const help = await screen.findByRole("complementary", { name: "Help" });
    expect(within(help).getByText(/Retry runs it again with what you entered/)).toBeInTheDocument();
    expect(
      within(help).getByText(/Open reference data opens the loaded SWIFT PTW/),
    ).toBeInTheDocument();
  });
});

describe("Second review fixes: Escape in the remove dialog, Retry keeps the draft, one press acts once", () => {
  it("F4, FND-17: Escape in the remove confirmation closes the dialog and keeps the form and the reason", async () => {
    const { user, removeNode } = open(reviewState());
    await screen.findByText("This map is a hypothesis.");
    const aside = await select(user, "1.2");
    await choose(user, aside, "Remove");
    await user.type(
      within(aside).getByLabelText("Reason for Removing It (required)"),
      "Out of scope",
    );
    await user.click(within(aside).getByRole("button", { name: "Remove Item" }));
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("alertdialog")).toBeNull();
    // the form is still open with what was typed, and nothing was removed
    expect(within(aside).getByLabelText("Reason for Removing It (required)")).toHaveValue(
      "Out of scope",
    );
    expect(removeNode).not.toHaveBeenCalled();
  });

  it("FRM-16: Retry does not wipe a new request being typed", async () => {
    const userMessage = {
      id: "m-1",
      role: "user" as const,
      text: "Use our own terminology",
      at: "2026-11-21T09:59:00.000Z",
      clarification: null,
      proposals: [],
    };
    const base = reviewState().chat as NonNullable<FrameState["chat"]>;
    const { user, startRefine } = open(
      reviewState({
        chat: {
          ...base,
          messages: [userMessage],
          failed: {
            run_id: "run-2",
            message: "Timed out.",
            kept: "Nothing was changed.",
            retryable: true,
          },
        },
      }),
    );
    startRefine.mockResolvedValue(runView({ status: "running" }));
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.type(within(dock).getByRole("textbox"), "Something else I am typing");
    await user.click(within(dock).getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(startRefine).toHaveBeenCalledTimes(1));
    expect(within(dock).getByRole("textbox")).toHaveValue("Something else I am typing");
  });

  it("A5: a double press on Apply acts once", async () => {
    const message = {
      id: "m-2",
      role: "assistant" as const,
      text: "I can rename that.",
      at: "2026-11-21T10:00:00.000Z",
      clarification: null,
      proposals: [
        {
          id: "p-1",
          op: "rename" as const,
          title: "Rename 1.2",
          detail: "Clearer.",
          status: "pending" as const,
          can_undo: true,
        },
      ],
    };
    const base = reviewState().chat as NonNullable<FrameState["chat"]>;
    const { user, applyProposal } = open(reviewState({ chat: { ...base, messages: [message] } }));
    let release: (state: FrameState) => void = () => undefined;
    applyProposal.mockImplementation(
      () =>
        new Promise((resolve) => {
          release = resolve;
        }),
    );
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.dblClick(within(dock).getByRole("button", { name: "Apply" }));
    expect(applyProposal).toHaveBeenCalledTimes(1);
    release(reviewState());
  });

  it("FND-17, A5: after Discard focus moves to the card, which has nothing else to do", async () => {
    const proposal = {
      id: "p-1",
      op: "rename" as const,
      title: "Rename 1.2",
      detail: "Clearer.",
      status: "pending" as const,
      can_undo: true,
    };
    const message = {
      id: "m-2",
      role: "assistant" as const,
      text: "I can rename that.",
      at: "2026-11-21T10:00:00.000Z",
      clarification: null,
      proposals: [proposal],
    };
    const base = reviewState().chat as NonNullable<FrameState["chat"]>;
    const { box, read } = stateful(reviewState({ chat: { ...base, messages: [message] } }));
    const { user, discardProposal } = open(read);
    discardProposal.mockImplementation(async () => {
      const settled = { ...message, proposals: [{ ...proposal, status: "discarded" as const }] };
      box.current = reviewState({ chat: { ...base, messages: [settled] } });
      return box.current;
    });
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    await user.click(within(dock).getByRole("button", { name: "Discard" }));
    await waitFor(() =>
      expect(within(dock).getByRole("group", { name: "Rename 1.2" })).toHaveFocus(),
    );
  });

  it("A5: a second press while the screen is still reading the new state does not apply again", async () => {
    const message = {
      id: "m-2",
      role: "assistant" as const,
      text: "I can rename that.",
      at: "2026-11-21T10:00:00.000Z",
      clarification: null,
      proposals: [
        {
          id: "p-1",
          op: "rename" as const,
          title: "Rename 1.2",
          detail: "Clearer.",
          status: "pending" as const,
          can_undo: true,
        },
      ],
    };
    const base = reviewState().chat as NonNullable<FrameState["chat"]>;
    const first = reviewState({ chat: { ...base, messages: [message] } });
    let reads = 0;
    let release: (state: FrameState) => void = () => undefined;
    const { user, applyProposal } = open(() => {
      reads += 1;
      if (reads === 1) return Promise.resolve(first);
      // the read after Apply is slow: Apply is still on the screen meanwhile
      return new Promise<FrameState>((resolve) => {
        release = resolve;
      });
    });
    applyProposal.mockResolvedValue(reviewState());
    await user.click(await screen.findByRole("button", { name: /Refine with AI/ }));
    const dock = await screen.findByRole("region", { name: "Refine with AI" });
    const apply = within(dock).getByRole("button", { name: "Apply" });
    await user.click(apply);
    await waitFor(() => expect(reads).toBe(2));
    await user.click(apply);
    expect(applyProposal).toHaveBeenCalledTimes(1);
    release(first);
  });
});

describe("The amber note can be closed (user request)", () => {
  it("FND-13, F4: the note has a Dismiss button; closing it gives the room back and it stays closed on the next visit", async () => {
    window.localStorage.clear();
    const { user, unmount } = open(reviewState());
    expect(await screen.findByText("This map is a hypothesis.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByText("This map is a hypothesis.")).toBeNull();
    // the chips still say Hypothesis on every item, so nothing is hidden by closing the note
    expect(within(pick("1.1")).getByText("Hypothesis")).toBeInTheDocument();
    unmount();
    open(reviewState());
    await screen.findByRole("button", { name: /Refine with AI/ });
    expect(screen.queryByText("This map is a hypothesis.")).toBeNull();
    window.localStorage.clear();
  });

  it("FND-13, UIR-02: the caution closed during review shows once more on the frozen baseline, in its own words, and not as a confirmation", async () => {
    window.localStorage.clear();
    const first = open(reviewState());
    await first.user.click(await screen.findByRole("button", { name: "Dismiss" }));
    first.unmount();
    const { user, unmount } = open(confirmedState());
    await screen.findByText("Baseline Version 0.1");
    expect(await screen.findByText("This map is a hypothesis.")).toBeInTheDocument();
    expect(screen.queryByText("Baseline confirmed.")).toBeNull();
    // and closing it there is remembered for the baseline
    await user.click(screen.getByRole("button", { name: "Dismiss" }));
    unmount();
    open(confirmedState());
    await screen.findByText("Baseline Version 0.1");
    expect(screen.queryByText("This map is a hypothesis.")).toBeNull();
    window.localStorage.clear();
  });

  it("FND-13: a browser that refuses storage still closes the note for this visit", async () => {
    window.localStorage.clear();
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    const { user } = open(reviewState());
    await user.click(await screen.findByRole("button", { name: "Dismiss" }));
    expect(screen.queryByText("This map is a hypothesis.")).toBeNull();
  });

  it("REF-10: the reference map has no handling note on the Frame screen", async () => {
    window.localStorage.clear();
    open(referenceState(), [referenceEntry()], REF_ID);
    await screen.findByText("Supplied model, imported as given.");
    expect(screen.queryByText(/BASF-confidential/)).toBeNull();
  });
});
