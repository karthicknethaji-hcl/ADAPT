// FND-17: a tick box has a real label and works from the keyboard.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Checkbox } from "./Checkbox";

describe("Checkbox", () => {
  it("FND-17: the words are the label of the box, and axe finds nothing", async () => {
    const { container } = render(
      <Checkbox label="I understand." checked={false} onChange={() => undefined} />,
    );
    expect(screen.getByRole("checkbox", { name: "I understand." })).not.toBeChecked();
    await expectNoAxeViolations(container);
  });

  it("FND-17: Space ticks it and the screen is told, a click on the words does too", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<Checkbox label="I understand." checked={false} onChange={onChange} />);
    await user.tab();
    expect(screen.getByRole("checkbox")).toHaveFocus();
    await user.keyboard(" ");
    expect(onChange).toHaveBeenLastCalledWith(true);
    await user.click(screen.getByText("I understand."));
    expect(onChange).toHaveBeenCalledTimes(2);
  });

  it("a disabled box is not changed, and its hint is read with it", async () => {
    const onChange = vi.fn();
    render(
      <Checkbox label="I understand." checked disabled hint="Recorded." onChange={onChange} />,
    );
    expect(screen.getByRole("checkbox")).toBeDisabled();
    await userEvent.setup().click(screen.getByRole("checkbox"));
    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByText("Recorded.")).toBeInTheDocument();
  });
});
