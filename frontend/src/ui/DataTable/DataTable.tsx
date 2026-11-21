// Tabular data is a real table (spec 01 FND-22): a caption, column headers with scope, and an
// optional row header. A screen reader announces the headers as it moves from cell to cell.
import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./DataTable.module.css";

export interface Column<Row> {
  key: string;
  header: string;
  render: (row: Row) => ReactNode;
  /** The cell that names its row, such as the initiative name. It becomes a row header. */
  rowHeader?: boolean;
  /** Keep the header text for screen readers only, for a column of actions that needs no title. */
  headerHidden?: boolean;
  align?: "start" | "end";
}

interface DataTableProps<Row> {
  /** Names the table for a screen reader. Always required. */
  caption: string;
  columns: Column<Row>[];
  rows: Row[];
  rowKey: (row: Row) => string;
  /** Shown instead of rows when there are none. */
  empty?: ReactNode;
}

export function DataTable<Row>({ caption, columns, rows, rowKey, empty }: DataTableProps<Row>) {
  return (
    // A wide table scrolls sideways inside its own box, which can take focus so a keyboard user can
    // scroll it (and the page never gains a horizontal scrollbar).
    <div className={styles.scroll} role="group" aria-label={caption} tabIndex={0}>
      <table className={styles.table}>
        <caption className="visually-hidden">{caption}</caption>
        <thead>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                scope="col"
                className={cx(styles.cell, styles.header, column.align === "end" && styles.end)}
              >
                {column.headerHidden ? (
                  <span className="visually-hidden">{column.header}</span>
                ) : (
                  column.header
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr>
              <td className={styles.cell} colSpan={columns.length}>
                {empty ?? "Nothing to show."}
              </td>
            </tr>
          ) : (
            rows.map((row) => (
              <tr key={rowKey(row)} className={styles.row}>
                {columns.map((column) =>
                  column.rowHeader ? (
                    <th key={column.key} scope="row" className={cx(styles.cell, styles.rowHeader)}>
                      {column.render(row)}
                    </th>
                  ) : (
                    <td
                      key={column.key}
                      className={cx(styles.cell, column.align === "end" && styles.end)}
                    >
                      {column.render(row)}
                    </td>
                  ),
                )}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}
