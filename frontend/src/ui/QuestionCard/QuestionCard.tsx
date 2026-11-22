// One workshop question (spec 05 DIS-34; the prototype's `qcard`): its number, where it came from, a
// priority, move up, move down and remove, and its words in a box the person edits. Each control has
// a name that says which question it is for, because a list of them is read out one by one.
import { useId, useState, type ReactNode } from "react";
import { Button } from "../Button/Button";
import { Chip } from "../Chip/Chip";
import { NOT_RECORDED } from "../Value/Value";
import styles from "./QuestionCard.module.css";

export type QuestionPriority = "High" | "Medium" | "Low";
const PRIORITIES: QuestionPriority[] = ["High", "Medium", "Low"];

interface QuestionCardProps {
  number: number;
  /** "Q-01", "From U-05" or "Added by you". */
  sourceLabel: string;
  sourceKind: "recorded" | "from_item" | "added";
  /** The recorded priority: High, Medium, Low, "Blocking", or null for Not recorded. */
  priority: string | null;
  text: string;
  isFirst: boolean;
  isLast: boolean;
  /** Recorded questions cannot be removed; the button is off and says why in its title. */
  canRemove: boolean;
  /** Every control is off, and this is why. */
  locked?: string;
  /** Keeps the words. A promise that resolves false (the save was refused) leaves the typed text in
   * the box, so it is not lost. */
  onText: (text: string) => unknown;
  onPriority: (priority: QuestionPriority) => void;
  onMove: (direction: "up" | "down") => void;
  onRemove: () => void;
  /** More chips after the source chip (Edited). */
  extra?: ReactNode;
}

export function QuestionCard({
  number,
  sourceLabel,
  sourceKind,
  priority,
  text,
  isFirst,
  isLast,
  canRemove,
  locked,
  onText,
  onPriority,
  onMove,
  onRemove,
  extra,
}: QuestionCardProps) {
  const textId = useId();
  const [draft, setDraft] = useState<string | null>(null);
  const shown = draft ?? text;
  const name = `question ${number}`;
  const known = PRIORITIES.find((word) => word === priority);
  // A priority the product does not offer (Blocking, Not recorded) is shown as it is and stays until
  // a person chooses one of the three.
  const current = known ?? "";
  return (
    <li className={styles.card}>
      <div className={styles.head}>
        <strong>{number}</strong>
        <Chip variant={sourceKind === "added" ? "purple" : "plain"}>{sourceLabel}</Chip>
        {extra}
        <span className={styles.spacer} />
        <select
          className={styles.priority}
          aria-label={`Priority of ${name}`}
          value={current}
          disabled={locked !== undefined}
          title={locked}
          onChange={(event) => {
            const chosen = PRIORITIES.find((word) => word === event.target.value);
            if (chosen) onPriority(chosen);
          }}
        >
          {known === undefined ? (
            <option value="" disabled>
              {priority ?? NOT_RECORDED}
            </option>
          ) : null}
          {PRIORITIES.map((word) => (
            <option key={word} value={word}>
              {word}
            </option>
          ))}
        </select>
        <Button
          variant="tertiary"
          icon="arrow-up"
          iconOnly
          disabled={isFirst || locked !== undefined}
          title={locked}
          onClick={() => onMove("up")}
        >
          {`Move ${name} up`}
        </Button>
        <Button
          variant="tertiary"
          icon="arrow-down"
          iconOnly
          disabled={isLast || locked !== undefined}
          title={locked}
          onClick={() => onMove("down")}
        >
          {`Move ${name} down`}
        </Button>
        <Button
          variant="tertiary"
          icon="close"
          iconOnly
          disabled={!canRemove || locked !== undefined}
          title={locked ?? (canRemove ? undefined : "A recorded question stays in the list.")}
          onClick={onRemove}
        >
          {`Remove ${name}`}
        </Button>
      </div>
      <label htmlFor={textId} className="visually-hidden">
        {`Words of ${name}`}
      </label>
      <textarea
        id={textId}
        className={styles.text}
        rows={2}
        value={shown}
        disabled={locked !== undefined}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={() => {
          if (draft === null) return;
          if (draft === text) {
            setDraft(null);
            return;
          }
          void Promise.resolve(onText(draft)).then((kept) => {
            if (kept !== false) setDraft(null); // false: refused, the typed words stay
          });
        }}
      />
    </li>
  );
}
