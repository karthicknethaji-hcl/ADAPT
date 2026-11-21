// S-F8 (FND-20, FND-23): DownloadMenu is the one Download control. F5 (FRM-12, FRM-21): the confirmed
// baseline can be downloaded, one item per format. FND-05, FND-17: it is a menu button, keyboard first,
// and a format that is unavailable says why.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { DownloadMenu, type DownloadFormat } from "./DownloadMenu";

const TITLE = "Capability Map, Version 0.1";

function formats(onSelect = vi.fn()): DownloadFormat[] {
  return [
    { label: "Excel Workbook (.xlsx)", onSelect },
    { label: "PDF (.pdf)", onSelect: vi.fn() },
  ];
}

describe("DownloadMenu", () => {
  it("S-F8, F5: it is a secondary button with no icon that says it opens a menu, closed at first", () => {
    render(<DownloadMenu title={TITLE} formats={formats()} />);
    const button = screen.getByRole("button", { name: "Download" });
    expect(button).toHaveAttribute("aria-haspopup", "menu");
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button.querySelector("svg")).toBeNull();
    expect(button.className).toContain("secondary");
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("S-F8, F5: opened, it shows the title line first and one item per format, named by the title", async () => {
    const user = userEvent.setup();
    render(<DownloadMenu title={TITLE} formats={formats()} />);
    const button = screen.getByRole("button", { name: "Download" });
    await user.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    const menu = screen.getByRole("menu", { name: TITLE });
    expect(menu).toBeInTheDocument();
    expect(screen.getByText(TITLE)).toBeVisible();
    // the title line is not an item
    expect(screen.queryByRole("menuitem", { name: TITLE })).toBeNull();
    expect(screen.getAllByRole("menuitem").map((item) => item.textContent)).toEqual([
      "Excel Workbook (.xlsx)",
      "PDF (.pdf)",
    ]);
    // and it comes before the items on the page
    const title = screen.getByText(TITLE);
    const first = screen.getByRole("menuitem", { name: "Excel Workbook (.xlsx)" });
    expect(title.compareDocumentPosition(first) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("S-F8, F5: with one format it shows one item", async () => {
    const user = userEvent.setup();
    render(
      <DownloadMenu
        title={TITLE}
        formats={[{ label: "Excel Workbook (.xlsx)", onSelect: vi.fn() }]}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Download" }));
    expect(screen.getAllByRole("menuitem")).toHaveLength(1);
  });

  it("F5: choosing a format runs it, closes the menu and returns focus to the button", async () => {
    const onSelect = vi.fn();
    const user = userEvent.setup();
    render(<DownloadMenu title={TITLE} formats={formats(onSelect)} />);
    const button = screen.getByRole("button", { name: "Download" });
    await user.click(button);
    await user.click(screen.getByRole("menuitem", { name: "Excel Workbook (.xlsx)" }));
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("menu")).toBeNull();
    expect(button).toHaveFocus();
  });

  it("FND-05, FND-17: the arrow keys move between formats, Escape closes it and focus returns to the button", async () => {
    const user = userEvent.setup();
    render(<DownloadMenu title={TITLE} formats={formats()} />);
    const button = screen.getByRole("button", { name: "Download" });
    await user.click(button);
    expect(screen.getByRole("menuitem", { name: "Excel Workbook (.xlsx)" })).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menuitem", { name: "PDF (.pdf)" })).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("menu")).toBeNull();
    expect(button).toHaveFocus();
  });

  it("FND-05: ArrowDown on the closed button opens it, and a press outside closes it", async () => {
    const user = userEvent.setup();
    render(
      <>
        <DownloadMenu title={TITLE} formats={formats()} />
        <p>Elsewhere</p>
      </>,
    );
    await user.tab();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("menu")).toBeInTheDocument();
    await user.click(screen.getByText("Elsewhere"));
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("USR-01, F5: an unavailable format is announced as unavailable, says why, and does nothing", async () => {
    const onSelect = vi.fn();
    const user = userEvent.setup();
    render(
      <DownloadMenu
        title={TITLE}
        formats={[
          {
            label: "PDF (.pdf)",
            onSelect,
            disabled: true,
            disabledReason: "Not available in this version",
          },
        ]}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Download" }));
    const item = screen.getByRole("menuitem", { name: "PDF (.pdf)" });
    expect(item).toHaveAttribute("aria-disabled", "true");
    expect(item).toHaveAccessibleDescription("Not available in this version");
    await user.click(item);
    expect(onSelect).not.toHaveBeenCalled();
    expect(screen.getByRole("menu")).toBeInTheDocument();
  });

  it("S-F8: the button's words can be changed", () => {
    render(<DownloadMenu title={TITLE} formats={formats()} label="Download Map" />);
    expect(screen.getByRole("button", { name: "Download Map" })).toBeInTheDocument();
  });

  it("FND-17: it passes axe, closed and open", async () => {
    const user = userEvent.setup();
    const { container } = render(<DownloadMenu title={TITLE} formats={formats()} />);
    await expectNoAxeViolations(container);
    await user.click(screen.getByRole("button", { name: "Download" }));
    await expectNoAxeViolations(container);
    // the panel is drawn on the page, outside the container, so it is checked on its own
    const panel = screen.getByRole("menu").parentElement;
    expect(panel).not.toBeNull();
    await expectNoAxeViolations(panel as HTMLElement);
  });
});
