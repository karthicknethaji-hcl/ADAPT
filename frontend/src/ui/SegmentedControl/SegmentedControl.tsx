import { Button } from "../Button/Button";
import type { IconName } from "../Icon/Icon";
import styles from "./SegmentedControl.module.css";

export interface SegmentOption<Value extends string> {
  value: Value;
  label: string;
  icon?: IconName;
}

interface SegmentedControlProps<Value extends string> {
  /** Names the group for a screen reader, for example "View". */
  label: string;
  options: SegmentOption<Value>[];
  value: Value;
  onChange: (value: Value) => void;
}

/** Two or three choices, one on at a time. Each is a toggle button that announces pressed. */
export function SegmentedControl<Value extends string>({
  label,
  options,
  value,
  onChange,
}: SegmentedControlProps<Value>) {
  return (
    <div role="group" aria-label={label} className={styles.group}>
      {options.map((option) => (
        <Button
          key={option.value}
          variant="pill"
          icon={option.icon}
          pressed={option.value === value}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </Button>
      ))}
    </div>
  );
}
