// FND-20: one Button with a variant prop. FND-17: a real button, with a name, that can be pressed
// by keyboard and announces pressed or not pressed when it is a toggle.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Button, type ButtonVariant } from "./Button";

const VARIANTS: ButtonVariant[] = ["primary", "secondary", "tertiary", "danger", "pill"];

describe("Button", () => {
  it.each(VARIANTS)(
    "FND-20: the %s variant is a real button with its text as its name",
    async (variant) => {
      const { container } = render(<Button variant={variant}>Save</Button>);
      expect(screen.getByRole("button", { name: "Save" })).toBeInTheDocument();
      await expectNoAxeViolations(container);
    },
  );

  it("is a plain button, not a submit, unless told otherwise", () => {
    render(<Button>Go</Button>);
    expect(screen.getByRole("button", { name: "Go" })).toHaveAttribute("type", "button");
  });

  it("FND-17: Enter and Space press it", async () => {
    const onClick = vi.fn();
    const user = userEvent.setup();
    render(<Button onClick={onClick}>Go</Button>);
    await user.tab();
    expect(screen.getByRole("button", { name: "Go" })).toHaveFocus();
    await user.keyboard("{Enter}");
    await user.keyboard(" ");
    expect(onClick).toHaveBeenCalledTimes(2);
  });

  it("HOM-14: a toggle announces pressed and not pressed", () => {
    const { rerender } = render(
      <Button variant="pill" pressed={false}>
        Cards
      </Button>,
    );
    expect(screen.getByRole("button", { name: "Cards" })).toHaveAttribute("aria-pressed", "false");
    rerender(
      <Button variant="pill" pressed>
        Cards
      </Button>,
    );
    expect(screen.getByRole("button", { name: "Cards" })).toHaveAttribute("aria-pressed", "true");
  });

  it("a button that is not a toggle has no aria-pressed", () => {
    render(<Button>Go</Button>);
    expect(screen.getByRole("button", { name: "Go" })).not.toHaveAttribute("aria-pressed");
  });

  it("a disabled button does nothing", async () => {
    const onClick = vi.fn();
    render(
      <Button disabled onClick={onClick}>
        Go
      </Button>,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Go" }));
    expect(onClick).not.toHaveBeenCalled();
  });

  it("an icon beside the text does not become part of the name", () => {
    render(<Button icon="plus">New Initiative</Button>);
    expect(screen.getByRole("button", { name: "New Initiative" })).toBeInTheDocument();
  });
});
