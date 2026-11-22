// The RACI matrix (spec 05 DIS-21 to DIS-24; FND-22; the prototype's `rrow` grid): steps as rows and
// roles as columns, in a real table, with the header and the Step column fixed while the rest scrolls
// inside its own box. A row is chosen from its first cell, a role from its column header, a cell
// from the cell itself: each is a real button. An empty cell shows a "+" when pointed at or focused.
// The permit type is a plain column, never a switcher (DIS-24), shown only when asked for.
import { useEffect, useRef, type ReactNode } from "react";
import { cx } from "../cx";
import styles from "./RaciMatrix.module.css";

export interface MatrixRole {
  id: string;
  name: string;
  tier: string | null;
}

export interface MatrixRowSpec {
  id: string;
  label: string;
  /** "S1, page 6", or null when no source is recorded. */
  foot: string | null;
  permit: string | null;
  /** The flag badges after the id (No A, Joint A, No Role, Review). */
  badges: ReactNode;
  /** Muted, because the Needs Review filter is on and this row does not need it. */
  dimmed: boolean;
}

export interface MatrixCell {
  rowId: string;
  roleId: string;
}

interface RaciMatrixProps {
  /** Names the table for a screen reader. */
  caption: string;
  roles: MatrixRole[];
  rows: MatrixRowSpec[];
  /** Draw the Permit Type column. */
  showPermit: boolean;
  selectedRowId: string | null;
  selectedCell: MatrixCell | null;
  onSelectRow: (rowId: string) => void;
  onSelectRole: (roleId: string) => void;
  onSelectCell: (rowId: string, roleId: string) => void;
  /** The letters of a cell, or null when it holds none (the cell then shows the "+"). */
  cellContent: (rowId: string, roleId: string) => ReactNode;
  /** The cell's accessible name, for example "Issuer, ST-05: R, Responsible, stated". */
  cellLabel: (rowId: string, roleId: string) => string;
  /** Bring a row into view and put focus on its first cell (Review Next). */
  reveal?: { rowId: string } | null;
}

export function RaciMatrix({
  caption,
  roles,
  rows,
  showPermit,
  selectedRowId,
  selectedCell,
  onSelectRow,
  onSelectRole,
  onSelectCell,
  cellContent,
  cellLabel,
  reveal = null,
}: RaciMatrixProps) {
  const buttons = useRef(new Map<string, HTMLButtonElement>());
  useEffect(() => {
    if (reveal === null) return;
    const button = buttons.current.get(reveal.rowId);
    button?.scrollIntoView?.({ block: "nearest" });
    button?.focus({ preventScroll: true });
  }, [reveal]);

  return (
    <div className={styles.scroll} role="group" aria-label={caption} tabIndex={0}>
      <table className={styles.table}>
        <caption className="visually-hidden">{caption}</caption>
        <colgroup>
          <col className={styles.stepCol} />
          {showPermit ? <col className={styles.permitCol} /> : null}
          {roles.map((role) => (
            <col key={role.id} className={styles.roleCol} />
          ))}
        </colgroup>
        <thead>
          <tr>
            <th scope="col" className={cx(styles.head, styles.stepHead)}>
              Step
            </th>
            {showPermit ? (
              <th scope="col" className={cx(styles.head, styles.permitHead)}>
                Permit Type
              </th>
            ) : null}
            {roles.map((role) => (
              <th key={role.id} scope="col" className={styles.head}>
                <button
                  type="button"
                  className={styles.roleButton}
                  aria-label={`Open ${role.name}`}
                  onClick={() => onSelectRole(role.id)}
                >
                  <span className={styles.roleName}>{role.name}</span>
                  <span className={styles.tier}>{role.tier ?? "Not recorded"}</span>
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} className={cx(styles.row, row.dimmed && styles.dimmed)}>
              <th
                scope="row"
                className={cx(styles.stepCell, selectedRowId === row.id && styles.on)}
              >
                <button
                  type="button"
                  className={styles.stepButton}
                  aria-current={selectedRowId === row.id ? "true" : undefined}
                  ref={(node) => {
                    if (node) buttons.current.set(row.id, node);
                    else buttons.current.delete(row.id);
                  }}
                  onClick={() => onSelectRow(row.id)}
                >
                  <span className={styles.stepTop}>
                    <span className={styles.stepId}>{row.id}</span>
                    {row.badges}
                  </span>
                  <span className={styles.stepLabel}>{row.label}</span>
                  <span className={styles.foot}>{row.foot ?? "Not recorded"}</span>
                </button>
              </th>
              {showPermit ? (
                <td className={styles.permitCell}>{row.permit ?? "Not recorded"}</td>
              ) : null}
              {roles.map((role) => {
                const content = cellContent(row.id, role.id);
                const chosen = selectedCell?.rowId === row.id && selectedCell.roleId === role.id;
                return (
                  <td key={role.id} className={cx(styles.cell, chosen && styles.cellOn)}>
                    <button
                      type="button"
                      className={styles.cellButton}
                      aria-label={cellLabel(row.id, role.id)}
                      aria-current={chosen ? "true" : undefined}
                      onClick={() => onSelectCell(row.id, role.id)}
                    >
                      {content ?? (
                        <span className={styles.plus} aria-hidden="true">
                          +
                        </span>
                      )}
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
