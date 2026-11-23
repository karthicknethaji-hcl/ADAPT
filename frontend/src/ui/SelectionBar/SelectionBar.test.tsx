// FND-17 (keyboard and screen reader) and BRV-11, BRV-12: the bar over a table with tick boxes.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { SelectionBar } from "./SelectionBar";

function bar(props: Partial<Parameters<typeof SelectionBar>[0]> = {}) {
  const onSelectAll = vi.fn();
  const onClear = vi.fn();
  const view = render(
    <SelectionBar
      label="Roles selection"
      selectable={68}
      selected={0}
      onSelectAll={onSelectAll}
      onClear={onClear}
      {...props}
    >
      <button type="button">Mark as Reviewed</button>
    </SelectionBar>,
  );
  return { ...view, onSelectAll, onClear };
}

describe("SelectionBar", () => {
  it("offers Select All Shown with the count when nothing is ticked", async () => {
    const { onSelectAll } = bar();
    await userEvent.click(screen.getByRole("button", { name: "Select All Shown (68)" }));
    expect(onSelectAll).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("says how many are ticked and offers Clear Selection when something is", async () => {
    const { onClear } = bar({ selected: 3 });
    expect(screen.getByRole("status")).toHaveTextContent("3 selected");
    expect(screen.queryByRole("button", { name: /Select All Shown/ })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Clear Selection" }));
    expect(onClear).toHaveBeenCalledTimes(1);
  });

  it("says how many ticked rows the filters hide", () => {
    bar({ selected: 3, hidden: 1 });
    expect(screen.getByRole("status")).toHaveTextContent("3 selected, 1 hidden by the filters");
  });

  it("turns Select All Shown off with the reason as its title while locked", () => {
    bar({ locked: "Version 0.1 is frozen." });
    const all = screen.getByRole("button", { name: "Select All Shown (68)" });
    expect(all).toBeDisabled();
    expect(all).toHaveAttribute("title", "Version 0.1 is frozen.");
  });

  it("draws nothing to select when no row can be ticked, and keeps the actions", () => {
    bar({ selectable: 0 });
    expect(screen.queryByRole("button", { name: /Select All Shown/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Mark as Reviewed" })).toBeInTheDocument();
  });

  it("is a named group and has no axe violation in either state", async () => {
    const { container, rerender, onSelectAll, onClear } = bar();
    expect(screen.getByRole("group", { name: "Roles selection" })).toBeInTheDocument();
    await expectNoAxeViolations(container);
    rerender(
      <SelectionBar
        label="Roles selection"
        selectable={68}
        selected={2}
        hidden={1}
        onSelectAll={onSelectAll}
        onClear={onClear}
      />,
    );
    await expectNoAxeViolations(container);
  });
});
