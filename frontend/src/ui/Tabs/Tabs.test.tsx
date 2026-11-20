// FND-17: tabs follow the WAI-ARIA pattern. One tab stop, arrow keys move, the panel is linked.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Tabs } from "./Tabs";

const TABS = [
  { id: "a", label: "Fit-Gap", panel: <p>Fit-gap panel</p> },
  { id: "b", label: "Requirements", panel: <p>Requirements panel</p> },
  { id: "c", label: "Gaps", panel: <p>Gaps panel</p> },
];

describe("Tabs", () => {
  it("shows the first tab, links each tab to its panel, and passes axe", async () => {
    const { container } = render(<Tabs label="Design and validate" tabs={TABS} />);
    expect(screen.getByRole("tablist", { name: "Design and validate" })).toBeInTheDocument();
    const first = screen.getByRole("tab", { name: "Fit-Gap" });
    expect(first).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel", { name: "Fit-Gap" })).toHaveTextContent("Fit-gap panel");
    expect(screen.queryByText("Requirements panel")).toBeNull();
    await expectNoAxeViolations(container);
  });

  it("has one tab stop: only the selected tab can be reached with Tab", () => {
    render(<Tabs label="x" tabs={TABS} />);
    expect(screen.getByRole("tab", { name: "Fit-Gap" })).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("tab", { name: "Requirements" })).toHaveAttribute("tabindex", "-1");
  });

  it("the arrow keys move between tabs and wrap, Home and End jump, and focus follows", async () => {
    const user = userEvent.setup();
    render(<Tabs label="x" tabs={TABS} />);
    await user.tab();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Requirements" })).toHaveFocus();
    expect(screen.getByText("Requirements panel")).toBeInTheDocument();
    await user.keyboard("{End}");
    expect(screen.getByRole("tab", { name: "Gaps" })).toHaveFocus();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Fit-Gap" })).toHaveFocus();
    await user.keyboard("{ArrowLeft}");
    expect(screen.getByRole("tab", { name: "Gaps" })).toHaveFocus();
    await user.keyboard("{Home}");
    expect(screen.getByRole("tab", { name: "Fit-Gap" })).toHaveFocus();
  });

  it("a click selects, and a controlled parent is told", async () => {
    const onChange = vi.fn();
    render(<Tabs label="x" tabs={TABS} value="a" onChange={onChange} />);
    await userEvent.setup().click(screen.getByRole("tab", { name: "Gaps" }));
    expect(onChange).toHaveBeenCalledWith("c");
  });
});
