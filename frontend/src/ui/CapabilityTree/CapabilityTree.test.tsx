// F4 (FRM-14, FRM-15): the map is an indented tree; a group and a capability open and close, a row
// is selected to see its details. F5 (FRM-18): the same tree is shown read-only once confirmed (the
// screen simply passes no way to change it). S-F8: one component, every state. FND-17: keyboard
// first, state in words (aria-expanded, aria-current), 44 px targets are the Button's and the CSS's.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Chip } from "../Chip/Chip";
import { CapabilityTree, type TreeNode } from "./CapabilityTree";

const NODES: TreeNode[] = [
  {
    id: "1",
    name: "Plan the work",
    level: 2,
    summary: "2 capabilities",
    chips: <Chip variant="blue">Hypothesis</Chip>,
    children: [
      {
        id: "1.1",
        name: "Define the job and hazards",
        level: 3,
        chips: (
          <>
            <Chip variant="blue">Hypothesis</Chip>
            <Chip variant="purple">Refined</Chip>
          </>
        ),
        children: [
          { id: "1.1.1", name: "Describe the task and location", level: 4 },
          { id: "1.1.2", name: "Identify hazards and controls", level: 4 },
        ],
      },
      {
        id: "1.2",
        name: "Prepare the site",
        level: 3,
        chips: <Chip variant="blue">Hypothesis</Chip>,
      },
    ],
  },
  {
    id: "2",
    name: "Approve and issue",
    level: 2,
    summary: "1 capability",
    children: [{ id: "2.1", name: "Review the request", level: 3 }],
  },
];

function tree(
  props: Partial<{
    expanded: string[];
    selectedId: string | null;
    onToggle: (id: string) => void;
    onSelect: (id: string) => void;
    nodes: TreeNode[];
  }> = {},
) {
  return (
    <CapabilityTree
      label="Capability map"
      nodes={props.nodes ?? NODES}
      expanded={new Set(props.expanded ?? [])}
      onToggle={props.onToggle ?? (() => undefined)}
      selectedId={props.selectedId ?? null}
      onSelect={props.onSelect ?? (() => undefined)}
    />
  );
}

/** The row button of a node: its accessible name starts with the node's number. */
function row(id: string) {
  return screen.getByRole("button", { name: new RegExp(`^${id.replaceAll(".", "\\.")} `) });
}

function Controlled() {
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(new Set());
  const [selected, setSelected] = useState<string | null>(null);
  return (
    <CapabilityTree
      label="Capability map"
      nodes={NODES}
      expanded={expanded}
      onToggle={(id) =>
        setExpanded((current) => {
          const next = new Set(current);
          if (!next.delete(id)) next.add(id);
          return next;
        })
      }
      selectedId={selected}
      onSelect={setSelected}
    />
  );
}

describe("CapabilityTree", () => {
  it("F4: collapsed, it is a named list of the groups and nothing under them", () => {
    render(tree());
    const list = screen.getByRole("list", { name: "Capability map" });
    expect(within(list).getAllByRole("listitem")).toHaveLength(2);
    expect(screen.getByText("Plan the work")).toBeInTheDocument();
    expect(screen.queryByText("Define the job and hazards")).toBeNull();
    expect(screen.queryByText("Describe the task and location")).toBeNull();
  });

  it("F4: a row shows its number, its name, a group's summary and the chips it is given", () => {
    render(tree({ expanded: ["1"] }));
    expect(row("1")).toHaveTextContent("1 Plan the work 2 capabilities Hypothesis");
    const capability = row("1.1");
    expect(capability).toHaveTextContent(/^1\.1 Define the job and hazards/);
    expect(within(capability).getByText("Hypothesis")).toBeInTheDocument();
    expect(within(capability).getByText("Refined")).toBeInTheDocument();
  });

  it("F4: children are in the page only while their parent is open", () => {
    const { rerender } = render(tree({ expanded: ["1"] }));
    expect(screen.getByText("Define the job and hazards")).toBeInTheDocument();
    expect(screen.getByText("Prepare the site")).toBeInTheDocument();
    // 1.1 is not open, so its sub-capabilities are not there
    expect(screen.queryByText("Describe the task and location")).toBeNull();
    expect(screen.queryByText("Review the request")).toBeNull();
    rerender(tree({ expanded: ["1", "1.1"] }));
    expect(screen.getByText("Describe the task and location")).toBeInTheDocument();
    expect(screen.getByText("Identify hazards and controls")).toBeInTheDocument();
    rerender(tree({ expanded: [] }));
    expect(screen.queryByText("Define the job and hazards")).toBeNull();
  });

  it("F4: the levels nest as lists inside the group and capability they belong to, in order", () => {
    render(tree({ expanded: ["1", "1.1"] }));
    const group = screen.getByRole("list", { name: "Capability map" }).firstElementChild;
    const capabilities = group?.querySelector(":scope > ul");
    expect(capabilities).not.toBeNull();
    expect(
      [...(capabilities?.querySelectorAll(":scope > li > div .name3") ?? [])].map(
        (name) => name.textContent,
      ),
    ).toEqual(["Define the job and hazards", "Prepare the site"]);
    const subs = capabilities?.querySelector(":scope > li > ul");
    expect([...(subs?.querySelectorAll(".name4") ?? [])].map((name) => name.textContent)).toEqual([
      "Describe the task and location",
      "Identify hazards and controls",
    ]);
  });

  it("F4, FND-17: a toggle names what it opens or closes, says whether it is open, and points at the list", () => {
    const { rerender } = render(tree());
    const closed = screen.getByRole("button", { name: "Expand Plan the work" });
    expect(closed).toHaveAttribute("aria-expanded", "false");
    expect(closed).not.toHaveAttribute("aria-controls");
    rerender(tree({ expanded: ["1"] }));
    const open = screen.getByRole("button", { name: "Collapse Plan the work" });
    expect(open).toHaveAttribute("aria-expanded", "true");
    const controlled = document.getElementById(open.getAttribute("aria-controls") ?? "");
    expect(controlled?.tagName).toBe("UL");
    expect(within(controlled as HTMLElement).getByText("Prepare the site")).toBeInTheDocument();
  });

  it("F4: the toggle shows a plus when closed and a minus when open, and is a 44 px icon button", () => {
    const { rerender } = render(tree());
    const closed = screen.getByRole("button", { name: "Expand Plan the work" });
    expect(closed.className).toContain("iconOnly");
    expect(closed.className).toContain("secondary");
    const plus = closed.querySelector("svg")?.innerHTML;
    expect(plus).toBeTruthy();
    rerender(tree({ expanded: ["1"] }));
    const open = screen.getByRole("button", { name: "Collapse Plan the work" });
    const minus = open.querySelector("svg")?.innerHTML;
    expect(minus).toBeTruthy();
    // plus and minus are different drawings from the one icon set
    expect(minus).not.toBe(plus);
  });

  it("F4: pressing a toggle asks the screen to open or close that node, by id", async () => {
    const onToggle = vi.fn();
    const user = userEvent.setup();
    render(tree({ expanded: ["1"], onToggle }));
    await user.click(screen.getByRole("button", { name: "Collapse Plan the work" }));
    await user.click(screen.getByRole("button", { name: "Expand Define the job and hazards" }));
    expect(onToggle.mock.calls).toEqual([["1"], ["1.1"]]);
  });

  it("F4: pressing a row asks the screen to select that node, by id, at every level", async () => {
    const onSelect = vi.fn();
    const user = userEvent.setup();
    render(tree({ expanded: ["1", "1.1"], onSelect }));
    await user.click(row("1"));
    await user.click(row("1.1"));
    await user.click(row("1.1.2"));
    expect(onSelect.mock.calls).toEqual([["1"], ["1.1"], ["1.1.2"]]);
  });

  it("F4, FND-17: the selected row, and only that one, says aria-current", () => {
    render(tree({ expanded: ["1", "1.1"], selectedId: "1.1" }));
    expect(row("1.1")).toHaveAttribute("aria-current", "true");
    expect(document.querySelectorAll("[aria-current]")).toHaveLength(1);
  });

  it("F4: a selected group, capability and sub-capability each look selected", () => {
    for (const id of ["1", "1.1", "1.1.1"]) {
      const { unmount } = render(tree({ expanded: ["1", "1.1"], selectedId: id }));
      expect(row(id).className).toContain("pickSelected");
      unmount();
    }
  });

  it("F4: nothing is current when nothing is selected", () => {
    render(tree({ expanded: ["1"] }));
    expect(document.querySelectorAll("[aria-current]")).toHaveLength(0);
  });

  it("F4: a sub-capability has no toggle, and a capability with nothing under it has none either", () => {
    render(tree({ expanded: ["1", "1.1"] }));
    expect(screen.queryByRole("button", { name: /Expand Prepare the site/ })).toBeNull();
    expect(screen.queryByRole("button", { name: /Describe the task/ })).not.toBeNull();
    expect(screen.queryByRole("button", { name: /Expand Describe the task/ })).toBeNull();
    // the row is still there to be selected
    expect(row("1.2")).toBeInTheDocument();
  });

  it("F4: a level 4 node's children are ignored, because the map has four levels", () => {
    render(
      tree({
        expanded: ["1", "1.1", "1.1.1"],
        nodes: [
          {
            id: "1",
            name: "Group",
            level: 2,
            children: [
              {
                id: "1.1",
                name: "Capability",
                level: 3,
                children: [
                  {
                    id: "1.1.1",
                    name: "Sub",
                    level: 4,
                    children: [{ id: "1.1.1.1", name: "Too deep", level: 4 }],
                  },
                ],
              },
            ],
          },
        ],
      }),
    );
    expect(screen.queryByText("Too deep")).toBeNull();
    expect(screen.queryByRole("button", { name: /Expand Sub/ })).toBeNull();
  });

  it("F4, FND-17: the toggle and the row both work from the keyboard, with Enter and with Space", async () => {
    const onToggle = vi.fn();
    const onSelect = vi.fn();
    const user = userEvent.setup();
    render(tree({ onToggle, onSelect }));
    await user.tab();
    expect(screen.getByRole("button", { name: "Expand Plan the work" })).toHaveFocus();
    await user.keyboard("{Enter}");
    await user.keyboard(" ");
    expect(onToggle).toHaveBeenCalledTimes(2);
    await user.tab();
    expect(row("1")).toHaveFocus();
    await user.keyboard("{Enter}");
    await user.keyboard(" ");
    expect(onSelect).toHaveBeenCalledTimes(2);
    expect(onSelect).toHaveBeenLastCalledWith("1");
  });

  it("F4: used with real state, opening a group shows its capabilities and closing hides them", async () => {
    const user = userEvent.setup();
    render(<Controlled />);
    await user.click(screen.getByRole("button", { name: "Expand Plan the work" }));
    expect(screen.getByText("Define the job and hazards")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Expand Define the job and hazards" }));
    expect(screen.getByText("Identify hazards and controls")).toBeInTheDocument();
    await user.click(row("1.1.2"));
    expect(row("1.1.2")).toHaveAttribute("aria-current", "true");
    await user.click(screen.getByRole("button", { name: "Collapse Plan the work" }));
    expect(screen.queryByText("Define the job and hazards")).toBeNull();
  });

  it("F4: a long name is kept whole, not cut", () => {
    const name = "A very long capability name that has to wrap onto several lines of the row "
      .repeat(3)
      .trim();
    render(
      tree({
        nodes: [{ id: "1", name, level: 2, children: [] }],
      }),
    );
    expect(screen.getByText(name)).toBeInTheDocument();
  });

  it("S-F8, FND-17: it passes axe collapsed, fully open, and with a row selected", async () => {
    for (const props of [
      {},
      { expanded: ["1", "1.1", "2"] },
      { expanded: ["1", "1.1"], selectedId: "1.1.1" },
    ]) {
      const { container, unmount } = render(tree(props));
      await expectNoAxeViolations(container);
      unmount();
    }
  });
});
