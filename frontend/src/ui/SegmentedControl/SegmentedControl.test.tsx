// HOM-14: the view switch is announced as pressed or not pressed.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { SegmentedControl } from "./SegmentedControl";

const OPTIONS = [
  { value: "cards", label: "Cards" },
  { value: "list", label: "List" },
] as const;

describe("SegmentedControl", () => {
  it("HOM-14: it is a named group and the chosen option is pressed", async () => {
    const { container } = render(
      <SegmentedControl label="View" options={[...OPTIONS]} value="cards" onChange={() => {}} />,
    );
    expect(screen.getByRole("group", { name: "View" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cards" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "List" })).toHaveAttribute("aria-pressed", "false");
    await expectNoAxeViolations(container);
  });

  it("choosing the other option with the mouse reports its value", async () => {
    const onChange = vi.fn();
    render(
      <SegmentedControl label="View" options={[...OPTIONS]} value="cards" onChange={onChange} />,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "List" }));
    expect(onChange).toHaveBeenCalledExactlyOnceWith("list");
  });

  it("HOM-14: it can be operated by keyboard alone", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(
      <SegmentedControl label="View" options={[...OPTIONS]} value="cards" onChange={onChange} />,
    );
    await user.tab();
    expect(screen.getByRole("button", { name: "Cards" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: "List" })).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(onChange).toHaveBeenCalledExactlyOnceWith("list");
  });
});
