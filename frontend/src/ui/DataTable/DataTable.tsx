// Tabular data is a real table (spec 01 FND-22): a caption, column headers with scope, and an
// optional row header. A screen reader announces the headers as it moves from cell to cell.
import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./DataTable.module.css";
import { TickBox } from "./TickBox";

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

/** Rows that can be ticked, with a box in a first column and "select all" in its header. The screen
 * owns what is ticked; the table only draws it. */
export interface RowSelection<Row> {
  isChecked: (row: Row) => boolean;
  /** A row that cannot be ticked (it has already been dealt with): its box is drawn, off. */
  isDisabled?: (row: Row) => boolean;
  onToggle: (row: Row, checked: boolean) => void;
  /** What the header box shows: nothing ticked, some of the rows, or every row that can be. */
  state: "none" | "some" | "all";
  onToggleAll: (checked: boolean) => void;
  /** The accessible name of a row's box, for example "Select BR-0001-01". */
  rowLabel: (row: Row) => string;
  /** The accessible name of the header box, for example "Select all 212 shown rules". */
  allLabel: string;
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
  /** Adds a column of tick boxes in front of the others. */
  selection?: RowSelection<Row>;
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
  selection,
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
            {selection ? (
              <th scope="col" className={cx(styles.cell, styles.header, styles.tick)}>
                <span className="visually-hidden">Select rows</span>
                <TickBox
                  label={selection.allLabel}
                  checked={selection.state === "all"}
                  mixed={selection.state === "some"}
                  disabled={rows.every((row) => selection.isDisabled?.(row) ?? false)}
                  onChange={selection.onToggleAll}
                />
              </th>
            ) : null}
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
              <td className={styles.cell} colSpan={columns.length + (selection ? 1 : 0)}>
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
                  {selection ? (
                    <td className={cx(styles.cell, styles.tick)}>
                      <TickBox
                        label={selection.rowLabel(row)}
                        checked={selection.isChecked(row)}
                        disabled={selection.isDisabled?.(row) ?? false}
                        onChange={(checked) => selection.onToggle(row, checked)}
                      />
                    </td>
                  ) : null}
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
