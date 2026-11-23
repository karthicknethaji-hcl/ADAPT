// The Discover page of an initiative (spec 05 DIS-01 to DIS-08; stories D1, D2, S-F3, S-F7, S-F8) through
// the real routes, with the backend and the Discover API stubbed. The state the backend sends is the
// screen: Collect Evidence, Assess, the staged card, the findings. A spy that is reached is always
// given an answer: a spy with none would call the real function and reach for the network. Test data
// is synthetic.
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, type DiscoverState } from "../../api/discover";
import { expectNoAxeViolations } from "../../test/axe";
import {
  assessState,
  covered,
  discoverRun,
  discoverState,
  findingsState,
  notSupplied,
  readyState,
  referenceDiscoverState,
  runningState,
  source,
  stubDiscover,
} from "../../test/discoverFixtures";
import {
  deliverableRow,
  deliverablesState,
  stubDeliverables,
} from "../../test/deliverablesFixtures";
import { stubFindings } from "../../test/findingsFixtures";
import { homeEntry, referenceEntry, response } from "../../test/fixtures";
import { renderApp, stubBackend } from "../../test/renderApp";

afterEach(() => {
  vi.restoreAllMocks();
});

const ID = "ini-00000002";
const REF_ID = "ini-00000001";
const GUARD = "Live AI is off: data-handling clearance not recorded";
const NOTICE = "Live AI is on. Source pages and text are sent to the Anthropic API.";

type Answer = DiscoverState | (() => Promise<DiscoverState>);

/** Render the Discover page of the synthetic initiative with getDiscover answering as asked. */
function open(answer: Answer, id = ID) {
  const entry = id === REF_ID ? referenceEntry() : homeEntry({ id, name: "Synthetic discovery" });
  stubBackend(response([entry]));
  const stubs = stubDiscover(answer);
  const view = renderApp(`/initiatives/${id}/discover`);
  // A refused file is one the picker would not offer (a Word file); the drop can carry it anyway.
  return { ...stubs, ...view, user: userEvent.setup({ applyAccept: false }) };
}

const pdf = (name: string) => new File(["%PDF-1.7"], name, { type: "application/pdf" });
const main = () => screen.getByRole("main");
const start = () => screen.getByRole("button", { name: "Start As-Is Assessment" });
const toasts = () => screen.getByRole("region", { name: "Notifications" });

async function ready(heading = "Discover") {
  return screen.findByRole("heading", { level: 1, name: heading });
}

describe("D1, DIS-01: Collect Evidence, nothing added yet", () => {
  it("says what the prototype says, in the prototype's order, with the two sentences of DIS-01 exactly", async () => {
    open(discoverState());
    await ready();
    const zone = screen.getByRole("group", { name: "Add Your As-Is Evidence" });
    expect(
      within(zone).getByText(
        "Upload the training material, forms and procedures that show how the work is done today.",
      ),
    ).toBeInTheDocument();
    expect(
      within(zone).getByText(
        "Every step, role and control we find is traced back to its source page.",
      ),
    ).toBeInTheDocument();
    expect(within(zone).getByRole("button", { name: "Upload" })).toBeInTheDocument();
    expect(within(zone).queryByRole("button", { name: "Browse Files" })).toBeNull();
    expect(within(zone).getByText("or drop files here")).toBeInTheDocument();
    // Said once by the two sentences above; the zone does not repeat it.
    expect(
      screen.queryByText("Each source is logged with an ID and a role you can change."),
    ).toBeNull();
  });

  it("DIS-06: Start is disabled and the foot does not repeat what the empty zone says", async () => {
    open(discoverState());
    await ready();
    expect(screen.queryByText("Add your as-is evidence to start the assessment.")).toBeNull();
    expect(start()).toBeDisabled();
  });

  it("FND-03: the header is Discover with three steps, Assess current, no Collect Evidence step and no status chip", async () => {
    open(discoverState());
    await ready();
    const steps = within(screen.getByRole("navigation", { name: "Steps in Discover" }));
    expect(steps.queryByText("Collect Evidence")).toBeNull();
    expect(steps.getByText("Assess").closest("li")).toHaveAttribute("aria-current", "step");
    for (const name of ["Validate Findings", "Approve Baseline"]) {
      expect(steps.getByText(name)).toBeInTheDocument();
    }
    // UIR-04: the status chip is not in the header, and the Assess step has no artefact heading
    expect(within(main()).queryByText("In Progress")).toBeNull();
  });

  it("FND-07: a live initiative shows no Live chip and no Reference run badge, anywhere", async () => {
    open(discoverState());
    await ready();
    expect(screen.queryByText("Live")).toBeNull();
    expect(screen.queryByText("Reference run")).toBeNull();
    expect(screen.queryByRole("button", { name: /Download/ })).toBeNull();
  });

  it("DIS-02: several files are added one after another, then the Assess screen shows them", async () => {
    const { user, addSource, container } = open(discoverState());
    await ready();
    const order: string[] = [];
    addSource.mockImplementation((_id, file) => {
      order.push(file.name);
      return Promise.resolve(assessState());
    });
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (input === null) throw new Error("the file input is missing");
    await user.upload(input, [pdf("one.pdf"), pdf("two.pdf")]);
    expect(await screen.findByRole("table", { name: "As-Is Sources" })).toBeInTheDocument();
    expect(order).toEqual(["one.pdf", "two.pdf"]);
    expect(addSource).toHaveBeenCalledWith(ID, expect.any(File));
    await waitFor(() => expect(toasts()).toHaveTextContent("2 sources added."));
  });

  it("DIS-02: a refused file is named with the backend's plain reason, and nothing else changes", async () => {
    const { user, addSource, container } = open(discoverState());
    await ready();
    addSource.mockRejectedValue(
      new ApiError(
        "The backend refused the request (HTTP 422). Only PDF files can be added in this version.",
        422,
        null,
        "Only PDF files can be added in this version.",
      ),
    );
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (input === null) throw new Error("the file input is missing");
    await user.upload(input, new File(["x"], "notes.docx"));
    const banner = await screen.findByRole("alert");
    expect(banner).toHaveTextContent("notes.docx was not added");
    expect(banner).toHaveTextContent("Only PDF files can be added in this version.");
    expect(banner).not.toHaveTextContent("HTTP 422");
    // still the empty screen, still disabled
    expect(screen.getByRole("group", { name: "Add Your As-Is Evidence" })).toBeInTheDocument();
    expect(start()).toBeDisabled();
  });

  it("DIS-02: when one file of two is refused, the other is still added and the refusal is shown", async () => {
    const { user, addSource, container } = open(discoverState());
    await ready();
    addSource.mockImplementation((_id, file) =>
      file.name === "bad.pdf"
        ? Promise.reject(new ApiError("refused", 422, null, "This file is already a source."))
        : Promise.resolve(assessState()),
    );
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (input === null) throw new Error("the file input is missing");
    await user.upload(input, [pdf("bad.pdf"), pdf("good.pdf")]);
    expect(await screen.findByRole("table", { name: "As-Is Sources" })).toBeInTheDocument();
    expect(await screen.findByText("bad.pdf was not added")).toBeInTheDocument();
    expect(screen.getByText("This file is already a source.")).toBeInTheDocument();
  });

  it("S-F7: the empty screen passes axe as a whole page", async () => {
    const { container } = open(discoverState());
    await ready();
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("D1, DIS-03 to DIS-05: Assess, the sources and the reading coverage", () => {
  it("DIS-03: the sources are a real table with column headers, one row each, and no delete", async () => {
    open(assessState());
    await ready();
    const table = screen.getByRole("table", { name: "As-Is Sources" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((cell) => cell.textContent),
    ).toEqual(["Source", "File", "Role", "Pages", "Coverage"]);
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(5); // the header and four sources
    expect(within(rows[1] as HTMLElement).getByRole("rowheader")).toHaveTextContent("S1");
    expect(within(rows[1] as HTMLElement).getByText("deck-one.pdf")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /delete|remove/i })).toBeNull();
  });

  it("DIS-03: the role is a select with the four roles, set from the data, and a change is saved at once", async () => {
    const { user, setRole } = open(assessState());
    await ready();
    const select = screen.getByRole("combobox", { name: "Role of S1" });
    expect(select).toHaveValue("As-Is");
    expect(
      within(select)
        .getAllByRole("option")
        .map((option) => option.textContent),
    ).toEqual(["As-Is", "Reference", "Target", "Brief"]);
    setRole.mockResolvedValue(
      assessState({
        sources: assessState().sources.map((item) =>
          item.id === "S2" ? { ...item, role: "Target" } : item,
        ),
      }),
    );
    await user.selectOptions(screen.getByRole("combobox", { name: "Role of S2" }), "Target");
    expect(setRole).toHaveBeenCalledWith(ID, "S2", "Target");
    await waitFor(() =>
      expect(screen.getByRole("combobox", { name: "Role of S2" })).toHaveValue("Target"),
    );
    expect(toasts()).toHaveTextContent("Role of S2 set to Target.");
  });

  it("DIS-03: a role the backend refuses is said, and the select keeps the saved role", async () => {
    const { user, setRole } = open(assessState());
    await ready();
    setRole.mockRejectedValue(
      new ApiError(
        "refused",
        409,
        null,
        "An analysis is running, so documents cannot be changed now.",
      ),
    );
    await user.selectOptions(screen.getByRole("combobox", { name: "Role of S2" }), "Brief");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "An analysis is running, so documents cannot be changed now.",
    );
    expect(screen.getByRole("combobox", { name: "Role of S2" })).toHaveValue("As-Is");
  });

  it("DIS-04: the coverage numbers equal the data, in the legend, the total and every row", async () => {
    open(assessState());
    await ready();
    expect(screen.getByText("72 as text")).toBeInTheDocument();
    expect(screen.getByText("5 from images")).toBeInTheDocument();
    expect(screen.getByText("1 can't be read")).toBeInTheDocument();
    expect(
      screen.getByRole("img", {
        name: "Reading coverage across all sources: 72 read as text, 5 read from images, 1 can't be read",
      }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", {
        name: "Coverage of S1: 34 read as text, 5 read from images, 1 can't be read",
      }),
    ).toBeInTheDocument();
    const detail = within(screen.getByRole("region", { name: "Reading Coverage" }));
    expect(detail.getByText("Pages in Total").nextElementSibling).toHaveTextContent("78");
  });

  it("FND-06: Mentioned, Not Supplied reads Not recorded before the analysis has run, and no list is drawn", async () => {
    open(assessState());
    await ready();
    const region = within(screen.getByRole("region", { name: "Reading Coverage" }));
    expect(region.getByText("Mentioned, Not Supplied").nextElementSibling).toHaveTextContent(
      "Not recorded",
    );
    expect(region.queryByRole("list", { name: "Documents mentioned and not supplied" })).toBeNull();
  });

  it("FND-06: a file with no recorded coverage says Not recorded, not an empty bar", async () => {
    open(assessState({ sources: [source({ coverage: null })] }));
    await ready();
    const row = within(screen.getByRole("table", { name: "As-Is Sources" })).getAllByRole("row")[1];
    expect(within(row as HTMLElement).getByText("Not recorded")).toBeInTheDocument();
    expect(within(row as HTMLElement).queryByRole("img")).toBeNull();
  });

  it("DIS-07: after the analysis the documents are listed with Needed or Decide, labelled as the model's proposal", async () => {
    open(
      findingsState({
        mentioned_not_supplied: [
          notSupplied(),
          notSupplied({
            id: "NS-2",
            name: "Synthetic missing log",
            disposition: "Decide",
            source_id: "S2",
            location: "p. 1",
          }),
        ],
      }),
    );
    const { user } = { user: userEvent.setup() };
    await ready();
    // the findings screen is open; the Assess step goes back to the sources
    await user.click(screen.getByRole("button", { name: /Assess/ }));
    const region = within(await screen.findByRole("region", { name: "Reading Coverage" }));
    expect(region.getByText("Mentioned, Not Supplied").nextElementSibling).toHaveTextContent(
      "2 documents",
    );
    const list = region.getByRole("list", { name: "Documents mentioned and not supplied" });
    expect(within(list).getByText("Synthetic missing form")).toBeInTheDocument();
    expect(within(list).getByText("Needed")).toBeInTheDocument();
    expect(within(list).getByText("Decide")).toBeInTheDocument();
    expect(within(list).getAllByText("Proposed by the model")).toHaveLength(2);
    expect(region.getByText(/proposed by the model and can be changed/)).toBeInTheDocument();
  });

  it("DIS-05: the note about spot-checks and open items is shown, in the prototype's words", async () => {
    open(assessState());
    await ready();
    expect(
      screen.getByText(
        "Pages read from images get a spot-check in the findings. Pages that can't be read are listed as open items, so nothing is skipped silently.",
      ),
    ).toBeInTheDocument();
  });

  it("DIS-04: the counts are in the Reading Coverage panel, and the foot does not repeat them", async () => {
    open(assessState());
    await ready();
    expect(screen.queryByText(/^4 sources, 78 pages\./)).toBeNull();
    const panel = screen.getByRole("region", { name: "Reading Coverage" });
    expect(within(panel).getByText("Pages in Total")).toBeInTheDocument();
  });

  it("S-F3: the header has Assess current and no Collect Evidence step, and the sources screen passes axe", async () => {
    const { container } = open(assessState());
    await ready();
    const steps = within(screen.getByRole("navigation", { name: "Steps in Discover" }));
    expect(steps.queryByText("Collect Evidence")).toBeNull();
    expect(steps.getByText("Assess").closest("li")).toHaveAttribute("aria-current", "step");
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("DIS-02: with files added the drop zone is not a screen of its own, so a refused file leaves the sources in view", async () => {
    const { user, addSource, container } = open(assessState());
    await ready();
    addSource.mockRejectedValue(
      new ApiError("refused", 422, null, "This file is already added as S3."),
    );
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (input === null) throw new Error("the file input is missing");
    await user.upload(input, pdf("again.pdf"));
    expect(await screen.findByText("again.pdf was not added")).toBeInTheDocument();
    expect(screen.getByText("This file is already added as S3.")).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "As-Is Sources" })).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Add Your As-Is Evidence" })).toBeNull();
  });

  it("DIS-02, FND-17: a refusal can be closed, and only the one that was closed goes", async () => {
    const { user, addSource, container } = open(assessState());
    await ready();
    addSource.mockImplementation((_id, file) =>
      Promise.reject(new ApiError("refused", 422, null, `${file.name} is already added as S3.`)),
    );
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (input === null) throw new Error("the file input is missing");
    await user.upload(input, [pdf("one.pdf"), pdf("two.pdf")]);
    expect(await screen.findByText("one.pdf was not added")).toBeInTheDocument();
    expect(screen.getByText("two.pdf was not added")).toBeInTheDocument();
    const first = screen.getByText("one.pdf was not added").closest("[role=alert]") as HTMLElement;
    await user.click(within(first).getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByText("one.pdf was not added")).toBeNull();
    expect(screen.getByText("two.pdf was not added")).toBeInTheDocument();
    await user.click(
      within(
        screen.getByText("two.pdf was not added").closest("[role=alert]") as HTMLElement,
      ).getByRole("button", { name: "Dismiss" }),
    );
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByRole("table", { name: "As-Is Sources" })).toBeInTheDocument();
  });
});

describe("D1, DIS-06: acknowledging the pages that cannot be read", () => {
  const unreadWords = "I understand that 1 page can't be read and will be listed as an open item.";

  it("Start stays disabled until the box is ticked, and the foot says why", async () => {
    open(assessState());
    await ready();
    expect(screen.getByRole("checkbox", { name: unreadWords })).not.toBeChecked();
    expect(start()).toBeDisabled();
    expect(
      screen.getByText(/Acknowledge the pages that can't be read to start the assessment\./),
    ).toBeInTheDocument();
    expect(screen.getByText("Can't be read: S1 page 7.")).toBeInTheDocument();
  });

  it("ticking it from the keyboard records it and enables Start", async () => {
    const { user, acknowledgeUnread } = open(assessState());
    await ready();
    acknowledgeUnread.mockResolvedValue(
      assessState({
        unread: { ...assessState().unread, acknowledged: true, acknowledged_by: "local" },
        can_start: true,
        cannot_start_reason: null,
      }),
    );
    screen.getByRole("checkbox", { name: unreadWords }).focus();
    await user.keyboard(" ");
    expect(acknowledgeUnread).toHaveBeenCalledWith(ID);
    await waitFor(() => expect(start()).toBeEnabled());
    expect(screen.getByRole("checkbox", { name: unreadWords })).toBeChecked();
    expect(screen.queryByText(/Acknowledge the pages that can't be read to start/)).toBeNull();
  });

  it("no box is drawn when every page can be read", async () => {
    open(readyState());
    await ready();
    expect(screen.queryByRole("checkbox")).toBeNull();
  });

  it("the box counts several pages in the plural", async () => {
    open(
      assessState({
        unread: {
          ...assessState().unread,
          pages: [
            { source_id: "S1", pages: [7] },
            { source_id: "S2", pages: [2, 9] },
          ],
        },
      }),
    );
    await ready();
    expect(
      screen.getByRole("checkbox", {
        name: "I understand that 3 pages can't be read and will be listed as open items.",
      }),
    ).toBeInTheDocument();
  });
});

describe("D2, DIS-08, R1, R9: Start and why it is disabled", () => {
  it("a confirmed baseline and every page readable: Start goes to the staged card", async () => {
    const answers: DiscoverState[] = [readyState(), runningState()];
    const { user, startAssessment, getDiscover } = open(() =>
      Promise.resolve(answers.shift() ?? runningState()),
    );
    await ready();
    startAssessment.mockResolvedValue(undefined);
    start().focus();
    await user.keyboard("{Enter}");
    expect(startAssessment).toHaveBeenCalledWith(ID);
    expect(
      await screen.findByRole("heading", { name: "Running the As-Is Assessment" }),
    ).toBeInTheDocument();
    expect(getDiscover.mock.calls.length).toBeGreaterThanOrEqual(2);
  });

  it("R9: no confirmed baseline: a banner with a link to Frame, and Start disabled with the reason", async () => {
    open(
      readyState({
        baseline: {
          status: "not_confirmed",
          confirmed: false,
          version: null,
          current_version: null,
        },
        can_start: false,
        cannot_start_reason:
          "Confirm the capability map baseline in Frame before starting. Nothing was started.",
      }),
    );
    await ready();
    const banner = screen.getByText(/No capability map baseline is confirmed yet/).closest("div");
    expect(banner).not.toBeNull();
    expect(
      within(banner as HTMLElement).getByRole("link", { name: "Go to Frame" }),
    ).toHaveAttribute("href", `/initiatives/${ID}/frame`);
    expect(start()).toBeDisabled();
    expect(
      screen.getByText(/Confirm the capability map baseline in Frame to start the assessment\./),
    ).toBeInTheDocument();
  });

  it("R1: Live AI off: the foot states exactly the backend's text, names no setting, and says nothing was cleared", async () => {
    open(
      readyState({
        live_ai: { allowed: false, reason: GUARD, notice: null },
        can_start: false,
        cannot_start_reason: GUARD,
      }),
    );
    await ready();
    expect(screen.getByText(new RegExp(GUARD))).toBeInTheDocument();
    expect(start()).toBeDisabled();
    expect(main()).not.toHaveTextContent(/cleared/i);
    expect(main()).not.toHaveTextContent(/LIVE_AI|switch|\.env/);
  });

  it("R1: Live AI on: the notice is shown exactly as the backend wrote it", async () => {
    open(readyState({ live_ai: { allowed: true, reason: null, notice: NOTICE } }));
    await ready();
    expect(screen.getByText(NOTICE)).toBeInTheDocument();
    expect(main()).not.toHaveTextContent(/cleared/i);
  });

  it("DIS-02: no source with the role As-Is: Start is disabled and says so", async () => {
    open(
      readyState({
        sources: [source({ role: "Reference", coverage: covered(10) })],
        totals: { sources: 1, pages: 10, read_as_text: 10, read_from_images: 0, cannot_be_read: 0 },
        can_start: false,
        cannot_start_reason:
          "Add at least one source with the role As-Is before starting. Nothing was started.",
      }),
    );
    await ready();
    expect(start()).toBeDisabled();
    expect(screen.getByText(/Set at least one source to As-Is/)).toBeInTheDocument();
  });

  it("a start the backend refuses is said, and the screen stays", async () => {
    const { user, startAssessment } = open(readyState());
    await ready();
    startAssessment.mockRejectedValue(
      new ApiError("refused", 409, null, "An analysis is already running on this initiative."),
    );
    await user.click(start());
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "An analysis is already running on this initiative.",
    );
    expect(screen.getByRole("table", { name: "As-Is Sources" })).toBeInTheDocument();
  });

  it("R9: a stale link set: an amber Stale chip in the header and a banner naming both versions", async () => {
    open(
      findingsState({
        stale: { stale: true, links_made_against: "0.1", current_version: "0.2" },
      }),
    );
    await ready();
    expect(within(main()).getByText("Stale")).toBeInTheDocument();
    expect(
      screen.getByText(/made against map version 0\.1\. Frame now holds version 0\.2/),
    ).toBeInTheDocument();
  });
});

describe("D2, DIS-08, AIS-11 to AIS-13: the analysis running", () => {
  it("shows the card with the five stages by name, the counts the verifiers made, and the prototype's sentence", async () => {
    const { container } = open(runningState());
    await ready();
    expect(
      screen.getByRole("heading", { name: "Running the As-Is Assessment" }),
    ).toBeInTheDocument();
    const stages = within(screen.getByRole("list", { name: "Progress of this run" }));
    expect(stages.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Reading the documentsDone",
      "2Extracting steps and rolesIn progress",
      "3Building the process mapWaiting",
      "4Linking steps to the capability mapWaiting",
      "5Finding gaps and unknownsWaiting",
    ]);
    const counts = within(screen.getByRole("group", { name: "Units counted by the verifiers" }));
    expect(counts.getByText(/Proposed:/)).toHaveTextContent("Proposed: 12");
    expect(counts.getByText(/Verified:/)).toHaveTextContent("Verified: 9");
    expect(counts.getByText(/Rejected:/)).toHaveTextContent("Rejected: 3");
    expect(screen.getByText("Each step is checked against its source page.")).toBeInTheDocument();
    expect(main()).not.toHaveTextContent("Replaying a recorded run");
    expect(screen.queryByText("Live")).toBeNull();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("a count that is not recorded says Not recorded, not 0", async () => {
    open(
      runningState({
        run: discoverRun({ counts: { proposed: null, verified: null, rejected: null } }),
      }),
    );
    await ready();
    const counts = within(screen.getByRole("group", { name: "Units counted by the verifiers" }));
    expect(counts.getAllByText("Not recorded")).toHaveLength(3);
  });

  it("the finished steps of the header cannot be opened while it runs", async () => {
    open(runningState());
    await ready();
    const steps = within(screen.getByRole("navigation", { name: "Steps in Discover" }));
    for (const step of steps.queryAllByRole("button")) expect(step).toBeDisabled();
    expect(steps.getByText("Assess").closest("li")).toHaveAttribute("aria-current", "step");
  });

  it("Cancel asks the run to stop, by its id, and the state is read again", async () => {
    const { user, cancelRun, getDiscover } = open(runningState());
    await ready();
    cancelRun.mockResolvedValue(discoverRun({ status: "cancelling" }));
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(cancelRun).toHaveBeenCalledWith(ID, "run-0002");
    await waitFor(() => expect(getDiscover.mock.calls.length).toBeGreaterThanOrEqual(2));
  });

  it("the state is asked for again while it runs, and the findings appear when it is done", async () => {
    const answers: DiscoverState[] = [runningState(), findingsState()];
    open(() => Promise.resolve(answers.shift() ?? findingsState()));
    await ready();
    expect(
      await screen.findByRole("tab", { name: "Process Map" }, { timeout: 4000 }),
    ).toBeInTheDocument();
  });

  it("a missed read keeps the last state on screen", async () => {
    let calls = 0;
    const { getDiscover } = open(() => {
      calls += 1;
      return calls === 1 ? Promise.resolve(runningState()) : Promise.reject(new Error("offline"));
    });
    await ready();
    await waitFor(() => expect(getDiscover.mock.calls.length).toBeGreaterThanOrEqual(2), {
      timeout: 4000,
    });
    expect(
      screen.getByRole("heading", { name: "Running the As-Is Assessment" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("The Discover page could not be loaded")).toBeNull();
  });

  const failed = () =>
    assessState({
      run: discoverRun({
        status: "failed",
        stages: [
          { name: "Reading the documents", status: "done" },
          { name: "Extracting steps and roles", status: "failed" },
          { name: "Building the process map", status: "not_run" },
          { name: "Linking steps to the capability map", status: "not_run" },
          { name: "Finding gaps and unknowns", status: "not_run" },
        ],
        error: {
          kind: "timeout",
          message: "The model did not answer in time.",
          retryable: true,
          kept: "9 verified units were kept.",
        },
      }),
      unread: { ...assessState().unread, acknowledged: true },
      can_start: true,
      can_retry: true,
      cannot_start_reason: null,
    });

  it("AIS-13: a failure names what failed and what was kept, and Retry runs only what failed", async () => {
    const { user, retryAssessment, container } = open(failed());
    await ready();
    const banner = screen.getByRole("alert");
    expect(banner).toHaveTextContent("The model did not answer in time.");
    expect(banner).toHaveTextContent("9 verified units were kept.");
    await expectNoAxeViolations(container, { wholePage: true });
    retryAssessment.mockResolvedValue(undefined);
    await user.click(within(banner).getByRole("button", { name: "Retry" }));
    expect(retryAssessment).toHaveBeenCalledWith(ID);
  });

  it("AIS-13: once the map is built, a later stage that did not finish is retried from the foot of the findings", async () => {
    const { user, retryAssessment } = open(findingsState({ can_retry: true, can_approve: false }));
    retryAssessment.mockResolvedValue(undefined);
    await ready();
    expect(screen.getByRole("button", { name: "Approve Baseline" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(retryAssessment).toHaveBeenCalledWith(ID);
  });

  it("AIS-13: with nothing to retry the foot has no Retry button", async () => {
    open(findingsState({ can_retry: false }));
    await ready();
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
  });

  it("AIS-11, O12: after a Retry the card shows the retry run's counts once the next read has them, never the earlier run's", async () => {
    const stopped = assessState({
      run: discoverRun({
        status: "partial",
        kept: 9,
        counts: { proposed: 4, verified: 4, rejected: 0 },
      }),
      unread: { ...assessState().unread, acknowledged: true },
      can_start: true,
      can_retry: true,
      cannot_start_reason: null,
    });
    const retryRun = (counts: {
      proposed: number | null;
      verified: number | null;
      rejected: number | null;
    }) => runningState({ run: discoverRun({ run_id: "run-0003", counts }) });
    const answers: DiscoverState[] = [
      stopped,
      retryRun({ proposed: null, verified: null, rejected: null }),
      retryRun({ proposed: 7, verified: 6, rejected: 1 }),
    ];
    const { user, retryAssessment } = open(() =>
      Promise.resolve(answers.shift() ?? retryRun({ proposed: 7, verified: 6, rejected: 1 })),
    );
    retryAssessment.mockResolvedValue(undefined);
    await ready();
    await user.click(screen.getAllByRole("button", { name: "Retry" })[0] as HTMLElement);
    const card = await screen.findByRole("heading", { name: "Running the As-Is Assessment" });
    expect(card).toBeInTheDocument();
    expect(screen.queryByText(/Proposed: 4/)).toBeNull(); // not the earlier run's counts
    expect(screen.getAllByText("Not recorded").length).toBeGreaterThanOrEqual(3);
    expect(
      await screen.findByText(/Proposed:\s*7/, undefined, { timeout: 4000 }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Verified:\s*6/)).toBeInTheDocument();
    expect(screen.getByText(/Rejected:\s*1/)).toBeInTheDocument();
  });

  it("AIS-12: a run stopped by the person says what was kept and offers Retry and the way back to the sources", async () => {
    const { user } = open(
      assessState({
        run: discoverRun({ status: "partial", kept: 9 }),
        unread: { ...assessState().unread, acknowledged: true },
        can_start: true,
        can_retry: true,
        cannot_start_reason: null,
      }),
    );
    await ready();
    expect(screen.getByText("Stopped by you: this result is partial")).toBeInTheDocument();
    expect(screen.getByText("9 verified units were kept.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Back to the Sources" }));
    expect(await screen.findByRole("table", { name: "As-Is Sources" })).toBeInTheDocument();
  });
});

describe("D3, FND-07, REF-10: the findings screen and the reference initiative", () => {
  it("opens on the findings with the four tabs, the Reference run badge and the handling note", async () => {
    const { container } = open(referenceDiscoverState(), REF_ID);
    await ready();
    expect(within(main()).getByText("Reference run")).toBeInTheDocument();
    expect(screen.queryByText("BASF-confidential working data; not hosted.")).toBeNull();
    const tabs = within(screen.getByRole("tablist", { name: "Discover findings" }));
    expect(tabs.getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
      "Process Map",
      "Roles and RACI",
      "Map vs Evidence",
      "Gaps and Questions",
    ]);
    expect(screen.queryByRole("tab", { name: "Solution Options" })).toBeNull();
    expect(screen.queryByText("Live")).toBeNull();
    expect(screen.queryByRole("button", { name: /Download/ })).toBeNull();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("DIS-10, DIS-20, DIS-31, DIS-33: the Process Map tab draws the map, and the three other tabs show their own findings", async () => {
    stubFindings();
    const { user } = open(referenceDiscoverState(), REF_ID);
    await ready();
    expect(screen.getByRole("region", { name: "Process map, swimlane" })).toBeInTheDocument();
    expect(screen.queryByText("Built in the next slice")).toBeNull();
    await user.click(screen.getByRole("tab", { name: "Roles and RACI" }));
    expect(
      await screen.findByRole("group", { name: "RACI matrix: steps by roles" }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Map vs Evidence" }));
    expect(await screen.findByText("1 Plan the work")).toBeInTheDocument();
    await user.click(screen.getByRole("tab", { name: "Gaps and Questions" }));
    expect(await screen.findByRole("heading", { name: "Open Items (3)" })).toBeInTheDocument();
    expect(screen.queryByText("Built in milestone M6")).toBeNull();
  });

  it("M8b, DLV-05: the header Download offers the formats of the open tab's deliverable", async () => {
    const xlsx = { id: "xlsx", label: "Excel Workbook (.xlsx)" };
    const csv = { id: "csv", label: "CSV (.zip of .csv files)" };
    stubDeliverables({
      deliverables: deliverablesState([
        deliverableRow("process", { exists: true, ready: true, reason: null, formats: [xlsx] }),
        deliverableRow("roles", { exists: true, ready: true, reason: null, formats: [xlsx, csv] }),
      ]),
    });
    stubFindings();
    const { user } = open(referenceDiscoverState(), REF_ID);
    await ready();
    await user.click(await screen.findByRole("button", { name: "Download" }));
    expect(screen.getAllByRole("menuitem").map((item) => item.textContent)).toEqual([
      "Excel Workbook (.xlsx)",
    ]);
    await user.keyboard("{Escape}");
    await user.click(screen.getByRole("tab", { name: "Roles and RACI" }));
    await user.click(await screen.findByRole("button", { name: "Download" }));
    expect(screen.getAllByRole("menuitem").map((item) => item.textContent)).toEqual([
      "Excel Workbook (.xlsx)",
      "CSV (.zip of .csv files)",
    ]);
  });

  it("the tabs are one tab stop and the arrow keys move between them", async () => {
    const { user } = open(referenceDiscoverState(), REF_ID);
    await ready();
    screen.getByRole("tab", { name: "Process Map" }).focus();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Roles and RACI" })).toHaveFocus();
    expect(screen.getByRole("tab", { name: "Roles and RACI" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });

  it("its Assess step is read-only: no role to change, no Start, no upload", async () => {
    const { user, container } = open(referenceDiscoverState(), REF_ID);
    await ready();
    await user.click(screen.getByRole("button", { name: /Assess/ }));
    expect(await screen.findByRole("table", { name: "As-Is Sources" })).toBeInTheDocument();
    expect(screen.queryByRole("combobox")).toBeNull();
    expect(screen.queryByRole("button", { name: "Start As-Is Assessment" })).toBeNull();
    expect(container.querySelector('input[type="file"]')).toBeNull();
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(within(main()).getByText("Reference run")).toBeInTheDocument();
    // what the file did not record says so
    const rows = within(screen.getByRole("table", { name: "As-Is Sources" })).getAllByRole("row");
    expect(within(rows[1] as HTMLElement).getAllByText("Not recorded").length).toBeGreaterThan(0);
    expect(within(rows[1] as HTMLElement).getByText("12")).toBeInTheDocument();
    // the totals it did not record are not printed as 0
    const region = within(screen.getByRole("region", { name: "Reading Coverage" }));
    expect(region.getByText("Pages in Total").nextElementSibling).toHaveTextContent("Not recorded");
    expect(region.getByText("Synthetic missing form")).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("the Assess step of the reference initiative shows read-only sources, with the way back to the findings", async () => {
    const { user, container } = open(referenceDiscoverState(), REF_ID);
    await ready();
    await user.click(screen.getByRole("button", { name: /Assess/ }));
    expect(await screen.findByRole("table", { name: "As-Is Sources" })).toBeInTheDocument();
    expect(container.querySelector('input[type="file"]')).toBeNull();
    await user.click(screen.getByRole("button", { name: "Back to the Findings" }));
    expect(await screen.findByRole("tab", { name: "Process Map" })).toBeInTheDocument();
  });

  it("DIS-02, DIS-03, FND-17: once the analysis has built the map the role selects and the upload button are off and say why, because the backend refuses both (M5 end-to-end check)", async () => {
    const { user, container } = open(findingsState());
    await ready();
    const NOTE = "Documents and roles are fixed once the analysis has built the map.";
    await user.click(screen.getByRole("button", { name: /^Assess/ }));
    const roles = await screen.findAllByRole("combobox", { name: /^Role of S/ });
    expect(roles.length).toBeGreaterThan(0);
    for (const role of roles) expect(role).toBeDisabled();
    expect(screen.getByText(NOTE)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Upload More Files" })).toBeDisabled();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("DIS-02, DIS-03: more files are added from the sources panel, without going back to Collect Evidence", async () => {
    const { user, addSource, container } = open(assessState());
    await ready();
    addSource.mockResolvedValue(assessState());
    const panel = screen.getByRole("region", { name: "As-Is Sources" });
    expect(within(panel).getByRole("button", { name: "Upload More Files" })).toBeEnabled();
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (input === null) throw new Error("the file input is missing");
    await user.upload(input, [pdf("three.pdf")]);
    await waitFor(() => expect(addSource).toHaveBeenCalledWith(ID, expect.any(File)));
    await waitFor(() => expect(toasts()).toHaveTextContent("1 source added."));
    expect(screen.getByRole("table", { name: "As-Is Sources" })).toBeInTheDocument();
  });

  it("DIS-03: the reference initiative's read-only sources offer no upload", async () => {
    open(referenceDiscoverState());
    await ready();
    expect(screen.queryByRole("button", { name: "Upload More Files" })).toBeNull();
  });

  it("DIS-03: the Assess foot says only why Start is off, not what the sources add up to", async () => {
    open(readyState());
    await ready();
    expect(screen.queryByText(/\d+ sources?, \d+ pages?\./)).toBeNull();
    expect(start()).toBeEnabled();
  });

  it("DIS-03: a file name written with underscores may break at them, and its text is unchanged (M5 end-to-end check)", async () => {
    const name = "synthetic_s1_equipment_loan_procedure.pdf";
    const { container } = open(assessState({ sources: [source({ file_name: name })] }));
    await ready();
    const cell = await screen.findByText(name);
    expect(cell.querySelectorAll("wbr").length).toBe(4);
    expect(cell.textContent).toBe(name);
    expect(container.querySelector("table")).not.toBeNull();
  });

  it("DIS-03: before the map is built the role selects are on", async () => {
    open(assessState());
    await ready();
    const roles = await screen.findAllByRole("combobox", { name: /^Role of S/ });
    for (const role of roles) expect(role).toBeEnabled();
    expect(screen.queryByText(/fixed once the analysis has built the map/)).toBeNull();
  });

  it("FND-17: opening the page from the rail moves focus to its title", async () => {
    const { user } = open(referenceDiscoverState(), REF_ID);
    await ready();
    await user.click(
      within(screen.getByRole("navigation", { name: /^Main/ })).getByRole("link", {
        name: "Overview",
      }),
    );
    await user.click(
      within(screen.getByRole("navigation", { name: /^Main/ })).getByRole("link", {
        name: "Discover",
      }),
    );
    const title = await screen.findByRole("heading", { level: 1, name: "Discover" });
    await waitFor(() => expect(title).toHaveFocus());
  });
});

describe("loading and failing to load", () => {
  it("a page that cannot be loaded says so and offers Retry", async () => {
    let calls = 0;
    const { user } = open(() => {
      calls += 1;
      return calls === 1
        ? Promise.reject(new ApiError("The backend could not be reached.", null))
        : Promise.resolve(discoverState());
    });
    expect(await screen.findByText("The Discover page could not be loaded")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Discover" })).toBeInTheDocument();
  });
});
