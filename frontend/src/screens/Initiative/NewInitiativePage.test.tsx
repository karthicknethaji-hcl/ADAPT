// The New Initiative page (spec 04 FRM-01 to FRM-10; stories F1, F2, F3, S-F7 and H4), through the
// real routes with the backend stubbed: submitting creates the initiative, then starts the map or
// keeps the workbook, then opens the initiative's Frame page. A spy that is reached is always given
// an answer: a spy with none would call the real function and reach for the network. Synthetic data.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as frameApi from "../../api/frame";
import { ApiError, type FrameForm } from "../../api/frame";
import { expectNoAxeViolations } from "../../test/axe";
import { homeEntry, response } from "../../test/fixtures";
import {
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
});

const NEW_ID = "ini-00000007";
const MADE = homeEntry({
  id: NEW_ID,
  name: "Equipment loans",
  industry: "Insurance",
  has_map: false,
  phases: ["current", "todo", "todo", "todo", "todo"],
});

const FORM: FrameForm = {
  mode: "generate",
  name: "Equipment loans",
  industry: "Insurance",
  exercise_about: "How equipment is requested and handed over.",
  who_for: [],
  kpis: [],
  extra_context: "",
};

const sheet = () =>
  new File(["x"], "model.xlsx", {
    type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  });

type User = ReturnType<typeof userEvent.setup>;

/** The list answers with the initiative that the submit makes, so its Frame page can open. */
function openNew(state = frameState()) {
  stubBackend(response([MADE]));
  const stubs = stubFrame(state);
  const view = renderApp("/initiatives/new");
  return { ...stubs, ...view, user: userEvent.setup() };
}

const field = (label: string) => screen.getByLabelText(label);

async function fillGenerate(user: User) {
  await user.type(field("Initiative Name (required)"), "Equipment loans");
  await user.type(field("Industry (required)"), "Insurance");
  await user.type(
    field("What the Exercise Is About (required)"),
    "How equipment is requested and handed over.",
  );
}

async function readyImport(user: User, container: HTMLElement) {
  await user.click(await screen.findByRole("button", { name: "I Already Have One" }));
  await user.type(field("Initiative Name (required)"), "Equipment loans");
  await user.type(field("Industry (required)"), "Insurance");
  const input = container.querySelector<HTMLInputElement>('input[type="file"]');
  if (input === null) throw new Error("the file input is missing");
  const file = sheet();
  await user.upload(input, file);
  await user.click(await screen.findByRole("button", { name: "Import Model" }));
  return file;
}

/** The rail's Frame link of the open initiative: its address and whether it is the page shown. */
const frameLink = () =>
  within(screen.getByRole("navigation", { name: /^Main/ })).getByRole("link", { name: "Frame" });

describe("F1 New Initiative on its own page", () => {
  it("F1, FRM-01: the page is the form with the title, the line and the choice, and nothing prefilled", async () => {
    openNew();
    expect(
      await screen.findByRole("heading", { level: 1, name: "New Initiative" }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Tell us about the exercise. The capability map starts from what you write.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate It for Me" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "I Already Have One" })).toBeInTheDocument();
    expect(field("Initiative Name (required)")).toHaveValue("");
    expect(screen.getByRole("button", { name: "Generate Capability Map" })).toBeDisabled();
    expect(screen.getByText("Add a name and an industry to continue.")).toBeInTheDocument();
  });

  it("F1, FRM-05: the page's phase header shows Frame with Describe as the current step", async () => {
    openNew();
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    // the phase title is a level 2 over a form that has its own title, so there is one h1
    expect(screen.getByRole("heading", { level: 2, name: "Frame" })).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    const steps = screen.getByRole("navigation", { name: "Steps in Frame" });
    expect(within(steps).getByText("Describe").closest("li")).toHaveAttribute(
      "aria-current",
      "step",
    );
  });
});

describe("F2 Generate: submitting the form", () => {
  it("F2, FRM-09: Generate Capability Map creates the initiative, then starts the map, with the form, in that order", async () => {
    const generating = frameState({
      stage: "generating",
      run: runView(),
      badge: "live",
    });
    const { user, createInitiative, startGeneration } = openNew(generating);
    createInitiative.mockResolvedValue(MADE);
    startGeneration.mockResolvedValue(runView());
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    await fillGenerate(user);
    await user.click(screen.getByRole("button", { name: "Generate Capability Map" }));

    // the staged card is on the initiative's Frame page
    expect(await screen.findByText("Generating Your Capability Map")).toBeInTheDocument();
    expect(createInitiative).toHaveBeenCalledExactlyOnceWith(FORM);
    expect(startGeneration).toHaveBeenCalledExactlyOnceWith(NEW_ID, FORM);
    const created = createInitiative.mock.invocationCallOrder[0];
    const started = startGeneration.mock.invocationCallOrder[0];
    expect(created).toBeDefined();
    expect(started).toBeDefined();
    expect((created ?? 0) < (started ?? 0)).toBe(true);
    // the address is the new initiative's Frame page, and the rail names it
    expect(frameLink()).toHaveAttribute("href", `/initiatives/${NEW_ID}/frame`);
    expect(frameLink()).toHaveAttribute("aria-current", "page");
    expect(screen.queryByRole("heading", { name: "New Initiative" })).toBeNull();
  });

  it("F1, FRM-03, FRM-04: the roles and the KPI names go to the new initiative and to the map", async () => {
    const { user, createInitiative, startGeneration } = openNew(
      frameState({ stage: "generating", run: runView(), badge: "live" }),
    );
    createInitiative.mockResolvedValue(MADE);
    startGeneration.mockResolvedValue(runView());
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    await fillGenerate(user);
    await user.type(field("Who It Is For (optional)"), "Borrower{Enter}");
    await user.type(field("Current KPIs (optional)"), "Permit turnaround{Enter}");
    await user.click(screen.getByRole("button", { name: "Generate Capability Map" }));
    await screen.findByText("Generating Your Capability Map");
    const sent = { ...FORM, who_for: ["Borrower"], kpis: ["Permit turnaround"] };
    expect(createInitiative).toHaveBeenCalledExactlyOnceWith(sent);
    expect(startGeneration).toHaveBeenCalledExactlyOnceWith(NEW_ID, sent);
  });

  it("S-F7, FRM-10: when the map cannot be started after the initiative was made, the Frame page opens with the reason and the form", async () => {
    // what the backend gives back for an initiative that was made and has no map
    const { user, createInitiative, startGeneration } = openNew(
      frameState({
        name: FORM.name,
        industry: FORM.industry,
        inputs: {
          exercise_about: FORM.exercise_about,
          who_for: [],
          kpis: [],
          extra_context: "",
        },
      }),
    );
    createInitiative.mockResolvedValue(MADE);
    startGeneration.mockRejectedValue(
      new ApiError("Live AI is switched off, so no map was started.", 409),
    );
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    await fillGenerate(user);
    await user.click(screen.getByRole("button", { name: "Generate Capability Map" }));

    const banner = await screen.findByRole("alert");
    expect(banner).toHaveTextContent("The map was not started");
    expect(banner).toHaveTextContent("Live AI is switched off, so no map was started.");
    // it navigated: the rail's Frame link is the open page and the form still holds the inputs
    expect(frameLink()).toHaveAttribute("href", `/initiatives/${NEW_ID}/frame`);
    expect(frameLink()).toHaveAttribute("aria-current", "page");
    expect(await screen.findByRole("textbox", { name: /Initiative Name/ })).toHaveValue(
      "Equipment loans",
    );
    expect(field("What the Exercise Is About (required)")).toHaveValue(FORM.exercise_about);
    // the initiative was made once: a second try on this page does not make a second one
    expect(createInitiative).toHaveBeenCalledTimes(1);
    expect(startGeneration).toHaveBeenCalledTimes(1);
  });

  it("S-F7: a refusal that names the name is shown under Initiative Name, and no map is started", async () => {
    const { user, createInitiative, startGeneration } = openNew();
    createInitiative.mockRejectedValue(
      new ApiError(
        "The backend refused the request (HTTP 422). An initiative with this name already exists.",
        422,
        "name",
      ),
    );
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    await fillGenerate(user);
    await user.click(screen.getByRole("button", { name: "Generate Capability Map" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("An initiative with this name already exists.");
    expect(alert).not.toHaveTextContent("HTTP");
    expect(field("Initiative Name (required)")).toHaveAccessibleDescription(
      expect.stringContaining("An initiative with this name already exists."),
    );
    expect(startGeneration).not.toHaveBeenCalled();
    // still on the form, with what was typed
    expect(screen.getByRole("heading", { level: 1, name: "New Initiative" })).toBeInTheDocument();
    expect(field("What the Exercise Is About (required)")).toHaveValue(
      "How equipment is requested and handed over.",
    );
  });

  it("S-F7: a refusal with no field is a banner titled Nothing was saved, and the page stays", async () => {
    const { user, createInitiative, startGeneration } = openNew();
    createInitiative.mockRejectedValue(
      new ApiError("The backend could not be reached, so nothing was saved.", null),
    );
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    await fillGenerate(user);
    await user.click(screen.getByRole("button", { name: "Generate Capability Map" }));
    const banner = await screen.findByRole("alert");
    expect(banner).toHaveTextContent("Nothing was saved");
    expect(banner).toHaveTextContent("The backend could not be reached, so nothing was saved.");
    expect(startGeneration).not.toHaveBeenCalled();
    expect(screen.getByRole("heading", { level: 1, name: "New Initiative" })).toBeInTheDocument();
  });
});

describe("F3 Import: submitting the form", () => {
  it("F3, FRM-06, FRM-08: Import Model creates the initiative from the file and opens its map", async () => {
    const imported = reviewState({
      mode: "import",
      badge: null,
      map: mapView({
        mode: "imported",
        framework: null,
        run_id: null,
        nodes: mapNodes({
          origin: "supplied",
          status: "supplied",
          basis: "Stated",
          provenance: "Manual",
          why: null,
        }),
      }),
    });
    const { user, container, createByImport, createInitiative } = openNew(imported);
    vi.spyOn(frameApi, "checkImport").mockResolvedValue({
      ok: true,
      summary: "1 top level, 2 groups, 3 capabilities, 3 sub-capabilities",
      counts: { "1": 1, "2": 2, "3": 3, "4": 3 },
      declared: { "1": 1, "2": 2, "3": 3, "4": 3 },
      not_imported: [],
      warnings: [],
      problems: [],
    });
    createByImport.mockResolvedValue(MADE);
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    const file = await readyImport(user, container);

    expect(createByImport).toHaveBeenCalledExactlyOnceWith(file, "Equipment loans", "Insurance");
    expect(createInitiative).not.toHaveBeenCalled();
    // the supplied map is on the Frame page of the new initiative
    expect(await screen.findByText("Supplied model, imported as given.")).toBeInTheDocument();
    expect(frameLink()).toHaveAttribute("href", `/initiatives/${NEW_ID}/frame`);
    expect(frameLink()).toHaveAttribute("aria-current", "page");
  });

  it("F3, S-F7: a refused import names the field and stays on the form with the model still added", async () => {
    const { user, container, createByImport } = openNew();
    vi.spyOn(frameApi, "checkImport").mockResolvedValue({
      ok: true,
      summary: "1 top level, 2 groups, 3 capabilities, 3 sub-capabilities",
      counts: { "1": 1, "2": 2, "3": 3, "4": 3 },
      declared: { "1": 1, "2": 2, "3": 3, "4": 3 },
      not_imported: [],
      warnings: [],
      problems: [],
    });
    createByImport.mockRejectedValue(
      new ApiError("An initiative with this name already exists.", 422, "name"),
    );
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    await readyImport(user, container);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "An initiative with this name already exists.",
    );
    expect(screen.getByText("Model added.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "New Initiative" })).toBeInTheDocument();
  });
});

describe("S-F8, FND-17: the form passes axe as a whole page, in both modes", () => {
  it("F1: Generate mode", async () => {
    const { container } = openNew();
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("F1: Generate mode with a refused KPI showing", async () => {
    const { container, user } = openNew();
    await screen.findByRole("heading", { level: 1, name: "New Initiative" });
    await user.type(field("Current KPIs (optional)"), "Cost down 12%{Enter}");
    expect(screen.getByRole("alert")).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("F3: Import mode, empty and with a file checked", async () => {
    const { container, user } = openNew();
    vi.spyOn(frameApi, "checkImport").mockResolvedValue({
      ok: true,
      summary: "1 top level, 2 groups, 3 capabilities, 3 sub-capabilities",
      counts: { "1": 1, "2": 2, "3": 3, "4": 3 },
      declared: { "1": 1, "2": 2, "3": 3, "4": 3 },
      not_imported: ["column Notes"],
      warnings: [],
      problems: [],
    });
    await user.click(await screen.findByRole("button", { name: "I Already Have One" }));
    await expectNoAxeViolations(container, { wholePage: true });
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (input === null) throw new Error("the file input is missing");
    await user.upload(input, sheet());
    await screen.findByText("Model added.");
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("F3: Import mode with a refused file", async () => {
    const { container, user } = openNew();
    vi.spyOn(frameApi, "checkImport").mockResolvedValue({
      ok: false,
      summary: null,
      counts: {},
      declared: {},
      not_imported: [],
      warnings: [],
      problems: ["The file says 3 sub-capabilities and holds 2."],
    });
    await user.click(await screen.findByRole("button", { name: "I Already Have One" }));
    const input = container.querySelector<HTMLInputElement>('input[type="file"]');
    if (input === null) throw new Error("the file input is missing");
    await user.upload(input, sheet());
    await screen.findByText("Model not added.");
    await expectNoAxeViolations(container, { wholePage: true });
  });
});
