// HOM-06, FND-06, FND-07: the Home card. A count with no record is Not recorded, never 0, and a
// reference initiative carries the Reference run badge.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { KebabMenu } from "../KebabMenu/KebabMenu";
import { InitiativeCard, currentPhase, phaseLine, type PhaseStates } from "./InitiativeCard";

const PHASES: PhaseStates = ["done", "current", "todo", "todo", "todo"];

function card(overrides: Partial<Parameters<typeof InitiativeCard>[0]> = {}) {
  return (
    <InitiativeCard
      name="Synthetic initiative"
      industry="Synthetic industry"
      badge={null}
      phases={PHASES}
      updated="Updated 2 days ago"
      capabilities={14}
      openItems={4}
      deliverables={7}
      next="Confirm the baseline"
      onOpen={() => {}}
      {...overrides}
    />
  );
}

/** The value of one of the three counts, found by its label. */
function count(label: string): HTMLElement {
  const dd = screen.getByText(label, { selector: "dt" }).nextElementSibling;
  if (!(dd instanceof HTMLElement)) throw new Error(`no value for ${label}`);
  return dd;
}

describe("InitiativeCard", () => {
  it("HOM-06: it shows the name, industry, progress, the three counts, the update and the next action", async () => {
    const { container } = render(card());
    expect(screen.getByRole("button", { name: "Synthetic initiative" })).toBeInTheDocument();
    expect(screen.getByText("Synthetic industry")).toBeInTheDocument();
    expect(
      screen.getByRole("list", { name: "Progress by phase for Synthetic initiative" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Phase 2 of 5, Discover")).toBeInTheDocument();
    expect(count("Capabilities")).toHaveTextContent("14");
    expect(count("Open Items")).toHaveTextContent("4");
    expect(count("Deliverables")).toHaveTextContent("7");
    expect(screen.getByText("Updated 2 days ago")).toBeInTheDocument();
    expect(screen.getByText("Next:").parentElement).toHaveTextContent("Next: Confirm the baseline");
    await expectNoAxeViolations(container);
  });

  it("HOM-06, FND-06 (the component): a count with no record shows Not recorded, not 0 or None", () => {
    render(card({ capabilities: null, openItems: null, deliverables: null }));
    for (const label of ["Capabilities", "Open Items", "Deliverables"]) {
      expect(count(label)).toHaveTextContent("Not recorded");
    }
    expect(screen.queryByText("None")).toBeNull();
  });

  it("FND-06: a recorded zero is shown as 0", () => {
    render(card({ openItems: 0 }));
    expect(count("Open Items")).toHaveTextContent("0");
    expect(count("Open Items")).not.toHaveTextContent("Not recorded");
  });

  it("FND-06: a missing industry, update time, next action and every count all read Not recorded", () => {
    render(
      card({
        industry: null,
        updated: null,
        next: null,
        capabilities: null,
        openItems: null,
        deliverables: null,
      }),
    );
    expect(screen.getAllByText("Not recorded")).toHaveLength(6);
  });

  it("HOM-06, ruling H: a synthetic initiative carries the Synthetic badge and never Reference run", () => {
    render(card({ badge: "synthetic" }));
    expect(screen.getByText("Synthetic")).toBeInTheDocument();
    expect(screen.queryByText("Reference run")).toBeNull();
    expect(screen.queryByText("Live")).toBeNull();
  });

  it("a notice sits on the card in words", () => {
    render(card({ notice: <p>Could not be fully loaded</p> }));
    expect(screen.getByText("Could not be fully loaded")).toBeInTheDocument();
  });

  it("FND-07: the card carries Reference run, Live or no badge, and never both", () => {
    const { rerender } = render(card({ badge: null }));
    expect(screen.queryByText("Reference run")).toBeNull();
    expect(screen.queryByText("Live")).toBeNull();
    rerender(card({ badge: "reference" }));
    expect(screen.getByText("Reference run")).toBeInTheDocument();
    expect(screen.queryByText("Live")).toBeNull();
    rerender(card({ badge: "live" }));
    expect(screen.getByText("Live")).toBeInTheDocument();
    expect(screen.queryByText("Reference run")).toBeNull();
  });

  it("HOM-06 (the component): it shows the current phase in words, as the prototype does", () => {
    render(card({ phases: ["done", "done", "current", "todo", "todo"] }));
    expect(screen.getByText("Phase 3 of 5, Design and Validate")).toBeInTheDocument();
  });

  it("when every phase is done it says so, as the prototype does", () => {
    render(card({ phases: ["done", "done", "done", "done", "done"] }));
    expect(screen.getByText("All phases complete")).toBeInTheDocument();
  });

  it("the industry and the badge sit together in one row of chips under the name", () => {
    render(card({ badge: "reference" }));
    const industry = screen.getByText("Synthetic industry");
    const badge = screen.getByText("Reference run");
    expect(industry.parentElement).toBe(badge.parentElement);
  });

  it("spec 03 5.2: with no phase current it shows the furthest one done, and with none it says Not recorded", () => {
    const { rerender } = render(card({ phases: ["done", "done", "todo", "todo", "todo"] }));
    expect(screen.getByText("Phase 2 of 5, Discover")).toBeInTheDocument();
    rerender(card({ phases: ["todo", "todo", "todo", "todo", "todo"] }));
    expect(screen.queryByText(/Phase \d of 5/)).toBeNull();
    expect(screen.getAllByText("Not recorded")).toHaveLength(1);
  });

  it("currentPhase takes the first phase marked current", () => {
    expect(currentPhase(["done", "current", "current", "todo", "todo"])).toBe("Discover");
  });

  it("phaseLine words the phase as the prototype does, and is null with none recorded", () => {
    expect(phaseLine(["supplied", "current", "todo", "todo", "todo"])).toBe(
      "Phase 2 of 5, Discover",
    );
    expect(phaseLine(["done", "done", "done", "done", "done"])).toBe("All phases complete");
    expect(phaseLine(["todo", "todo", "todo", "todo", "todo"])).toBeNull();
  });

  it("HOM-09 (the component): opening is one click on the name", async () => {
    const onOpen = vi.fn();
    render(card({ onOpen }));
    await userEvent.setup().click(screen.getByRole("button", { name: "Synthetic initiative" }));
    expect(onOpen).toHaveBeenCalledTimes(1);
  });

  it("HOM-12 (the component): the actions menu slot shows a menu whose disabled items say why", async () => {
    const user = userEvent.setup();
    render(
      card({
        badge: "reference",
        menu: (
          <KebabMenu
            label="Actions for Synthetic initiative"
            items={[
              {
                id: "rename",
                label: "Rename",
                disabled: true,
                disabledReason: "The reference initiative cannot be renamed.",
              },
            ]}
          />
        ),
      }),
    );
    await user.click(screen.getByRole("button", { name: "Actions for Synthetic initiative" }));
    expect(screen.getByText("The reference initiative cannot be renamed.")).toBeVisible();
  });
});
