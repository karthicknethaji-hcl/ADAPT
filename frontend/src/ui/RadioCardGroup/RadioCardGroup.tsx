// A group of choices drawn as cards, one chosen at a time (the prototype's `tcard`: the two choices
// of "Which Target Solution?" and the list of suggested solutions). Each card is a real label around
// a real radio input, so the whole card is one target, the arrow keys move between the cards of a
// group as they do between any radio buttons, and the focus ring is drawn around the card.
import { useId, type ReactNode } from "react";
import { cx } from "../cx";
import styles from "./RadioCardGroup.module.css";

export interface RadioCardOption {
  value: string;
  /** The bold name. It names the radio for a screen reader; the rest describes it. */
  title: string;
  /** Small words on the title's line, for example "Northbeam Software, Cloud". */
  aside?: string;
  /** The line under the title, in the body size. */
  description?: string;
  /** More lines under it, in the smallest text, one each. */
  notes?: readonly string[];
  /** A row under the lines, for example chips. It is part of the card's description. */
  extra?: ReactNode;
  disabled?: boolean;
}

interface RadioCardGroupProps {
  /** Names the group for a screen reader, for example "Target solution". */
  label: string;
  options: readonly RadioCardOption[];
  /** The chosen option's value, or null when none is chosen. */
  value: string | null;
  onChange: (value: string) => void;
  /** columns: the cards side by side in two equal columns (the two choices); list: one under
   * another (the suggestions). Two columns become one on a narrow screen. */
  layout?: "columns" | "list";
  /** Every card is off, for a confirmed version that is read-only. */
  disabled?: boolean;
}

export function RadioCardGroup({
  label,
  options,
  value,
  onChange,
  layout = "list",
  disabled = false,
}: RadioCardGroupProps) {
  const name = useId();
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={cx(styles.group, layout === "columns" ? styles.columns : styles.list)}
    >
      {options.map((option) => (
        <Card
          key={option.value}
          option={option}
          name={name}
          checked={option.value === value}
          disabled={disabled || option.disabled === true}
          onChange={onChange}
        />
      ))}
    </div>
  );
}

interface CardProps {
  option: RadioCardOption;
  name: string;
  checked: boolean;
  disabled: boolean;
  onChange: (value: string) => void;
}

function Card({ option, name, checked, disabled, onChange }: CardProps) {
  const id = useId();
  const titleId = `${id}-title`;
  const restId = `${id}-rest`;
  const hasRest =
    option.description !== undefined ||
    (option.notes?.length ?? 0) > 0 ||
    option.extra !== undefined;
  return (
    <label className={cx(styles.card, checked && styles.checked, disabled && styles.disabled)}>
      <input
        type="radio"
        className={styles.radio}
        name={name}
        value={option.value}
        checked={checked}
        disabled={disabled}
        aria-labelledby={titleId}
        aria-describedby={hasRest ? restId : undefined}
        onChange={() => onChange(option.value)}
      />
      <span className={styles.body}>
        <span className={styles.head}>
          <strong id={titleId}>{option.title}</strong>
          {option.aside ? <span className={styles.small}>{option.aside}</span> : null}
        </span>
        {hasRest ? (
          <span id={restId} className={styles.rest}>
            {option.description ? <span>{option.description}</span> : null}
            {option.notes?.map((note) => (
              <span key={note} className={styles.small}>
                {note}
              </span>
            ))}
            {option.extra ? <span className={styles.extra}>{option.extra}</span> : null}
          </span>
        ) : null}
      </span>
    </label>
  );
}
