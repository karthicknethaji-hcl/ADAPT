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
  /** No outer border or rounded corners, for a table that fills a card edge to edge (the Process
   * Map's Control Points and Handovers). */
  bare?: boolean;
  /**
   * Makes each row choosable (the prototype's Control Points and Handovers rows select their step).
   * The first cell of the row holds a real button, stretched over the whole row, so a mouse can
   * click anywhere on it and a keyboard reaches it with Tab. `selectedKey` marks the chosen row
   * with aria-current and a tint.
   */
  onSelectRow?: (row: Row) => void;
  selectedKey?: string | null;
  /** The button's accessible name, for example "Select ST-05". Required with onSelectRow. */
  selectLabel?: (row: Row) => string;
}

export function DataTable<Row>({
  caption,
  columns,
  rows,
  rowKey,
  empty,
  compact = false,
  bare = false,
  onSelectRow,
  selectedKey = null,
  selectLabel,
}: DataTableProps<Row>) {
  return (
    // A wide table scrolls sideways inside its own box, which can take focus so a keyboard user can
    // scroll it (and the page never gains a horizontal scrollbar).
    <div
      className={cx(styles.scroll, compact && styles.compact, bare && styles.bare)}
      role="group"
      aria-label={caption}
      tabIndex={0}
    >
      <table className={cx(styles.table, compact && styles.compact, bare && styles.bare)}>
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
            rows.map((row) => {
              const key = rowKey(row);
              const chosen = onSelectRow !== undefined && selectedKey === key;
              const cellOf = (column: Column<Row>, index: number) =>
                onSelectRow !== undefined && index === 0 ? (
                  <button
                    type="button"
                    className={styles.rowButton}
                    aria-label={selectLabel?.(row)}
                    aria-current={chosen ? "true" : undefined}
                    onClick={() => onSelectRow(row)}
                  >
                    {column.render(row)}
                  </button>
                ) : (
                  column.render(row)
                );
              return (
                <tr
                  key={key}
                  className={cx(
                    styles.row,
                    onSelectRow !== undefined && styles.selectable,
                    chosen && styles.chosen,
                  )}
                >
                  {columns.map((column, index) =>
                    column.rowHeader ? (
                      <th
                        key={column.key}
                        scope="row"
                        className={cx(styles.cell, styles.rowHeader, column.fit && styles.fit)}
                      >
                        {cellOf(column, index)}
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
                        {cellOf(column, index)}
                      </td>
                    ),
                  )}
                </tr>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
}
