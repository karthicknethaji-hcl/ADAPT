// FND-17: tabs follow the WAI-ARIA pattern. One tab stop, arrow keys move, the panel is linked.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { TabList, TabPanel, Tabs } from "./Tabs";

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

  it("UIR-04: a trailing item sits after the tab list, outside it, and the tabs still work and pass axe", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <Tabs
        look="underline"
        label="With a chip"
        tabs={TABS}
        trailing={<span>Version 0.4, Draft</span>}
      />,
    );
    const list = screen.getByRole("tablist", { name: "With a chip" });
    // not a child of the tablist (a tablist holds tabs only), but next to it
    expect(list).not.toContainElement(screen.getByText("Version 0.4, Draft"));
    expect(list.nextElementSibling).toContainElement(screen.getByText("Version 0.4, Draft"));
    await user.click(screen.getByRole("tab", { name: "Requirements" }));
    expect(screen.getByRole("tab", { name: "Requirements" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    await expectNoAxeViolations(container);
  });

  it("UIR-04: an empty trailing slot keeps the same structure, so the tab list is not remounted", () => {
    const { rerender } = render(<Tabs look="underline" label="x" tabs={TABS} trailing={null} />);
    const before = screen.getByRole("tablist", { name: "x" });
    rerender(<Tabs look="underline" label="x" tabs={TABS} trailing={<span>Chip</span>} />);
    expect(screen.getByRole("tablist", { name: "x" })).toBe(before);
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

  it("FND-17: each tab names its panel with aria-controls, and the panel names the tab back", () => {
    render(<Tabs label="x" tabs={TABS} />);
    const tab = screen.getByRole("tab", { name: "Fit-Gap" });
    const panelId = tab.getAttribute("aria-controls");
    const panel = screen.getByRole("tabpanel", { name: "Fit-Gap" });
    expect(panelId).toBe(panel.id);
    expect(panel).toHaveAttribute("aria-labelledby", tab.id);
  });

  it("FND-17: a selected id that matches no tab falls back to the first, so the list is not lost to the keyboard", () => {
    render(<Tabs label="x" tabs={TABS} value="no-such-tab" onChange={() => {}} />);
    expect(screen.getByRole("tab", { name: "Fit-Gap" })).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("tab", { name: "Fit-Gap" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("Fit-gap panel")).toBeInTheDocument();
  });
});

describe("TabList and TabPanel", () => {
  it("FND-17: a list kept apart from its panel keeps the pattern: linked, one tab stop, arrows", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    const { container } = render(
      <>
        <TabList
          look="underline"
          label="Findings"
          idBase="x"
          value="a"
          onChange={onChange}
          tabs={[
            { id: "a", label: "Process Map" },
            { id: "b", label: "Roles and RACI" },
          ]}
        />
        <TabPanel idBase="x" id="a" selected>
          <p>Map panel</p>
        </TabPanel>
        <TabPanel idBase="x" id="b" selected={false}>
          <p>Roles panel</p>
        </TabPanel>
      </>,
    );
    expect(screen.getByRole("tab", { name: "Process Map" })).toHaveAttribute(
      "aria-controls",
      screen.getByRole("tabpanel", { name: "Process Map" }).id,
    );
    expect(screen.queryByText("Roles panel")).toBeNull();
    await user.tab();
    await user.keyboard("{ArrowRight}");
    expect(onChange).toHaveBeenCalledWith("b");
    await expectNoAxeViolations(container);
  });

  it("DIS-10, FND-17: a panel kept mounted stays in the page, hidden, and keeps what was done in it", async () => {
    const user = userEvent.setup();
    function Host({ value }: { value: string }) {
      return (
        <>
          <TabPanel idBase="x" id="a" selected={value === "a"} keepMounted>
            <input aria-label="A draft" />
          </TabPanel>
          <TabPanel idBase="x" id="b" selected={value === "b"}>
            <p>Roles panel</p>
          </TabPanel>
        </>
      );
    }
    const { rerender } = render(<Host value="a" />);
    await user.type(screen.getByRole("textbox", { name: "A draft" }), "kept");
    rerender(<Host value="b" />);
    // hidden from the page and from a screen reader, but not gone
    expect(screen.queryByRole("textbox", { name: "A draft" })).toBeNull();
    expect(document.getElementById("x-panel-a")).toHaveAttribute("hidden");
    rerender(<Host value="a" />);
    expect(screen.getByRole("textbox", { name: "A draft" })).toHaveValue("kept");
  });
});
