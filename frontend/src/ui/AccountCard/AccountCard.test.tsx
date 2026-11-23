// UIR-09, UIR-12: the account card, expanded and collapsed.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { AccountCard } from "./AccountCard";

describe("AccountCard", () => {
  it("UIR-09: it shows the initials, the name and the role in one button, and passes axe", async () => {
    const { container } = render(
      <AccountCard
        initials="KN"
        name="Karthick Nethaji"
        roleLine="Discovery consultant"
        aria-label="Account menu for Karthick Nethaji KN"
      />,
    );
    const card = screen.getByRole("button", { name: "Account menu for Karthick Nethaji KN" });
    expect(card).toHaveTextContent("KN");
    expect(card).toHaveTextContent("Karthick Nethaji");
    expect(card).toHaveTextContent("Discovery consultant");
    await expectNoAxeViolations(container);
  });

  it("WCAG 2.5.3: expanded, the button is named by every word it shows, initials included", () => {
    render(<AccountCard initials="KN" name="Karthick Nethaji" roleLine="Discovery consultant" />);
    expect(screen.getByRole("button")).toHaveAccessibleName(
      "KN Karthick Nethaji Discovery consultant",
    );
  });

  it("WCAG 2.5.3: collapsed, the circle shows only the initials and the button is named by the user, unless a label is given", () => {
    const { rerender } = render(<AccountCard initials="KN" name="Karthick Nethaji" collapsed />);
    expect(screen.getByRole("button")).toHaveAccessibleName("Karthick Nethaji");
    rerender(
      <AccountCard
        initials="KN"
        name="Karthick Nethaji"
        collapsed
        aria-label="Account menu for Karthick Nethaji KN"
      />,
    );
    expect(screen.getByRole("button")).toHaveAccessibleName("Account menu for Karthick Nethaji KN");
  });

  it("UIR-12: collapsed, only the circle is drawn: no name, no role, no chevron", () => {
    const { container } = render(
      <AccountCard
        initials="KN"
        name="Karthick Nethaji"
        roleLine="Discovery consultant"
        collapsed
        aria-label="Account menu for Karthick Nethaji KN"
      />,
    );
    expect(container.textContent).toBe("KN");
    expect(container.querySelector("svg")).toBeNull();
  });

  it("UIR-09: without a role line none is drawn", () => {
    const { container } = render(<AccountCard initials="KN" name="Karthick Nethaji" />);
    expect(container.textContent?.trim()).toBe("KN Karthick Nethaji");
  });

  it("UIR-09: it is a real button: it takes a click and the trigger props a menu hands it", async () => {
    const onClick = vi.fn();
    render(
      <AccountCard
        initials="KN"
        name="Karthick Nethaji"
        aria-haspopup="menu"
        aria-expanded={false}
        onClick={onClick}
      />,
    );
    const card = screen.getByRole("button");
    expect(card).toHaveAttribute("aria-haspopup", "menu");
    expect(card).toHaveAttribute("type", "button");
    await userEvent.setup().click(card);
    expect(onClick).toHaveBeenCalledOnce();
  });
});
