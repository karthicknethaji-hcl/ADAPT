import { Icon } from "../Icon/Icon";
import styles from "./Swimlane.module.css";

interface RemoveFlowButtonProps {
  from: string;
  to: string;
  onClick: () => void;
}

/**
 * The round red button at the middle of a flow's line, shown on the arrows of the selected step
 * (the prototype's edgex). 24 px drawn, 44 px to hit (RD-2). It is a button: it says in words which
 * flow it removes.
 */
export function RemoveFlowButton({ from, to, onClick }: RemoveFlowButtonProps) {
  const label = `Remove the flow from ${from} to ${to}`;
  return (
    <button
      type="button"
      className={styles.remove}
      aria-label={label}
      title={label}
      onClick={onClick}
    >
      <span className={styles.removeDot}>
        <Icon name="close" size="sm" />
      </span>
    </button>
  );
}
