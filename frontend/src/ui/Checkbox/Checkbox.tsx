import { useId, type ReactNode } from "react";

import styles from "./Checkbox.module.css";

interface CheckboxProps {
  /** The words that say what ticking it means. They are the label: the whole line is clickable. */
  label: ReactNode;
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
  /** Under the label, in the smallest text, for example which pages. It is read out with the box
   * as its description, not as part of its name. */
  hint?: string;
}

/**
 * A tick box with its words beside it (the prototype's `ck` row). The label is a real label wrapped
 * around the box, so the whole line is one 44 px target and a screen reader says the words with
 * the state. It is controlled: the screen decides what ticking does.
 */
export function Checkbox({ label, checked, onChange, disabled = false, hint }: CheckboxProps) {
  const hintId = useId();
  return (
    <div className={styles.wrap}>
      <label className={styles.row}>
        <input
          type="checkbox"
          className={styles.box}
          checked={checked}
          disabled={disabled}
          aria-describedby={hint ? hintId : undefined}
          onChange={(event) => onChange(event.target.checked)}
        />
        <span>{label}</span>
      </label>
      {hint ? (
        <span id={hintId} className={styles.hint}>
          {hint}
        </span>
      ) : null}
    </div>
  );
}
