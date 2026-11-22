// The tick box of a table row, and of its header ("select all"). It is a real checkbox inside a real
// label, so the whole 44 px square is one target and a screen reader says the label with the state.
// The header's box shows a dash when some rows are ticked (aria "mixed"). It sits above a row's
// stretched select button, so ticking never also opens the row.
import { useEffect, useRef } from "react";
import styles from "./DataTable.module.css";

interface TickBoxProps {
  /** What ticking it means, for example "Select BR-0001-01 to send". Read out with the state. */
  label: string;
  checked: boolean;
  /** Some, not all, of what it stands for is ticked (the header box only). */
  mixed?: boolean;
  disabled?: boolean;
  onChange: (checked: boolean) => void;
}

export function TickBox({
  label,
  checked,
  mixed = false,
  disabled = false,
  onChange,
}: TickBoxProps) {
  const box = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (box.current) box.current.indeterminate = mixed && !checked;
  }, [mixed, checked]);
  return (
    <label className={styles.tickLabel}>
      <input
        ref={box}
        type="checkbox"
        className={styles.tickBox}
        aria-label={label}
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
      />
    </label>
  );
}
