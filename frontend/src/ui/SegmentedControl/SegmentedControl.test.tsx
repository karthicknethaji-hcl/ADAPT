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

  it("S-F8: with no variant it is the pill switch of Home, unchanged", () => {
    render(
      <SegmentedControl label="View" options={[...OPTIONS]} value="cards" onChange={() => {}} />,
    );
    expect(screen.getByRole("group", { name: "View" }).className).toContain("group");
    expect(screen.getByRole("group", { name: "View" }).className).not.toContain("joined");
    expect(screen.getByRole("button", { name: "Cards" }).className).toContain("pill");
  });
});

describe("SegmentedControl, joined", () => {
  const MODES = [
    { value: "generate", label: "Generate It for Me" },
    { value: "import", label: "I Already Have One" },
  ] as const;

  it("S-F8, F1: it is one named group of toggle buttons, and the chosen one is pressed", async () => {
    const { container } = render(
      <SegmentedControl
        variant="joined"
        label="How to get the capability map"
        options={[...MODES]}
        value="generate"
        onChange={() => {}}
      />,
    );
    const group = screen.getByRole("group", { name: "How to get the capability map" });
    expect(group.className).toContain("joined");
    expect(screen.getAllByRole("button")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Generate It for Me" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "I Already Have One" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    await expectNoAxeViolations(container);
  });

  it("S-F8, F1: choosing the other option reports its value, and the chosen one changes", async () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <SegmentedControl
        variant="joined"
        label="Mode"
        options={[...MODES]}
        value="generate"
        onChange={onChange}
      />,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "I Already Have One" }));
    expect(onChange).toHaveBeenCalledExactlyOnceWith("import");
    rerender(
      <SegmentedControl
        variant="joined"
        label="Mode"
        options={[...MODES]}
        value="import"
        onChange={onChange}
      />,
    );
    expect(screen.getByRole("button", { name: "I Already Have One" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("button", { name: "I Already Have One" }).className).toMatch(/\bon\b/);
    expect(screen.getByRole("button", { name: "Generate It for Me" }).className).not.toMatch(
      /\bon\b/,
    );
  });

  it("S-F8, F1: it can be operated by keyboard alone", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(
      <SegmentedControl
        variant="joined"
        label="Mode"
        options={[...MODES]}
        value="generate"
        onChange={onChange}
      />,
    );
    await user.tab();
    expect(screen.getByRole("button", { name: "Generate It for Me" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: "I Already Have One" })).toHaveFocus();
    await user.keyboard(" ");
    expect(onChange).toHaveBeenCalledExactlyOnceWith("import");
  });

  it("an option can carry an icon beside its words, which stay its name", () => {
    render(
      <SegmentedControl
        variant="joined"
        label="View"
        options={[
          { value: "cards", label: "Cards", icon: "grid" },
          { value: "list", label: "List", icon: "list" },
        ]}
        value="cards"
        onChange={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: "Cards" })).toBeInTheDocument();
  });
});
