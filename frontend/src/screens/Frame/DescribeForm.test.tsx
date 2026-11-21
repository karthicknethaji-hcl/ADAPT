// The New Initiative form in both modes (spec 04 FRM-01 to FRM-08; stories F1 and F3), rendered on
// its own with the two submit callbacks as spies. The Frame API calls the form makes itself (the
// import check and the template download) are stubbed; a spy with no answer would call the real
// function, so every spy that is reached is given one. Test data is synthetic.
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as frameApi from "../../api/frame";
import { ApiError, type ImportCheck } from "../../api/frame";
import { DescribeForm, type DescribeFormInitial } from "./DescribeForm";
import { INDUSTRIES } from "./industries";
import { KPI_MESSAGE } from "./kpi";

afterEach(() => {
  vi.restoreAllMocks();
});

const COUNTS = "1 top level, 2 groups, 3 capabilities, 3 sub-capabilities";

function importCheck(overrides: Partial<ImportCheck> = {}): ImportCheck {
  return {
    ok: true,
    summary: COUNTS,
    counts: { "1": 1, "2": 2, "3": 3, "4": 3 },
    declared: { "1": 1, "2": 2, "3": 3, "4": 3 },
    not_imported: [],
    warnings: [],
    problems: [],
    ...overrides,
  };
}

const sheet = (name = "model.xlsx") =>
  new File(["x"], name, {
    type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  });

function setup(props: { initial?: DescribeFormInitial; notice?: string } = {}) {
  const onGenerate = vi.fn<(form: frameApi.FrameForm) => Promise<void>>().mockResolvedValue();
  const onImport = vi
    .fn<(file: File, name: string, industry: string) => Promise<void>>()
    .mockResolvedValue();
  const view = render(<DescribeForm {...props} onGenerate={onGenerate} onImport={onImport} />);
  const user = userEvent.setup();
  return { ...view, user, onGenerate, onImport };
}

const field = (label: string) => screen.getByLabelText(label);
const generateButton = () => screen.getByRole("button", { name: "Generate Capability Map" });
const importButton = () => screen.getByRole("button", { name: "Import Model" });

type User = ReturnType<typeof userEvent.setup>;

async function fillRequired(user: User, about = true) {
  await user.type(field("Initiative Name (required)"), "Equipment loans");
  await user.type(field("Industry (required)"), "Insurance");
  if (about) {
    await user.type(
      field("What the Exercise Is About (required)"),
      "How equipment is requested and handed over.",
    );
  }
}

async function switchToImport(user: User) {
  await user.click(screen.getByRole("button", { name: "I Already Have One" }));
}

function fileInput(container: HTMLElement): HTMLInputElement {
  const input = container.querySelector<HTMLInputElement>('input[type="file"]');
  if (input === null) throw new Error("the file input is missing");
  return input;
}

describe("F1 Start an initiative: the form (FRM-01 to FRM-05)", () => {
  it("F1, FRM-01: the title, the line and the two-way choice are there, Generate chosen first", () => {
    setup();
    expect(screen.getByRole("heading", { level: 1, name: "New Initiative" })).toBeInTheDocument();
    expect(
      screen.getByText(
        "Tell us about the exercise. The capability map starts from what you write.",
      ),
    ).toBeInTheDocument();
    const choice = screen.getByRole("group", { name: "How to get the capability map" });
    expect(within(choice).getByRole("button", { name: "Generate It for Me" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(within(choice).getByRole("button", { name: "I Already Have One" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
  });

  it("F1, FRM-02: the form starts empty, with nothing prefilled", () => {
    setup();
    for (const label of [
      "Initiative Name (required)",
      "Industry (required)",
      "What the Exercise Is About (required)",
      "Who It Is For (optional)",
      "Current KPIs (optional)",
      "Anything Else We Should Know? (optional)",
    ]) {
      expect(field(label)).toHaveValue("");
    }
    expect(screen.queryByRole("button", { name: /^Remove / })).toBeNull();
  });

  it("F1, FRM-02, FRM-03: required fields say (required) and optional ones (optional), Who It Is For among them", () => {
    setup();
    expect(field("Initiative Name (required)")).toBeRequired();
    expect(field("Industry (required)")).toBeRequired();
    expect(field("What the Exercise Is About (required)")).toBeRequired();
    expect(screen.getAllByText("(required)")).toHaveLength(3);
    expect(screen.getAllByText("(optional)")).toHaveLength(3);
    // Who It Is For is optional and the product does not depend on it (FRM-03)
    expect(screen.queryByLabelText("Who It Is For (required)")).toBeNull();
    expect(field("Who It Is For (optional)")).not.toBeRequired();
    expect(field("Current KPIs (optional)")).not.toBeRequired();
    expect(field("Anything Else We Should Know? (optional)")).not.toBeRequired();
  });

  it("F1, FRM-03: Who It Is For says the roles are context for the generator, added with Enter", async () => {
    const { user } = setup();
    expect(
      screen.getByText(
        "Roles or functions, if you know them. They are given to the map generator as context. Press Enter to add each one.",
      ),
    ).toBeInTheDocument();
    await user.type(field("Who It Is For (optional)"), "Borrower{Enter}Lender{Enter}");
    expect(screen.getByRole("button", { name: "Remove Borrower" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Remove Lender" })).toBeInTheDocument();
  });

  it("F1, FRM-05: with Initiative Name empty the button is disabled and a line says what is missing", async () => {
    const { user } = setup();
    expect(generateButton()).toBeDisabled();
    expect(screen.getByText("Add a name and an industry to continue.")).toBeInTheDocument();
    // everything else is valid, the name is still empty
    await user.type(field("Industry (required)"), "Insurance");
    await user.type(field("What the Exercise Is About (required)"), "Loans.");
    expect(generateButton()).toBeDisabled();
    expect(screen.getByText("Add a name and an industry to continue.")).toBeInTheDocument();
  });

  it("F1, FRM-05: an empty industry holds the button too, then the hint asks for the exercise, then it goes", async () => {
    const { user } = setup();
    await user.type(field("Initiative Name (required)"), "Equipment loans");
    expect(generateButton()).toBeDisabled();
    expect(screen.getByText("Add a name and an industry to continue.")).toBeInTheDocument();
    await user.type(field("Industry (required)"), "Insurance");
    expect(generateButton()).toBeDisabled();
    expect(screen.queryByText("Add a name and an industry to continue.")).toBeNull();
    expect(screen.getByText("Describe the exercise to continue.")).toBeInTheDocument();
    await user.type(field("What the Exercise Is About (required)"), "Loans.");
    expect(generateButton()).toBeEnabled();
    expect(screen.queryByText(/to continue\./)).toBeNull();
  });

  it("F1, FRM-05: a name that is only spaces does not count", async () => {
    const { user } = setup();
    await user.type(field("Initiative Name (required)"), "   ");
    await user.type(field("Industry (required)"), "Insurance");
    await user.type(field("What the Exercise Is About (required)"), "Loans.");
    expect(generateButton()).toBeDisabled();
  });

  it("F1, FRM-03: Who It Is For left empty still enables the button, and nothing is sent for it", async () => {
    const { user, onGenerate } = setup();
    await fillRequired(user);
    expect(generateButton()).toBeEnabled();
    await user.click(generateButton());
    expect(onGenerate).toHaveBeenCalledExactlyOnceWith({
      mode: "generate",
      name: "Equipment loans",
      industry: "Insurance",
      exercise_about: "How equipment is requested and handed over.",
      who_for: [],
      kpis: [],
      extra_context: "",
    });
  });

  it("F1, FRM-02, FRM-03, FRM-04: the roles, the KPI names and the extra words are all sent with the form", async () => {
    const { user, onGenerate } = setup();
    await fillRequired(user);
    await user.type(field("Who It Is For (optional)"), "Borrower{Enter}");
    await user.type(field("Current KPIs (optional)"), "Permit turnaround{Enter}");
    await user.type(field("Anything Else We Should Know? (optional)"), "Use a public framework.");
    await user.click(generateButton());
    expect(onGenerate).toHaveBeenCalledExactlyOnceWith({
      mode: "generate",
      name: "Equipment loans",
      industry: "Insurance",
      exercise_about: "How equipment is requested and handed over.",
      who_for: ["Borrower"],
      kpis: ["Permit turnaround"],
      extra_context: "Use a public framework.",
    });
  });

  it("F1, FRM-04: a KPI typed with a figure is refused with the message under the field, and not added", async () => {
    const { user } = setup();
    await user.type(field("Current KPIs (optional)"), "Cost down 12%{Enter}");
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent(
      "KPIs are names only. Remove the figure and add the name, for example Permit turnaround.",
    );
    expect(KPI_MESSAGE).toBe(
      "KPIs are names only. Remove the figure and add the name, for example Permit turnaround.",
    );
    // under the KPI field, and wired to it
    expect(field("Current KPIs (optional)")).toHaveAccessibleDescription(
      expect.stringContaining("KPIs are names only."),
    );
    expect(field("Current KPIs (optional)")).toBeInvalid();
    expect(screen.queryByRole("button", { name: "Remove Cost down 12%" })).toBeNull();
  });

  it("F1, FRM-04: a name with an identifier in it is added, and the refusal goes", async () => {
    const { user } = setup();
    const kpis = field("Current KPIs (optional)");
    await user.type(kpis, "Cost down 12%{Enter}");
    expect(screen.getByRole("alert")).toBeInTheDocument();
    await user.clear(kpis);
    await user.type(kpis, "ISO 45001 compliance{Enter}");
    expect(screen.getByRole("button", { name: "Remove ISO 45001 compliance" })).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("button", { name: "Remove Cost down 12%" })).toBeNull();
  });

  it("F1, FRM-04: the form does not submit while a refused KPI sits in the box", async () => {
    const { user, onGenerate } = setup();
    await fillRequired(user);
    await user.type(field("Current KPIs (optional)"), "4 days{Enter}");
    expect(screen.getByRole("alert")).toHaveTextContent("KPIs are names only.");
    expect(onGenerate).not.toHaveBeenCalled();
  });

  it("F1, FRM-02: the Industry box offers the list and takes a value outside it", async () => {
    const { user, container, onGenerate } = setup();
    const industry = field("Industry (required)");
    const listId = industry.getAttribute("list");
    expect(listId).not.toBeNull();
    const list = container.querySelector(`datalist[id="${listId}"]`);
    expect(list).not.toBeNull();
    const offered = Array.from(list?.querySelectorAll("option") ?? []).map(
      (option) => option.value,
    );
    expect(offered).toEqual([...INDUSTRIES]);
    expect(offered).toContain("Insurance");
    expect(screen.getByText("Pick from the list or type your own.")).toBeInTheDocument();
    // something that is not in the list is accepted
    await user.type(field("Initiative Name (required)"), "Sheep register");
    await user.type(industry, "Sheep farming");
    await user.type(field("What the Exercise Is About (required)"), "Counting sheep.");
    expect(generateButton()).toBeEnabled();
    await user.click(generateButton());
    expect(onGenerate).toHaveBeenCalledWith(expect.objectContaining({ industry: "Sheep farming" }));
  });

  it("F1, FRM-02: a field of the form that is given back comes with what was entered", () => {
    setup({
      initial: {
        mode: "generate",
        name: "Equipment loans",
        industry: "Insurance",
        inputs: {
          exercise_about: "How equipment is requested.",
          who_for: ["Borrower"],
          kpis: ["Turnaround"],
          extra_context: "More words.",
        },
      },
    });
    expect(field("Initiative Name (required)")).toHaveValue("Equipment loans");
    expect(field("Industry (required)")).toHaveValue("Insurance");
    expect(field("What the Exercise Is About (required)")).toHaveValue(
      "How equipment is requested.",
    );
    expect(field("Anything Else We Should Know? (optional)")).toHaveValue("More words.");
    expect(screen.getByRole("button", { name: "Remove Borrower" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Remove Turnaround" })).toBeInTheDocument();
    expect(generateButton()).toBeEnabled();
  });

  it("S-F7: a map that could not be started after the initiative was made is said above the form", () => {
    setup({ notice: "Live AI is switched off." });
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("The map was not started");
    expect(alert).toHaveTextContent("Live AI is switched off.");
  });

  it("S-F7, FRM-02: a refused submit names the field the backend names, under that field, with no HTTP wording", async () => {
    const { user, onGenerate } = setup();
    onGenerate.mockRejectedValue(
      new ApiError(
        "The backend refused the request (HTTP 422). An initiative with this name already exists.",
        422,
        "name",
      ),
    );
    await fillRequired(user);
    await user.click(generateButton());
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("An initiative with this name already exists.");
    expect(alert).not.toHaveTextContent("HTTP");
    expect(field("Initiative Name (required)")).toHaveAccessibleDescription(
      expect.stringContaining("An initiative with this name already exists."),
    );
    // what was typed is kept, and the button is usable again
    expect(field("Initiative Name (required)")).toHaveValue("Equipment loans");
    expect(generateButton()).toBeEnabled();
    // typing in that field takes the message away
    await user.type(field("Initiative Name (required)"), "s");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("S-F7: a refusal that names no field is said in a banner above the form, and nothing typed is lost", async () => {
    const { user, onGenerate } = setup();
    onGenerate.mockRejectedValue(
      new ApiError("The backend could not be reached, so nothing was saved.", null),
    );
    await fillRequired(user);
    await user.click(generateButton());
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Nothing was saved");
    expect(alert).toHaveTextContent("The backend could not be reached, so nothing was saved.");
    expect(field("What the Exercise Is About (required)")).toHaveValue(
      "How equipment is requested and handed over.",
    );
  });

  it("S-F7: a refusal that names a field the form does not have goes to the banner", async () => {
    const { user, onGenerate } = setup();
    onGenerate.mockRejectedValue(new ApiError("The thing was refused.", 422, "nothing_here"));
    await fillRequired(user);
    await user.click(generateButton());
    expect(await screen.findByRole("alert")).toHaveTextContent("Nothing was saved");
  });
});

describe("F3 Import a model: Import mode (FRM-06, FRM-07)", () => {
  it("F3, FRM-05, FRM-06: the switch shows the drop zone, the hint and no Who It Is For or KPI fields", async () => {
    const { user } = setup();
    await switchToImport(user);
    expect(screen.getByRole("button", { name: "I Already Have One" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("group", { name: "Add Your Capability Model" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Browse Files" })).toBeInTheDocument();
    expect(screen.queryByLabelText(/Who It Is For/)).toBeNull();
    expect(screen.queryByLabelText(/Current KPIs/)).toBeNull();
    expect(screen.queryByLabelText(/What the Exercise Is About/)).toBeNull();
    expect(screen.queryByLabelText(/Anything Else We Should Know/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Generate Capability Map" })).toBeNull();
    expect(importButton()).toBeDisabled();
    // the name and the industry are still wanted, and come first
    expect(screen.getByText("Add a name and an industry to continue.")).toBeInTheDocument();
    await user.type(field("Initiative Name (required)"), "Equipment loans");
    await user.type(field("Industry (required)"), "Insurance");
    expect(screen.getByText("Add the model to continue.")).toBeInTheDocument();
    expect(importButton()).toBeDisabled();
  });

  it("F3: the name and the industry carry over when the mode is switched back and forth", async () => {
    const { user } = setup();
    await user.type(field("Initiative Name (required)"), "Equipment loans");
    await user.type(field("Industry (required)"), "Insurance");
    await switchToImport(user);
    expect(field("Initiative Name (required)")).toHaveValue("Equipment loans");
    await user.click(screen.getByRole("button", { name: "Generate It for Me" }));
    expect(field("Industry (required)")).toHaveValue("Insurance");
    expect(field("Who It Is For (optional)")).toBeInTheDocument();
  });

  it("F3, FRM-07: a workbook whose counts match says Model added, with the counts, the file name and a way to choose another", async () => {
    const check = vi.spyOn(frameApi, "checkImport").mockResolvedValue(importCheck());
    const { user, container, onImport } = setup();
    await switchToImport(user);
    await user.type(field("Initiative Name (required)"), "Equipment loans");
    await user.type(field("Industry (required)"), "Insurance");
    const file = sheet();
    await user.upload(fileInput(container), file);
    expect(await screen.findByText("Model added.")).toBeInTheDocument();
    expect(check).toHaveBeenCalledExactlyOnceWith(file);
    expect(
      screen.getByText(`${COUNTS}. The counts match the totals declared in the file.`),
    ).toBeInTheDocument();
    expect(screen.getByText("File: model.xlsx")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Choose a different file" })).toBeInTheDocument();
    // the drop zone has given way to the result
    expect(screen.queryByRole("group", { name: "Add Your Capability Model" })).toBeNull();
    // the button is on, the hint is gone, and submitting sends the very file
    expect(importButton()).toBeEnabled();
    expect(screen.queryByText(/to continue\./)).toBeNull();
    await user.click(importButton());
    expect(onImport).toHaveBeenCalledExactlyOnceWith(file, "Equipment loans", "Insurance");
  });

  it("F3, FRM-07: extra columns and sheets are listed as not imported, and a warning is shown", async () => {
    vi.spyOn(frameApi, "checkImport").mockResolvedValue(
      importCheck({
        not_imported: ["column Notes", "sheet Scratch"],
        warnings: ["Two rows have no name."],
      }),
    );
    const { user, container } = setup();
    await switchToImport(user);
    await user.upload(fileInput(container), sheet());
    expect(await screen.findByText("Model added.")).toBeInTheDocument();
    expect(screen.getByText("Not imported: column Notes; sheet Scratch.")).toBeInTheDocument();
    expect(screen.getByText("Two rows have no name.")).toBeInTheDocument();
  });

  it("F3, FRM-07: a workbook whose counts differ says Model not added, names the difference and keeps nothing", async () => {
    vi.spyOn(frameApi, "checkImport").mockResolvedValue(
      importCheck({
        ok: false,
        summary: null,
        problems: ["The file says 3 sub-capabilities and holds 2."],
      }),
    );
    const { user, container, onImport } = setup();
    await switchToImport(user);
    await user.type(field("Initiative Name (required)"), "Equipment loans");
    await user.type(field("Industry (required)"), "Insurance");
    await user.upload(fileInput(container), sheet());
    expect(await screen.findByText("Model not added.")).toBeInTheDocument();
    expect(
      screen.getByText("The file says 3 sub-capabilities and holds 2. Nothing was kept."),
    ).toBeInTheDocument();
    expect(screen.queryByText("Model added.")).toBeNull();
    expect(importButton()).toBeDisabled();
    expect(screen.getByText("Add the model to continue.")).toBeInTheDocument();
    expect(onImport).not.toHaveBeenCalled();
  });

  it("F3: Choose a different file goes back to the drop zone and holds the button again", async () => {
    vi.spyOn(frameApi, "checkImport").mockResolvedValue(importCheck());
    const { user, container } = setup();
    await switchToImport(user);
    await user.type(field("Initiative Name (required)"), "Equipment loans");
    await user.type(field("Industry (required)"), "Insurance");
    await user.upload(fileInput(container), sheet());
    await user.click(await screen.findByRole("button", { name: "Choose a different file" }));
    expect(screen.getByRole("group", { name: "Add Your Capability Model" })).toBeInTheDocument();
    expect(screen.queryByText("Model added.")).toBeNull();
    expect(importButton()).toBeDisabled();
  });

  it("F3, S-F7: a file that cannot be checked is said in a banner and the drop zone is back", async () => {
    vi.spyOn(frameApi, "checkImport").mockRejectedValue(
      new ApiError("The file is not a workbook this version can read.", 400),
    );
    const { user, container } = setup();
    await switchToImport(user);
    await user.upload(fileInput(container), sheet());
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Nothing was saved");
    expect(alert).toHaveTextContent("The file is not a workbook this version can read.");
    expect(screen.getByRole("group", { name: "Add Your Capability Model" })).toBeInTheDocument();
  });

  it("F3: more than one file dropped is refused in words, and none is checked", async () => {
    const check = vi.spyOn(frameApi, "checkImport").mockResolvedValue(importCheck());
    const { user } = setup();
    await switchToImport(user);
    fireEvent.drop(screen.getByRole("group", { name: "Add Your Capability Model" }), {
      dataTransfer: { types: ["Files"], files: [sheet("a.xlsx"), sheet("b.xlsx")] },
    });
    expect(screen.getByRole("alert")).toHaveTextContent("Add one workbook at a time.");
    expect(check).not.toHaveBeenCalled();
  });

  it("F3, FRM-06: the import template is offered inside the drop zone and downloads when chosen", async () => {
    const template = vi.spyOn(frameApi, "downloadImportTemplate").mockResolvedValue();
    const { user } = setup();
    await switchToImport(user);
    const zone = screen.getByRole("group", { name: "Add Your Capability Model" });
    await user.click(within(zone).getByRole("button", { name: "Download the import template" }));
    expect(template).toHaveBeenCalledTimes(1);
  });

  it("F3, S-F7: a template that cannot be downloaded says why, and keeps the form", async () => {
    vi.spyOn(frameApi, "downloadImportTemplate").mockRejectedValue(
      new ApiError("The template could not be made.", 500),
    );
    const { user } = setup();
    await switchToImport(user);
    await user.click(screen.getByRole("button", { name: "Download the import template" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The template could not be made.");
    expect(screen.getByRole("group", { name: "Add Your Capability Model" })).toBeInTheDocument();
  });

  it("F3, S-F7: a refused import names the field under it, with the form kept", async () => {
    vi.spyOn(frameApi, "checkImport").mockResolvedValue(importCheck());
    const { user, container, onImport } = setup();
    onImport.mockRejectedValue(
      new ApiError(
        "The backend refused the request (HTTP 422). An initiative with this name already exists.",
        422,
        "name",
      ),
    );
    await switchToImport(user);
    await user.type(field("Initiative Name (required)"), "Equipment loans");
    await user.type(field("Industry (required)"), "Insurance");
    await user.upload(fileInput(container), sheet());
    await user.click(await screen.findByRole("button", { name: "Import Model" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "An initiative with this name already exists.",
    );
    expect(screen.getByText("Model added.")).toBeInTheDocument();
    expect(importButton()).toBeEnabled();
  });

  it("F3: the form comes back in Import mode when it was given one", () => {
    setup({
      initial: {
        mode: "import",
        name: "Equipment loans",
        industry: "Insurance",
        inputs: { exercise_about: "", who_for: [], kpis: [], extra_context: "" },
      },
    });
    expect(screen.getByRole("button", { name: "I Already Have One" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(field("Initiative Name (required)")).toHaveValue("Equipment loans");
    expect(screen.getByRole("group", { name: "Add Your Capability Model" })).toBeInTheDocument();
  });
});
