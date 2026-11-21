// S-F8 (FND-20, FND-23): StepNav is the one component for the steps of a phase. S-F1 (FND-03): it is
// what the phase header shows. FND-17: the state is words as well as a ring, the current step says
// so, and a step is reachable by keyboard only where it goes somewhere.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { StepNav, type StepNavStep } from "./StepNav";

const LABELS = ["Describe", "Generate", "Review and Confirm"];

function steps(currentIndex: number, onSelect?: () => void): StepNavStep[] {
  return LABELS.map((label, index) => ({
    label,
    state: index < currentIndex ? "done" : index === currentIndex ? "current" : "upcoming",
    onSelect: index < currentIndex ? onSelect : undefined,
  }));
}

describe("StepNav", () => {
  it("S-F8: it is a named navigation holding a list with one item per step, in order", () => {
    render(<StepNav label="Steps in Frame" steps={steps(0)} />);
    const nav = screen.getByRole("navigation", { name: "Steps in Frame" });
    const items = within(nav).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Describe: current",
      "Generate: not reached yet",
      "Review and Confirm: not reached yet",
    ]);
  });

  it.each([
    [0, ["current", "not reached yet", "not reached yet"]],
    [1, ["done", "current", "not reached yet"]],
    [2, ["done", "done", "current"]],
    [3, ["done", "done", "done"]],
  ])(
    "S-F8, FND-17: with step %i current each step says its state in words",
    (current, expected) => {
      render(<StepNav label="Steps" steps={steps(current)} />);
      const words = screen
        .getAllByRole("listitem")
        .map((item) => item.querySelector(".visually-hidden")?.textContent);
      expect(words).toEqual(expected.map((word) => `: ${word}`));
    },
  );

  it("S-F8, FND-17: only the current step has aria-current, and it is step", () => {
    render(<StepNav label="Steps" steps={steps(1)} />);
    const current = screen.getAllByRole("listitem", { current: "step" });
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveTextContent("Generate");
    expect(document.querySelectorAll("[aria-current]")).toHaveLength(1);
  });

  it("S-F8: with every step done there is no current step", () => {
    render(<StepNav label="Steps" steps={steps(3)} />);
    expect(document.querySelectorAll("[aria-current]")).toHaveLength(0);
  });

  it("S-F8: a done step with onSelect is a button, and pressing it goes to that step", async () => {
    const onSelect = vi.fn();
    render(<StepNav label="Steps" steps={steps(2, onSelect)} />);
    const buttons = screen.getAllByRole("button");
    expect(buttons.map((button) => button.textContent)).toEqual([
      "Describe: done",
      "Generate: done",
    ]);
    await userEvent.setup().click(screen.getByRole("button", { name: "Describe: done" }));
    expect(onSelect).toHaveBeenCalledTimes(1);
  });

  it("S-F8, FND-17: a step button works from the keyboard with Enter and with Space", async () => {
    const onSelect = vi.fn();
    const user = userEvent.setup();
    render(<StepNav label="Steps" steps={steps(1, onSelect)} />);
    await user.tab();
    expect(screen.getByRole("button", { name: "Describe: done" })).toHaveFocus();
    await user.keyboard("{Enter}");
    await user.keyboard(" ");
    expect(onSelect).toHaveBeenCalledTimes(2);
  });

  it("S-F8: a done step without onSelect, the current step and a step not reached are plain text", () => {
    render(<StepNav label="Steps" steps={steps(1)} />);
    expect(screen.queryAllByRole("button")).toHaveLength(0);
    expect(screen.queryAllByRole("link")).toHaveLength(0);
  });

  it("S-F8: onSelect on a current or upcoming step is ignored, so it stays plain text", () => {
    render(
      <StepNav
        label="Steps"
        steps={[
          { label: "Describe", state: "current", onSelect: vi.fn() },
          { label: "Generate", state: "upcoming", onSelect: vi.fn() },
        ]}
      />,
    );
    expect(screen.queryAllByRole("button")).toHaveLength(0);
  });

  it("S-F8: a done step marked disabled is a disabled button and does nothing", async () => {
    const onSelect = vi.fn();
    render(
      <StepNav
        label="Steps"
        steps={[
          { label: "Describe", state: "done", onSelect, disabled: true },
          { label: "Generate", state: "current" },
        ]}
      />,
    );
    const button = screen.getByRole("button", { name: "Describe: done" });
    expect(button).toBeDisabled();
    await userEvent.setup().click(button);
    expect(onSelect).not.toHaveBeenCalled();
  });

  it("S-F8, FND-17: each position passes axe", async () => {
    for (const current of [0, 1, 2, 3]) {
      const { container, unmount } = render(
        <StepNav label="Steps in Frame" steps={steps(current, () => undefined)} />,
      );
      await expectNoAxeViolations(container);
      unmount();
    }
  });
});
