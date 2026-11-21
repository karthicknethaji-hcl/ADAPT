// FND-05, FND-17, HOM-14: the menu pattern, keyboard first, and a disabled item that explains itself.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { KebabMenu } from "../KebabMenu/KebabMenu";
import { Menu, type MenuItem } from "./Menu";

function items(overrides: Partial<Record<string, Partial<MenuItem>>> = {}): MenuItem[] {
  return [
    { id: "rename", label: "Rename", onSelect: vi.fn(), ...overrides.rename },
    { id: "delete", label: "Delete", danger: true, onSelect: vi.fn(), ...overrides.delete },
    {
      id: "share",
      label: "Share",
      disabled: true,
      disabledReason: "Not available in this version",
    },
  ];
}

describe("Menu", () => {
  it("is closed until the button is pressed, and the button says it opens a menu", async () => {
    const user = userEvent.setup();
    render(<KebabMenu label="Actions for Alpha" items={items()} />);
    const button = screen.getByRole("button", { name: "Actions for Alpha" });
    expect(button).toHaveAttribute("aria-haspopup", "menu");
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("menu")).toBeNull();
    await user.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("menu", { name: "Actions for Alpha" })).toBeInTheDocument();
  });

  it("moves focus to the first item when it opens, and passes axe", async () => {
    const user = userEvent.setup();
    const { container } = render(<KebabMenu label="Actions for Alpha" items={items()} />);
    await user.click(screen.getByRole("button", { name: "Actions for Alpha" }));
    expect(screen.getByRole("menuitem", { name: "Rename" })).toHaveFocus();
    await expectNoAxeViolations(container);
    // the panel is drawn on the page, outside the container, so it is checked on its own
    const panel = screen.getByRole("menu").parentElement;
    expect(panel).not.toBeNull();
    await expectNoAxeViolations(panel as HTMLElement);
  });

  it("FND-17, HOM-07: the panel is drawn on the page, not inside a table or card that clips or scrolls", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <div data-testid="a box that scrolls">
        <KebabMenu label="Actions for Alpha" items={items()} />
      </div>,
    );
    await user.click(screen.getByRole("button", { name: "Actions for Alpha" }));
    const menu = screen.getByRole("menu");
    expect(container.contains(menu)).toBe(false);
    expect(screen.getByTestId("a box that scrolls").contains(menu)).toBe(false);
    expect(menu.parentElement?.parentElement).toBe(document.body);
  });

  it("choosing an item with the mouse still works when the panel is outside the button's box", async () => {
    const onSelect = vi.fn();
    const user = userEvent.setup();
    render(<KebabMenu label="Actions for Alpha" items={items({ rename: { onSelect } })} />);
    await user.click(screen.getByRole("button", { name: "Actions for Alpha" }));
    await user.click(screen.getByRole("menuitem", { name: "Rename" }));
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("a press anywhere else on the page closes it", async () => {
    const user = userEvent.setup();
    render(
      <>
        <KebabMenu label="Actions for Alpha" items={items()} />
        <p>Somewhere else</p>
      </>,
    );
    await user.click(screen.getByRole("button", { name: "Actions for Alpha" }));
    expect(screen.getByRole("menu")).toBeInTheDocument();
    await user.click(screen.getByText("Somewhere else"));
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("the arrow keys, Home and End move between items and wrap", async () => {
    const user = userEvent.setup();
    render(<KebabMenu label="Actions" items={items()} />);
    await user.click(screen.getByRole("button", { name: "Actions" }));
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "Delete" })).toHaveFocus();
    await user.keyboard("{End}");
    expect(screen.getByRole("menuitem", { name: /Share/ })).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "Rename" })).toHaveFocus();
    await user.keyboard("{ArrowUp}");
    expect(screen.getByRole("menuitem", { name: /Share/ })).toHaveFocus();
    await user.keyboard("{Home}");
    expect(screen.getByRole("menuitem", { name: "Rename" })).toHaveFocus();
  });

  it("ArrowDown on the closed button opens it", async () => {
    const user = userEvent.setup();
    render(<KebabMenu label="Actions" items={items()} />);
    await user.tab();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menu")).toBeInTheDocument();
  });

  it("Escape closes it and gives focus back to the button", async () => {
    const user = userEvent.setup();
    render(<KebabMenu label="Actions" items={items()} />);
    const button = screen.getByRole("button", { name: "Actions" });
    await user.click(button);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("menu")).toBeNull();
    expect(button).toHaveFocus();
  });

  it("Tab and a press outside close it", async () => {
    const user = userEvent.setup();
    render(
      <div>
        <KebabMenu label="Actions" items={items()} />
        <p>Elsewhere</p>
      </div>,
    );
    await user.click(screen.getByRole("button", { name: "Actions" }));
    await user.keyboard("{Tab}");
    expect(screen.queryByRole("menu")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Actions" }));
    await user.click(screen.getByText("Elsewhere"));
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("choosing an item runs it and closes the menu", async () => {
    const user = userEvent.setup();
    const list = items();
    render(<KebabMenu label="Actions" items={list} />);
    await user.click(screen.getByRole("button", { name: "Actions" }));
    await user.click(screen.getByRole("menuitem", { name: "Delete" }));
    expect(list[1]?.onSelect).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("USR-01: a disabled item is announced as unavailable, shows why, and does nothing", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    render(
      <KebabMenu
        label="Actions"
        items={[
          {
            id: "x",
            label: "Sign Out",
            disabled: true,
            disabledReason: "Not available in this version",
            onSelect,
          },
        ]}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Actions" }));
    // The reason is the description, not part of the name: a screen reader reads it once.
    const item = screen.getByRole("menuitem", { name: "Sign Out" });
    expect(item).toHaveAttribute("aria-disabled", "true");
    expect(item).toHaveAccessibleDescription("Not available in this version");
    expect(screen.getByText("Not available in this version")).toBeVisible();
    await user.click(item);
    await user.keyboard("{Enter}");
    expect(onSelect).not.toHaveBeenCalled();
    expect(screen.getByRole("menu")).toBeInTheDocument(); // nothing opened, nothing closed
  });

  it("FND-17: a menu that starts open (the catalogue) takes no focus and survives a press outside", async () => {
    const user = userEvent.setup();
    render(
      <>
        <button type="button">Elsewhere</button>
        <Menu triggerLabel="Pinned" triggerContent="x" items={items()} initiallyOpen />
      </>,
    );
    expect(screen.getByRole("menu")).toBeInTheDocument();
    expect(screen.getByRole("menuitem", { name: "Rename" })).not.toHaveFocus();
    expect(document.body).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Elsewhere" }));
    expect(screen.getByRole("menu")).toBeInTheDocument();
    // Using the trigger ends the preview behaviour: it closes, and reopens as a normal menu.
    await user.click(screen.getByRole("button", { name: "Pinned" }));
    expect(screen.queryByRole("menu")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Pinned" }));
    expect(screen.getByRole("menuitem", { name: "Rename" })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Elsewhere" }));
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("S-F8, F5: a heading is a title line above the items, is not an item, and names the menu", async () => {
    const user = userEvent.setup();
    render(
      <Menu
        triggerLabel="Download"
        triggerContent="Download"
        heading="Capability Map, Version 0.1"
        items={items()}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Download" }));
    expect(screen.getByRole("menu", { name: "Capability Map, Version 0.1" })).toBeInTheDocument();
    expect(screen.getByText("Capability Map, Version 0.1")).toBeVisible();
    expect(screen.getAllByRole("menuitem")).toHaveLength(3);
  });

  it("S-F8: without a heading the menu is named by the button's label", async () => {
    const user = userEvent.setup();
    render(<KebabMenu label="Actions for Alpha" items={items()} />);
    await user.click(screen.getByRole("button", { name: "Actions for Alpha" }));
    expect(screen.getByRole("menu")).toHaveAccessibleName("Actions for Alpha");
  });

  it("S-F8, F5: a trigger the caller draws gets the menu's props and keeps the menu's behaviour", async () => {
    const user = userEvent.setup();
    render(
      <Menu
        triggerLabel="Download"
        items={items()}
        renderTrigger={(trigger) => (
          <button type="button" {...trigger}>
            Download
          </button>
        )}
      />,
    );
    const button = screen.getByRole("button", { name: "Download" });
    expect(button).toHaveAttribute("aria-haspopup", "menu");
    expect(button).toHaveAttribute("aria-expanded", "false");
    await user.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(button).toHaveAttribute("aria-controls", screen.getByRole("menu").id);
    expect(screen.getByRole("menuitem", { name: "Rename" })).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("menu")).toBeNull();
    expect(button).toHaveFocus();
  });
});
