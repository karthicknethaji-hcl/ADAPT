// A real table (spec 01 FND-22) whose rows come in groups, each group with a band that names it: the
// Deliverables list, with a band for each phase. Same look as DataTable; a separate part so the
// table that every other screen uses is not changed for one screen (M8 decision D-06).
import type { ReactNode } from "react";
import type { Column } from "../DataTable/DataTable";
import styles from "./GroupedTable.module.css";

export interface TableGroup<Row> {
  key: string;
  /** The band's bold name, for example "Frame". */
  title: string;
  /** What the group is, beside the name, for example "Capability Map Creation". */
  line?: string;
  rows: Row[];
}

interface GroupedTableProps<Row> {
  /** Names the table for a screen reader. Always required. */
  caption: string;
  columns: Column<Row>[];
  groups: TableGroup<Row>[];
  rowKey: (row: Row) => string;
  /** Shown instead of the table when no group has a row. */
  empty: ReactNode;
}

export function GroupedTable<Row>({
  caption,
  columns,
  groups,
  rowKey,
  empty,
}: GroupedTableProps<Row>) {
  if (groups.every((group) => group.rows.length === 0)) {
    return <>{empty}</>;
  }
  return (
    <div className={styles.scroll} role="group" aria-label={caption} tabIndex={0}>
      <table className={styles.table}>
        <caption className="visually-hidden">{caption}</caption>
        <thead>
          <tr>
            {columns.map((column) => (
              <th
                key={column.key}
                scope="col"
                className={`${styles.cell} ${styles.header}${column.align === "end" ? ` ${styles.end}` : ""}${column.fit ? ` ${styles.fit}` : ""}`}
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
        {groups
          .filter((group) => group.rows.length > 0)
          .map((group) => (
            <tbody key={group.key}>
              <tr>
                <th scope="rowgroup" colSpan={columns.length} className={styles.band}>
                  <strong>{group.title}</strong>
                  {group.line ? <span className={styles.line}>{group.line}</span> : null}
                </th>
              </tr>
              {group.rows.map((row) => (
                <tr key={rowKey(row)} className={styles.row}>
                  {columns.map((column) =>
                    column.rowHeader ? (
                      <th
                        key={column.key}
                        scope="row"
                        className={`${styles.cell} ${styles.rowHeader}`}
                      >
                        {column.render(row)}
                      </th>
                    ) : (
                      <td
                        key={column.key}
                        className={`${styles.cell}${column.align === "end" ? ` ${styles.end}` : ""}${column.fit ? ` ${styles.fit}` : ""}`}
                      >
                        {column.render(row)}
                      </td>
                    ),
                  )}
                </tr>
              ))}
            </tbody>
          ))}
      </table>
    </div>
  );
}
