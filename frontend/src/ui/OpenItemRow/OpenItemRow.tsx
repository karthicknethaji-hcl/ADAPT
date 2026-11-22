// One open item in the Gaps and Questions list and in the Role Questions list (spec 05 DIS-30, DIS-33;
// the prototype's `qrow` beside a 20 px tick box): a tick box that turns the item into a workshop
// question, and a button that chooses it for the Details panel. The item's id, its type chip and its
// priority chip are words; the priority is "Not recorded" when the sources give none.
import type { ReactNode } from "react";
import { cx } from "../cx";
import { Chip, type ChipVariant } from "../Chip/Chip";
import { NOT_RECORDED } from "../Value/Value";
import styles from "./OpenItemRow.module.css";

/** The chip look of each open item type, as the prototype draws them: amber for a difference or a
 * conflict, red for a step outside the map, blue for a document not supplied, neutral otherwise. */
export function itemTypeVariant(type: string): ChipVariant {
  if (type === "Difference" || type === "Role Conflict") return "amber";
  if (type === "Outside the Map") return "red";
  if (type === "Not Supplied") return "blue";
  return "neutral";
}

interface OpenItemRowProps {
  id: string;
  type: string;
  /** High, Medium, Low, or the source's own word (Needed, Decide). null is "Not recorded". */
  chip: string | null;
  title: string;
  /** The item is a workshop question. */
  included: boolean;
  onInclude: (included: boolean) => void;
  selected?: boolean;
  /** Choose the item for the Details panel. Leave out where the row only lists (Role Questions). */
  onSelect?: () => void;
  /** Why the tick box is off (a frozen baseline), in words. */
  locked?: string;
  /** Replaces the button with a link-style action beside the title ("Open in Gaps and Questions"). */
  action?: ReactNode;
}

export function OpenItemRow({
  id,
  type,
  chip,
  title,
  included,
  onInclude,
  selected = false,
  onSelect,
  locked,
  action,
}: OpenItemRowProps) {
  const body = (
    <>
      <span className={styles.top}>
        <span className={styles.id}>{id}</span>
        <Chip variant={itemTypeVariant(type)}>{type}</Chip>
        <Chip variant="plain">{chip ?? NOT_RECORDED}</Chip>
      </span>
      <span className={styles.title}>{title}</span>
    </>
  );
  return (
    <div className={styles.row}>
      <label className={styles.tick}>
        <input
          type="checkbox"
          className={styles.box}
          checked={included}
          disabled={locked !== undefined}
          title={locked}
          onChange={(event) => onInclude(event.target.checked)}
        />
        <span className="visually-hidden">Add {id} to the workshop questions</span>
      </label>
      {onSelect ? (
        <button
          type="button"
          className={cx(styles.card, selected && styles.on)}
          aria-current={selected ? "true" : undefined}
          onClick={onSelect}
        >
          {body}
        </button>
      ) : (
        <div className={cx(styles.card, styles.listing)}>
          {body}
          {action}
        </div>
      )}
    </div>
  );
}
