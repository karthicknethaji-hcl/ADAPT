// The row of filters above a long table (spec 05 DIS-44; the Fit-Gap filters of the prototype's
// `06-fitgap`): a search box, one or more selects, "Clear Filters" and, at the right, how many of the
// rows are shown ("16 of 16 lines"). Every control has a real label; the summary is announced when it
// changes. Fit-gap (M7) reuses it.
import { useId, type ReactNode } from "react";
import { LinkButton } from "../LinkButton/LinkButton";
import styles from "./FilterBar.module.css";

export interface FilterSelect {
  label: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
}

interface FilterBarProps {
  /** The search box. Left out where the screen already has one beside its view switch. */
  search?: { label: string; value: string; onChange: (value: string) => void };
  /** Toggle chips between the search box and the selects (the fit-gap's disposition chips). */
  chips?: ReactNode;
  selects: FilterSelect[];
  /** "5 of 23 rules". */
  summary: string;
  /** Clear Filters is offered, because a filter is on. */
  canClear: boolean;
  onClear: () => void;
}

export function FilterBar({ search, chips, selects, summary, canClear, onClear }: FilterBarProps) {
  const searchId = useId();
  const selectId = useId();
  return (
    <div className={styles.bar}>
      {search ? (
        <>
          <label htmlFor={searchId} className="visually-hidden">
            {search.label}
          </label>
          <input
            id={searchId}
            type="text"
            className={styles.search}
            placeholder="Search"
            value={search.value}
            onChange={(event) => search.onChange(event.target.value)}
          />
        </>
      ) : null}
      {chips}
      {selects.map((select, index) => (
        <span key={select.label}>
          <label htmlFor={`${selectId}-${index}`} className="visually-hidden">
            {select.label}
          </label>
          <select
            id={`${selectId}-${index}`}
            className={styles.select}
            value={select.value}
            onChange={(event) => select.onChange(event.target.value)}
          >
            {select.options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </span>
      ))}
      {canClear ? <LinkButton onClick={onClear}>Clear Filters</LinkButton> : null}
      <span className={styles.spacer} />
      <span className={styles.summary} role="status">
        {summary}
      </span>
    </div>
  );
}
