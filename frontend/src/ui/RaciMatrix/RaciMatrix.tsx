// The RACI matrix (spec 05 DIS-21 to DIS-24; FND-22; the prototype's `rrow` grid): steps as rows and
// roles as columns, in a real table, with the header and the Step column fixed while the rest scrolls
// inside its own box. A row is chosen from its first cell, a role from its column header, a cell
// from the cell itself: each is a real button. An empty cell shows a "+" when pointed at or focused.
// The permit type is a plain column, never a switcher (DIS-24), shown only when asked for.
//
// Keyboard (M9, FND-17): the table is an ARIA data grid with ONE tab stop that moves with the arrow
// keys, as in the ARIA Authoring Practices "data grid". A 111 by 24 matrix has about 2,700 buttons;
// a tab stop on each would take thousands of key presses to pass. Arrows move one cell, Home and End
// go to the ends of a row, Ctrl+Home and Ctrl+End to the corners, Page Up and Page Down ten rows.
// Enter and Space choose what is focused, as for any button. The look is unchanged.
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FocusEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react";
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
  /** Called once the matrix has acted on `reveal`, so the screen can clear it: a matrix that is
   * mounted again later must not move the focus to a row asked for long ago. */
  onRevealed?: () => void;
}

/** A place in the grid. Row -1 is the role header row, rows 0 and up are the steps; column 0 is the
 * Step column and columns 1 and up are the roles. The permit column holds text only: not a stop. */
interface GridPosition {
  row: number;
  col: number;
}

const PAGE = 10;

const keyOf = ({ row, col }: GridPosition) => `${row}:${col}`;

/** The position a button of the grid holds, read from the attributes it was given. */
function positionOf(target: EventTarget): GridPosition | null {
  if (!(target instanceof HTMLElement)) return null;
  const row = target.dataset["gridRow"];
  const col = target.dataset["gridCol"];
  if (row === undefined || col === undefined) return null;
  return { row: Number(row), col: Number(col) };
}

/** Keep a position on a button that exists: after the rows are filtered the tab stop may be past
 * the end. The Step header has no control, so the header row starts at the first role. */
function clampPosition(position: GridPosition, lastRow: number, lastCol: number): GridPosition {
  const col = Math.min(Math.max(position.col, 0), lastCol);
  if (lastRow < 0) return { row: -1, col: Math.max(col, 1) }; // no rows: the role headers
  const floor = col === 0 ? 0 : -1;
  return { row: Math.min(Math.max(position.row, floor), lastRow), col };
}

/** Where a key moves the focus to, or null when the key is not one of the grid's. */
function moveFrom(
  from: GridPosition,
  key: string,
  ctrl: boolean,
  lastRow: number,
  lastCol: number,
): GridPosition | null {
  const firstCol = from.row === -1 ? 1 : 0;
  const to = (row: number, col: number) => clampPosition({ row, col }, lastRow, lastCol);
  switch (key) {
    case "ArrowRight":
      return to(from.row, from.col + 1);
    case "ArrowLeft":
      return to(from.row, Math.max(from.col - 1, firstCol));
    case "ArrowDown":
      return to(from.row + 1, from.col);
    case "ArrowUp":
      return to(from.row - 1, from.col);
    case "PageDown":
      return to(from.row + PAGE, from.col);
    case "PageUp":
      return to(from.row - PAGE, from.col);
    case "Home":
      return ctrl ? to(0, 0) : to(from.row, firstCol);
    case "End":
      return ctrl ? to(lastRow, lastCol) : to(from.row, lastCol);
    default:
      return null;
  }
}

/** After the browser has brought a button into view, move the box on if the fixed header or the
 * fixed Step column is on top of it. The header is as tall as its longest role name wraps, so the
 * height is read from the page, not assumed (a fixed scroll padding left a cell under a 149 px
 * header, seen in the browser). Does nothing for the header row or the Step column themselves. */
function keepClearOfFixedCells(box: HTMLElement, button: HTMLElement, position: GridPosition) {
  const view = box.getBoundingClientRect();
  const at = button.getBoundingClientRect();
  if (position.row >= 0) {
    const head = box.querySelector("thead th")?.getBoundingClientRect().height ?? 0;
    const hidden = view.top + head - at.top;
    if (hidden > 0) box.scrollTop -= hidden;
  }
  if (position.col >= 1) {
    const step = box.querySelector("tbody th")?.getBoundingClientRect().width ?? 0;
    const hidden = view.left + step - at.left;
    if (hidden > 0) box.scrollLeft -= hidden;
  }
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
  onRevealed,
}: RaciMatrixProps) {
  const buttons = useRef(new Map<string, HTMLButtonElement>());
  const scrollBox = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState<GridPosition>({ row: 0, col: 0 });
  const lastRow = rows.length - 1;
  const lastCol = roles.length;
  const here = clampPosition(active, lastRow, lastCol);

  const focusAt = useCallback((position: GridPosition) => {
    const button = buttons.current.get(keyOf(position));
    if (!button) return;
    setActive(position);
    button.scrollIntoView?.({ block: "nearest", inline: "nearest" });
    if (scrollBox.current) keepClearOfFixedCells(scrollBox.current, button, position);
    button.focus({ preventScroll: true });
  }, []);

  useEffect(() => {
    if (reveal === null) return;
    const index = rows.findIndex((row) => row.id === reveal.rowId);
    if (index < 0) return;
    focusAt({ row: index, col: 0 });
    onRevealed?.();
    // `rows` is read for the index only: a new list of rows must not pull the focus again.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reveal]);

  const onFocus = (event: FocusEvent<HTMLTableElement>) => {
    const position = positionOf(event.target);
    if (position) setActive(position);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTableElement>) => {
    const from = positionOf(event.target);
    if (!from || event.altKey || event.metaKey) return;
    // Ctrl with a Page key is the browser's tab switch; only Ctrl+Home and Ctrl+End are the grid's.
    if (event.ctrlKey && event.key !== "Home" && event.key !== "End") return;
    const to = moveFrom(from, event.key, event.ctrlKey, lastRow, lastCol);
    if (to === null) return;
    event.preventDefault();
    if (to.row !== from.row || to.col !== from.col) focusAt(to);
  };

  /** What every button of the grid carries: its place, whether it is the tab stop, its ref. */
  const stop = (position: GridPosition) => ({
    ref: (node: HTMLButtonElement | null) => {
      if (node) buttons.current.set(keyOf(position), node);
      else buttons.current.delete(keyOf(position));
    },
    tabIndex: here.row === position.row && here.col === position.col ? 0 : -1,
    "data-grid-row": position.row,
    "data-grid-col": position.col,
  });

  return (
    <div className={styles.scroll} role="group" aria-label={caption} ref={scrollBox}>
      <table
        className={styles.table}
        role="grid"
        aria-label={caption}
        onFocus={onFocus}
        onKeyDown={onKeyDown}
      >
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
            {roles.map((role, roleIndex) => (
              <th key={role.id} scope="col" className={styles.head}>
                <button
                  type="button"
                  className={styles.roleButton}
                  aria-label={`Open ${role.name}`}
                  onClick={() => onSelectRole(role.id)}
                  {...stop({ row: -1, col: roleIndex + 1 })}
                >
                  <span className={styles.roleName}>{role.name}</span>
                  <span className={styles.tier}>{role.tier ?? "Not recorded"}</span>
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, rowIndex) => (
            <tr key={row.id} className={cx(styles.row, row.dimmed && styles.dimmed)}>
              <th
                scope="row"
                role="rowheader"
                className={cx(styles.stepCell, selectedRowId === row.id && styles.on)}
              >
                <button
                  type="button"
                  className={styles.stepButton}
                  aria-current={selectedRowId === row.id ? "true" : undefined}
                  onClick={() => onSelectRow(row.id)}
                  {...stop({ row: rowIndex, col: 0 })}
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
                <td role="gridcell" className={styles.permitCell}>
                  {row.permit ?? "Not recorded"}
                </td>
              ) : null}
              {roles.map((role, roleIndex) => {
                const content = cellContent(row.id, role.id);
                const chosen = selectedCell?.rowId === row.id && selectedCell.roleId === role.id;
                return (
                  <td
                    key={role.id}
                    role="gridcell"
                    className={cx(styles.cell, chosen && styles.cellOn)}
                  >
                    <button
                      type="button"
                      className={styles.cellButton}
                      aria-label={cellLabel(row.id, role.id)}
                      aria-current={chosen ? "true" : undefined}
                      onClick={() => onSelectCell(row.id, role.id)}
                      {...stop({ row: rowIndex, col: roleIndex + 1 })}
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
