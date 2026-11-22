// V1 (DSV-01, DSV-03): the choices of Which Target Solution? and the suggestions are cards that are
// real radio buttons: named, one chosen, keyboard operable, and never colour alone (FND-17).
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Chip } from "../Chip/Chip";
import { RadioCardGroup, type RadioCardOption } from "./RadioCardGroup";

const OPTIONS: RadioCardOption[] = [
  { value: "a", title: "Yes, I Have One", description: "Describe the product." },
  {
    value: "b",
    title: "No, Suggest Options",
    aside: "Example Vendor, Cloud",
    description: "See products that fit.",
    notes: ["Watch out for: a synthetic limit."],
    extra: <Chip variant="amber">Verify Externally</Chip>,
  },
  { value: "c", title: "A disabled one", disabled: true },
];

describe("RadioCardGroup", () => {
  it("V1: it is a named radio group and each card is a radio named by its title", async () => {
    const { container } = render(
      <RadioCardGroup label="Target solution" options={OPTIONS} value="b" onChange={() => {}} />,
    );
    expect(screen.getByRole("radiogroup", { name: "Target solution" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Yes, I Have One" })).not.toBeChecked();
    expect(screen.getByRole("radio", { name: "No, Suggest Options" })).toBeChecked();
    expect(screen.getByRole("radio", { name: "A disabled one" })).toBeDisabled();
    await expectNoAxeViolations(container);
  });

  it("V1: the lines under the title describe the radio, so a screen reader hears them with it", () => {
    render(
      <RadioCardGroup label="Target solution" options={OPTIONS} value={null} onChange={() => {}} />,
    );
    expect(screen.getByRole("radio", { name: "No, Suggest Options" })).toHaveAccessibleDescription(
      /See products that fit\..*Watch out for: a synthetic limit\..*Verify Externally/,
    );
  });

  it("V1: clicking anywhere on a card chooses it", async () => {
    const onChange = vi.fn();
    render(
      <RadioCardGroup label="Target solution" options={OPTIONS} value={null} onChange={onChange} />,
    );
    await userEvent.setup().click(screen.getByText("Describe the product."));
    expect(onChange).toHaveBeenCalledExactlyOnceWith("a");
  });

  it("FND-17: the arrow keys move between the cards and Tab leaves the group, as for any radio buttons", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(
      <RadioCardGroup label="Target solution" options={OPTIONS} value="a" onChange={onChange} />,
    );
    await user.tab();
    expect(screen.getByRole("radio", { name: "Yes, I Have One" })).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(onChange).toHaveBeenCalledWith("b");
  });

  it("a disabled group chooses nothing", async () => {
    const onChange = vi.fn();
    render(
      <RadioCardGroup
        label="Target solution"
        options={OPTIONS}
        value="a"
        disabled
        onChange={onChange}
      />,
    );
    expect(screen.getByRole("radio", { name: "Yes, I Have One" })).toBeDisabled();
    await userEvent.setup().click(screen.getByText("See products that fit."));
    expect(onChange).not.toHaveBeenCalled();
  });
});
