import { Button } from "../Button/Button";
import { cx } from "../cx";
import { Icon, type IconName } from "../Icon/Icon";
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
  /**
   * pill (the default): separate rounded buttons, as the Cards and List switch.
   * joined: one bordered group whose chosen option is filled, as the Generate and Import switch.
   */
  variant?: "pill" | "joined";
}

/** Two or three choices, one on at a time. Each is a toggle button that announces pressed. */
export function SegmentedControl<Value extends string>({
  label,
  options,
  value,
  onChange,
  variant = "pill",
}: SegmentedControlProps<Value>) {
  if (variant === "joined") {
    return (
      <div role="group" aria-label={label} className={styles.joined}>
        {options.map((option) => {
          const on = option.value === value;
          return (
            <button
              key={option.value}
              type="button"
              className={cx(styles.option, on && styles.on)}
              aria-pressed={on}
              onClick={() => onChange(option.value)}
            >
              {option.icon ? <Icon name={option.icon} /> : null}
              {option.label}
            </button>
          );
        })}
      </div>
    );
  }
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
