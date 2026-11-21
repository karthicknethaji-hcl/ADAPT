import type { SelectHTMLAttributes } from "react";
import styles from "./Select.module.css";

export interface SelectOption {
  value: string;
  label: string;
}

type SelectProps = Omit<
  SelectHTMLAttributes<HTMLSelectElement>,
  "className" | "style" | "children"
> & {
  options: SelectOption[];
};

/** A drop-down list. Put it inside a Field so it has a visible label. */
export function Select({ options, ...rest }: SelectProps) {
  return (
    <select className={styles.select} {...rest}>
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  );
}
