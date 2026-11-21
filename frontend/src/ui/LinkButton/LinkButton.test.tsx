// DIS-14 (the links in the Flow section): a real button that reads as a link.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { LinkButton } from "./LinkButton";

describe("LinkButton", () => {
  it("DIS-14: it is a button, it can be pressed, and a disabled one cannot", async () => {
    const onClick = vi.fn();
    const { container, rerender } = render(<LinkButton onClick={onClick}>ST-04 Check</LinkButton>);
    await userEvent.click(screen.getByRole("button", { name: "ST-04 Check" }));
    expect(onClick).toHaveBeenCalledOnce();
    await expectNoAxeViolations(container);
    rerender(<LinkButton disabled>ST-04 Check</LinkButton>);
    expect(screen.getByRole("button", { name: "ST-04 Check" })).toBeDisabled();
  });
});
