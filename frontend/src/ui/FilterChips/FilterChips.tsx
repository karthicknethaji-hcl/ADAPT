// A row of toggle chips that each filter a table by one value and say how many rows have it (the
// prototype's disposition chips above the fit-gap table: "Standard Fit (4)"). Each chip is a real
// button that announces pressed or not pressed; one or several may be on, and none on means all
// rows. The colour is the same as the Chip of that meaning and the words always say which it is.
import { cx } from "../cx";
import type { ChipVariant } from "../Chip/Chip";
import styles from "./FilterChips.module.css";

export interface FilterChipOption {
  value: string;
  label: string;
  /** How many rows have it, counted from the screen's data and never typed. */
  count: number;
  variant: ChipVariant;
}

interface FilterChipsProps {
  /** Names the group for a screen reader, for example "Filter by disposition". */
  label: string;
  options: readonly FilterChipOption[];
  /** The values that are on. */
  pressed: readonly string[];
  onToggle: (value: string) => void;
}

export function FilterChips({ label, options, pressed, onToggle }: FilterChipsProps) {
  return (
    <div role="group" aria-label={label} className={styles.group}>
      {options.map((option) => {
        const on = pressed.includes(option.value);
        return (
          <button
            key={option.value}
            type="button"
            className={cx(styles.chip, styles[option.variant], on && styles.on)}
            aria-pressed={on}
            onClick={() => onToggle(option.value)}
          >
            {option.label} ({option.count})
          </button>
        );
      })}
    </div>
  );
}
