import { useId, type ReactNode } from "react";
import { Icon } from "../Icon/Icon";
import styles from "./Field.module.css";

/** What a control inside a Field needs, so its label, hint and error are wired by the Field. */
export interface FieldControlProps {
  id: string;
  "aria-describedby"?: string;
  "aria-invalid"?: true;
  required?: boolean;
}

interface FieldProps {
  /** The label. A placeholder is never a label (FND-17). */
  label: string;
  /** Keep the label for screen readers only, when the control says what it is by itself: the
   * search box shows "Search initiatives" as its placeholder and the selects show their value.
   * The label is still there, wired to the control, so the name is never only a placeholder. */
  labelHidden?: boolean;
  /** Under the control, in the smallest text, as the prototype draws it. */
  hint?: string;
  error?: string;
  required?: boolean;
  /** Says "(optional)" beside the label, as the prototype does for the fields it marks so. */
  optional?: boolean;
  children: (control: FieldControlProps) => ReactNode;
}

export function Field({
  label,
  labelHidden = false,
  hint,
  error,
  required,
  optional,
  children,
}: FieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy = [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(" ");
  return (
    <div className={styles.field}>
      <label htmlFor={id} className={labelHidden ? "visually-hidden" : styles.label}>
        {label}
        {required ? <span className={styles.required}> (required)</span> : null}
        {optional && !required ? <span className={styles.required}> (optional)</span> : null}
      </label>
      {children({
        id,
        "aria-describedby": describedBy || undefined,
        "aria-invalid": error ? true : undefined,
        required: required || undefined,
      })}
      {hint ? (
        <p id={hintId} className={styles.hint}>
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} role="alert" className={styles.error}>
          <Icon name="error" />
          {error}
        </p>
      ) : null}
    </div>
  );
}
