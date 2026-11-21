// HOM-06, FND-06, FND-07: the Home card. A count with no record is Not recorded, never 0, and a
// reference initiative carries the Reference run badge.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { KebabMenu } from "../KebabMenu/KebabMenu";
import { InitiativeCard, currentPhase, type PhaseStates } from "./InitiativeCard";

const PHASES: PhaseStates = ["done", "current", "todo", "todo", "todo"];

function card(overrides: Partial<Parameters<typeof InitiativeCard>[0]> = {}) {
  return (
    <InitiativeCard
      name="Synthetic initiative"
      industry="Synthetic industry"
      badge={null}
      phases={PHASES}
      updated="Updated 2 days ago"
      openItems={4}
      next="Confirm the baseline"
      onOpen={() => {}}
      {...overrides}
    />
  );
}

describe("InitiativeCard", () => {
  it("HOM-06: it shows the name, industry, progress, update, open items and next action", async () => {
    const { container } = render(card());
    expect(screen.getByRole("button", { name: "Synthetic initiative" })).toBeInTheDocument();
    expect(screen.getByText(/Synthetic industry/)).toBeInTheDocument();
    expect(
      screen.getByRole("list", { name: "Progress by phase for Synthetic initiative" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Updated 2 days ago")).toBeInTheDocument();
    expect(screen.getByText(/Open items: 4/)).toBeInTheDocument();
    expect(screen.getByText(/Next: Confirm the baseline/)).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("HOM-06, FND-06 (the component): an initiative with no recorded open items shows Not recorded, not 0", () => {
    render(card({ openItems: null }));
    expect(screen.getByText(/Open items:/)).toHaveTextContent("Open items: Not recorded");
    expect(screen.queryByText(/Open items: 0/)).toBeNull();
  });

  it("FND-06: a recorded zero is shown as 0", () => {
    render(card({ openItems: 0 }));
    expect(screen.getByText(/Open items:/)).toHaveTextContent("Open items: 0");
  });

  it("FND-06: a missing industry, update time and next action all read Not recorded", () => {
    render(card({ industry: null, updated: null, next: null }));
    expect(screen.getAllByText("Not recorded")).toHaveLength(3);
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

  it("HOM-06 (the component): it shows the current phase in words", () => {
    render(card({ phases: ["done", "done", "current", "todo", "todo"] }));
    expect(screen.getByText(/Phase:/)).toHaveTextContent("Phase: Design and Validate");
  });

  it("spec 03 5.2: with no phase current it shows the furthest one done, and with none it says Not recorded", () => {
    const { rerender } = render(card({ phases: ["done", "done", "todo", "todo", "todo"] }));
    expect(screen.getByText(/Phase:/)).toHaveTextContent("Phase: Discover");
    rerender(card({ phases: ["todo", "todo", "todo", "todo", "todo"] }));
    expect(screen.getByText(/Phase:/)).toHaveTextContent("Phase: Not recorded");
  });

  it("currentPhase takes the first phase marked current", () => {
    expect(currentPhase(["done", "current", "current", "todo", "todo"])).toBe("Discover");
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
