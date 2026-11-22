// V4 (DSV-11): the disposition chips above the fit-gap table are toggle buttons that say how many
// rows have each value and announce pressed or not pressed (FND-17); a count is shown as it is given.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { FilterChips, type FilterChipOption } from "./FilterChips";

const OPTIONS: FilterChipOption[] = [
  { value: "fit", label: "Standard Fit", count: 4, variant: "green" },
  { value: "none", label: "Not Evidenced", count: 0, variant: "neutral" },
];

describe("FilterChips", () => {
  it("V4: it is a named group of toggle buttons that carry their counts in words", async () => {
    const { container } = render(
      <FilterChips
        label="Filter by disposition"
        options={OPTIONS}
        pressed={["fit"]}
        onToggle={() => {}}
      />,
    );
    expect(screen.getByRole("group", { name: "Filter by disposition" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Standard Fit (4)" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    // A recorded zero is a value and reads 0.
    expect(screen.getByRole("button", { name: "Not Evidenced (0)" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    await expectNoAxeViolations(container);
  });

  it("V4: compact keeps the same words, the count without brackets, and stays a named group", async () => {
    const { container } = render(
      <FilterChips
        compact
        label="Filter by disposition"
        options={OPTIONS}
        pressed={[]}
        onToggle={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: "Standard Fit 4" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Not Evidenced 0" })).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("V4: pressing a chip reports its value, with the mouse, and the next chip with the keyboard", async () => {
    const onToggle = vi.fn();
    const user = userEvent.setup();
    render(
      <FilterChips
        label="Filter by disposition"
        options={OPTIONS}
        pressed={[]}
        onToggle={onToggle}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Standard Fit (4)" }));
    await user.tab();
    await user.keyboard("{Enter}");
    expect(onToggle.mock.calls).toEqual([["fit"], ["none"]]);
  });
});
