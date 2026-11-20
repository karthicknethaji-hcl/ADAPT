// S-F8 scenario 3 (FND-22): "Given a screen shows the sources list, when a screen reader reads it,
// then it is announced as a table with column headers."
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { DataTable, type Column } from "./DataTable";

interface Source {
  id: string;
  name: string;
  pages: number | null;
}

const COLUMNS: Column<Source>[] = [
  { key: "name", header: "Name", rowHeader: true, render: (row) => row.name },
  { key: "pages", header: "Pages", align: "end", render: (row) => row.pages ?? "Not recorded" },
];
const ROWS: Source[] = [
  { id: "S1", name: "Synthetic source one", pages: 12 },
  { id: "S2", name: "Synthetic source two", pages: null },
];

describe("DataTable", () => {
  it("S-F8: it is announced as a table with a name and column headers", async () => {
    const { container } = render(
      <DataTable caption="As-is sources" columns={COLUMNS} rows={ROWS} rowKey={(row) => row.id} />,
    );
    expect(screen.getByRole("table", { name: "As-is sources" })).toBeInTheDocument();
    expect(screen.getAllByRole("columnheader").map((cell) => cell.textContent)).toEqual([
      "Name",
      "Pages",
    ]);
    await expectNoAxeViolations(container);
  });

  it("FND-22: column headers say scope col and row headers say scope row, so the link is explicit", () => {
    render(
      <DataTable caption="As-is sources" columns={COLUMNS} rows={ROWS} rowKey={(row) => row.id} />,
    );
    for (const header of screen.getAllByRole("columnheader")) {
      expect(header).toHaveAttribute("scope", "col");
    }
    for (const header of screen.getAllByRole("rowheader")) {
      expect(header).toHaveAttribute("scope", "row");
    }
  });

  it("FND-22: each row's first cell is a row header, so a cell is read with its row and column", () => {
    render(
      <DataTable caption="As-is sources" columns={COLUMNS} rows={ROWS} rowKey={(row) => row.id} />,
    );
    expect(screen.getAllByRole("rowheader").map((cell) => cell.textContent)).toEqual([
      "Synthetic source one",
      "Synthetic source two",
    ]);
    const second = screen.getByRole("row", { name: /Synthetic source two/ });
    expect(within(second).getByRole("cell")).toHaveTextContent("Not recorded");
  });

  it("an empty table says so in one row instead of showing nothing", () => {
    render(
      <DataTable
        caption="As-is sources"
        columns={COLUMNS}
        rows={[]}
        rowKey={(row: Source) => row.id}
        empty="No sources yet."
      />,
    );
    expect(screen.getByRole("cell")).toHaveTextContent("No sources yet.");
    expect(screen.getByRole("cell")).toHaveAttribute("colspan", "2");
  });

  it("FND-17: a wide table scrolls inside a focusable, named box, so a keyboard user can reach the rest", () => {
    render(
      <DataTable caption="As-is sources" columns={COLUMNS} rows={ROWS} rowKey={(row) => row.id} />,
    );
    const box = screen.getByRole("region", { name: "As-is sources" });
    expect(box).toHaveAttribute("tabindex", "0");
    expect(within(box).getByRole("table", { name: "As-is sources" })).toBeInTheDocument();
  });
});
