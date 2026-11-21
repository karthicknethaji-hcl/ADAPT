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
  /** Take only the room its content needs; the other columns share what is left. */
  fit?: boolean;
}

interface DataTableProps<Row> {
  /** Names the table for a screen reader. Always required. */
  caption: string;
  columns: Column<Row>[];
  rows: Row[];
  rowKey: (row: Row) => string;
  /** Shown instead of rows when there are none. */
  empty?: ReactNode;
  /** Rows 8 px shorter above and below, for a table whose cells hold controls that are already 44 px
   * high (the Discover sources: the prototype's 8 px row padding). */
  compact?: boolean;
}

export function DataTable<Row>({
  caption,
  columns,
  rows,
  rowKey,
  empty,
  compact = false,
}: DataTableProps<Row>) {
  return (
    // A wide table scrolls sideways inside its own box, which can take focus so a keyboard user can
    // scroll it (and the page never gains a horizontal scrollbar).
    <div
      className={cx(styles.scroll, compact && styles.compact)}
      role="group"
      aria-label={caption}
      tabIndex={0}
    >
      <table className={cx(styles.table, compact && styles.compact)}>
        <caption className="visually-hidden">{caption}</caption>
        <thead>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                scope="col"
                className={cx(
                  styles.cell,
                  styles.header,
                  column.align === "end" && styles.end,
                  column.fit && styles.fit,
                )}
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
                    <th
                      key={column.key}
                      scope="row"
                      className={cx(styles.cell, styles.rowHeader, column.fit && styles.fit)}
                    >
                      {column.render(row)}
                    </th>
                  ) : (
                    <td
                      key={column.key}
                      className={cx(
                        styles.cell,
                        column.align === "end" && styles.end,
                        column.fit && styles.fit,
                      )}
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
