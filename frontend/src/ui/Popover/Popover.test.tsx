// UIR-14: a disclosure popover. One button, one panel of read-only words, closed in four ways.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Popover } from "./Popover";

function popover(initiallyOpen = false) {
  return (
    <>
      <Popover label="Key" icon="info" title="How to read this" initiallyOpen={initiallyOpen}>
        <p>Synthetic explanation.</p>
      </Popover>
      <button>Elsewhere</button>
    </>
  );
}

describe("Popover", () => {
  it("is closed to begin with: the button says so and names what it opens", () => {
    render(popover());
    const button = screen.getByRole("button", { name: "Key" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveAttribute("aria-haspopup", "dialog");
    expect(button).not.toHaveAttribute("aria-controls");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("opens on a press, takes focus into the panel, and the button points at it; passes axe", async () => {
    const user = userEvent.setup();
    const { container } = render(popover());
    const button = screen.getByRole("button", { name: "Key" });
    await user.click(button);
    const dialog = screen.getByRole("dialog", { name: "How to read this" });
    expect(dialog).toHaveFocus();
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(button).toHaveAttribute("aria-controls", dialog.id);
    expect(
      within(dialog).getByRole("heading", { level: 3, name: "How to read this" }),
    ).toBeVisible();
    expect(within(dialog).getByText("Synthetic explanation.")).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("Escape closes it and returns focus to the button", async () => {
    const user = userEvent.setup();
    render(popover());
    const button = screen.getByRole("button", { name: "Key" });
    await user.click(button);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(button).toHaveFocus();
  });

  it("a press outside, the button again and Close each close it", async () => {
    const user = userEvent.setup();
    render(popover());
    const button = screen.getByRole("button", { name: "Key" });
    await user.click(button);
    await user.click(screen.getByRole("button", { name: "Elsewhere" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await user.click(button);
    await user.click(button);
    expect(screen.queryByRole("dialog")).toBeNull();
    await user.click(button);
    await user.click(screen.getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(button).toHaveFocus();
  });

  it("Tab walks the panel to its Close button, and a Tab past it closes the panel and goes on from the button", async () => {
    const user = userEvent.setup();
    render(popover());
    await user.click(screen.getByRole("button", { name: "Key" }));
    expect(screen.getByRole("dialog")).toHaveFocus();
    await user.tab();
    // the Close button is reachable by keyboard: the panel stays open
    expect(screen.getByRole("button", { name: "Close" })).toHaveFocus();
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await user.tab();
    expect(screen.queryByRole("dialog")).toBeNull();
    // focus returned to the button and went on to the next control, not to the page
    expect(screen.getByRole("button", { name: "Elsewhere" })).toHaveFocus();
  });

  it("Shift+Tab from the panel closes it and goes back from the button", async () => {
    const user = userEvent.setup();
    render(popover());
    await user.click(screen.getByRole("button", { name: "Key" }));
    await user.tab({ shift: true });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("the catalogue can keep it open: it takes no focus and ignores a press outside", async () => {
    const user = userEvent.setup();
    render(popover(true));
    const dialog = screen.getByRole("dialog", { name: "How to read this" });
    expect(dialog).not.toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Elsewhere" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });
});
