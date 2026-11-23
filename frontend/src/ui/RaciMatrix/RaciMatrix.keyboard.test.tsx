// The matrix as an ARIA data grid with one tab stop (M9; FND-17, FND-22; DIS-21 to DIS-24; story D4).
// A 111-row by 24-role matrix has about 2,700 buttons. A tab stop on each would make a keyboard user
// press Tab thousands of times to pass it. The grid pattern (the ARIA Authoring Practices "data
// grid") has one tab stop that moves with the arrow keys. These tests were written before the
// change and failed against the table of M6.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { RaciMatrix, type MatrixCell, type MatrixRole, type MatrixRowSpec } from "./RaciMatrix";

const ROLES: MatrixRole[] = Array.from({ length: 6 }, (_, i) => ({
  id: `R-0${i + 1}`,
  name: `Role ${i + 1}`,
  tier: i % 2 === 0 ? "Core" : null,
}));

function rowSpecs(count: number): MatrixRowSpec[] {
  return Array.from({ length: count }, (_, i) => {
    const id = `ST-${String(i + 1).padStart(2, "0")}`;
    return {
      id,
      label: `Synthetic step ${i + 1}`,
      foot: `S1, page ${i + 1}`,
      permit: i % 2 === 0 ? "CW" : "HW",
      badges: null,
      dimmed: false,
    };
  });
}

interface HarnessProps {
  rowCount?: number;
  showPermit?: boolean;
  reveal?: { rowId: string } | null;
  onRevealed?: () => void;
  onCell?: (rowId: string, roleId: string) => void;
  onRow?: (rowId: string) => void;
  onRole?: (roleId: string) => void;
}

function Harness({
  rowCount = 12,
  showPermit = false,
  reveal = null,
  onRevealed,
  onCell,
  onRow,
  onRole,
}: HarnessProps) {
  const [chosen, setChosen] = useState<MatrixCell | null>(null);
  return (
    <div>
      <button type="button">Before</button>
      <RaciMatrix
        caption="Synthetic RACI"
        roles={ROLES}
        rows={rowSpecs(rowCount)}
        showPermit={showPermit}
        selectedRowId={chosen?.rowId ?? null}
        selectedCell={chosen}
        onSelectRow={(rowId) => onRow?.(rowId)}
        onSelectRole={(roleId) => onRole?.(roleId)}
        onSelectCell={(rowId, roleId) => {
          setChosen({ rowId, roleId });
          onCell?.(rowId, roleId);
        }}
        cellContent={() => null}
        cellLabel={(rowId, roleId) => `${roleId}, ${rowId}`}
        reveal={reveal}
        onRevealed={onRevealed}
      />
      <button type="button">After</button>
    </div>
  );
}

const grid = () => screen.getByRole("grid");
const step = (rowId: string) => screen.getByRole("button", { name: new RegExp(`^${rowId}`) });
const cell = (rowId: string, roleId: string) =>
  screen.getByRole("button", { name: `${roleId}, ${rowId}` });
const header = (roleNumber: number) =>
  screen.getByRole("button", { name: `Open Role ${roleNumber}` });
const tabStops = () =>
  within(grid())
    .getAllByRole("button")
    .filter((button) => button.tabIndex === 0);

describe("RaciMatrix as a data grid", () => {
  it("FND-22: it is a grid with row, row header, column header and grid cell roles", () => {
    render(<Harness rowCount={5} />);
    expect(within(grid()).getAllByRole("row")).toHaveLength(6); // the header row and five rows
    expect(within(grid()).getAllByRole("rowheader")).toHaveLength(5);
    expect(within(grid()).getAllByRole("columnheader")).toHaveLength(7); // Step and six roles
    expect(within(grid()).getAllByRole("gridcell")).toHaveLength(5 * 6);
    expect(grid()).toHaveAccessibleName("Synthetic RACI");
  });

  it("FND-17, D4: a matrix of 12 rows and 6 roles has exactly one tab stop", () => {
    render(<Harness />);
    const all = within(grid()).getAllByRole("button");
    expect(all.length).toBe(12 * 6 + 12 + 6);
    expect(tabStops()).toHaveLength(1);
  });

  it("FND-17: Tab enters the grid once and the next Tab leaves it", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    screen.getByRole("button", { name: "Before" }).focus();
    await user.tab();
    expect(step("ST-01")).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: "After" })).toHaveFocus();
    await user.tab({ shift: true });
    expect(step("ST-01")).toHaveFocus(); // back to the same stop
  });

  it("FND-17: the arrow keys move one cell and do not wrap at an edge", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    step("ST-01").focus();
    await user.keyboard("{ArrowRight}");
    expect(cell("ST-01", "R-01")).toHaveFocus();
    await user.keyboard("{ArrowRight}{ArrowRight}");
    expect(cell("ST-01", "R-03")).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(cell("ST-02", "R-03")).toHaveFocus();
    await user.keyboard("{ArrowLeft}{ArrowLeft}{ArrowLeft}");
    expect(step("ST-02")).toHaveFocus();
    await user.keyboard("{ArrowLeft}");
    expect(step("ST-02")).toHaveFocus(); // no wrap to the row above
    await user.keyboard("{ArrowUp}");
    expect(step("ST-01")).toHaveFocus();
    await user.keyboard("{ArrowUp}");
    expect(step("ST-01")).toHaveFocus(); // the Step header has no control, so it stays
  });

  it("FND-17: Up from a role column of the first row reaches the role header", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    cell("ST-01", "R-02").focus();
    await user.keyboard("{ArrowUp}");
    expect(header(2)).toHaveFocus();
    await user.keyboard("{ArrowUp}");
    expect(header(2)).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(cell("ST-01", "R-02")).toHaveFocus();
  });

  it("FND-17: only the focused cell is the tab stop, and it follows the arrows", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    step("ST-01").focus();
    await user.keyboard("{ArrowRight}{ArrowDown}{ArrowDown}");
    expect(tabStops()).toEqual([cell("ST-03", "R-01")]);
  });

  it("FND-17: Home and End go to the ends of a row; Ctrl+Home and Ctrl+End to the corners", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    cell("ST-05", "R-03").focus();
    await user.keyboard("{Home}");
    expect(step("ST-05")).toHaveFocus();
    await user.keyboard("{End}");
    expect(cell("ST-05", "R-06")).toHaveFocus();
    await user.keyboard("{Control>}{Home}{/Control}");
    expect(step("ST-01")).toHaveFocus();
    await user.keyboard("{Control>}{End}{/Control}");
    expect(cell("ST-12", "R-06")).toHaveFocus();
  });

  it("FND-17: Page Down and Page Up move ten rows and stop at the ends", async () => {
    const user = userEvent.setup();
    render(<Harness rowCount={25} />);
    step("ST-01").focus();
    await user.keyboard("{PageDown}");
    expect(step("ST-11")).toHaveFocus();
    await user.keyboard("{PageDown}{PageDown}");
    expect(step("ST-25")).toHaveFocus();
    await user.keyboard("{PageUp}");
    expect(step("ST-15")).toHaveFocus();
  });

  it("DIS-24: the permit type column is read as a cell and is passed over by the arrows", async () => {
    const user = userEvent.setup();
    render(<Harness showPermit />);
    step("ST-01").focus();
    await user.keyboard("{ArrowRight}");
    expect(cell("ST-01", "R-01")).toHaveFocus();
    expect(within(grid()).getAllByRole("gridcell")).toHaveLength(12 * 7); // permit plus six roles
    expect(tabStops()).toHaveLength(1);
  });

  it("DIS-21, DIS-22: Enter and Space choose what is focused: a cell, a row, a role", async () => {
    const user = userEvent.setup();
    const onCell = vi.fn();
    const onRow = vi.fn();
    const onRole = vi.fn();
    render(<Harness onCell={onCell} onRow={onRow} onRole={onRole} />);
    cell("ST-02", "R-04").focus();
    await user.keyboard("{Enter}");
    expect(onCell).toHaveBeenLastCalledWith("ST-02", "R-04");
    await user.keyboard("{ArrowUp}{ArrowUp}");
    expect(header(4)).toHaveFocus();
    await user.keyboard(" ");
    expect(onRole).toHaveBeenLastCalledWith("R-04");
    step("ST-03").focus();
    await user.keyboard("{Enter}");
    expect(onRow).toHaveBeenLastCalledWith("ST-03");
  });

  it("FND-17: a click moves the tab stop to what was clicked", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(cell("ST-07", "R-05"));
    expect(tabStops()).toEqual([cell("ST-07", "R-05")]);
  });

  it("DIS-31: Review Next puts focus on the row and makes it the tab stop", () => {
    const { rerender } = render(<Harness reveal={null} />);
    rerender(<Harness reveal={{ rowId: "ST-09" }} />);
    expect(step("ST-09")).toHaveFocus();
    expect(tabStops()).toEqual([step("ST-09")]);
  });

  it("FND-17: after the rows are filtered down there is still exactly one tab stop", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<Harness rowCount={12} />);
    await user.click(cell("ST-11", "R-02"));
    rerender(<Harness rowCount={3} />);
    expect(tabStops()).toHaveLength(1);
    expect(grid().contains(tabStops()[0] ?? null)).toBe(true);
  });

  it("FND-17: a matrix with no rows has one tab stop, on the role headers", () => {
    render(<Harness rowCount={0} />);
    expect(tabStops()).toHaveLength(1);
    expect(tabStops()[0]).toBe(header(1));
  });

  it("FND-17: the scrolling box is not a tab stop of its own", () => {
    render(<Harness />);
    const box = grid().parentElement;
    expect(box?.getAttribute("tabindex")).toBeNull();
  });

  it("FND-17: it passes axe", async () => {
    const { container } = render(<Harness />);
    await expectNoAxeViolations(container);
  });

  it("FND-17: Ctrl+Page Down and Ctrl+Page Up are the browser's and are not taken by the grid", async () => {
    const user = userEvent.setup();
    render(<Harness rowCount={25} />);
    step("ST-01").focus();
    await user.keyboard("{Control>}{PageDown}{/Control}");
    expect(step("ST-01")).toHaveFocus();
    await user.keyboard("{PageDown}");
    expect(step("ST-11")).toHaveFocus();
    await user.keyboard("{Control>}{PageUp}{/Control}");
    expect(step("ST-11")).toHaveFocus();
  });

  it("DIS-31: the matrix tells the screen once it has acted on a reveal", () => {
    const onRevealed = vi.fn();
    const { rerender } = render(<Harness reveal={null} onRevealed={onRevealed} />);
    expect(onRevealed).not.toHaveBeenCalled();
    rerender(<Harness reveal={{ rowId: "ST-04" }} onRevealed={onRevealed} />);
    expect(onRevealed).toHaveBeenCalledOnce();
  });

  it("DIS-31: a matrix mounted again with the reveal cleared does not move the focus", () => {
    const first = render(<Harness reveal={{ rowId: "ST-09" }} />);
    expect(step("ST-09")).toHaveFocus();
    first.unmount();
    const before = document.body;
    render(<Harness reveal={null} />);
    expect(document.activeElement === before || document.activeElement === null).toBe(true);
  });

  it("FND-17: a cell the keyboard reaches is moved out from under a tall fixed header and the Step column", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const box = grid().parentElement as HTMLElement;
    const rect = (top: number, left: number, width: number, height: number) =>
      ({ top, left, width, height, right: left + width, bottom: top + height }) as DOMRect;
    // the box starts at 0, the header is 149 tall, the Step column 280 wide; the cell is under both
    vi.spyOn(box, "getBoundingClientRect").mockReturnValue(rect(0, 0, 900, 500));
    vi.spyOn(
      grid().querySelector("thead th") as HTMLElement,
      "getBoundingClientRect",
    ).mockReturnValue(rect(0, 0, 280, 149));
    vi.spyOn(
      grid().querySelector("tbody th") as HTMLElement,
      "getBoundingClientRect",
    ).mockReturnValue(rect(60, 0, 280, 79));
    cell("ST-03", "R-01").getBoundingClientRect = () => rect(100, 200, 96, 78);
    step("ST-03").focus();
    box.scrollTop = 500;
    box.scrollLeft = 500;
    await user.keyboard("{ArrowRight}");
    expect(box.scrollTop).toBe(500 - (149 - 100));
    expect(box.scrollLeft).toBe(500 - (280 - 200));
  });
});
