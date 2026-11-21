import type { KeyboardEvent, Ref } from "react";
import { cx } from "../cx";
import { Icon } from "../Icon/Icon";
import styles from "./Composer.module.css";

interface ComposerProps {
  draft: string;
  onDraft: (text: string) => void;
  onSend: () => void;
  /** False while the draft is blank or a request is running. */
  canSend: boolean;
  /** Marks the box as refused: a red edge, and the box is announced as invalid. */
  invalid: boolean;
  /** The ids of the notes that describe the box (the note under it, and the error line). */
  describedBy: string;
  /** Lets the panel move focus to the box when it opens. */
  inputRef?: Ref<HTMLTextAreaElement>;
}

/**
 * The prototype's message box: a rounded box that holds a text area and a round Send button.
 * Enter sends, Shift+Enter starts a new line. The box grows with what is typed, up to 96 px, then
 * scrolls. The focus ring is drawn round the whole box.
 */
export function Composer({
  draft,
  onDraft,
  onSend,
  canSend,
  invalid,
  describedBy,
  inputRef,
}: ComposerProps) {
  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter while an input method is composing a character belongs to the input method.
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    if (canSend) onSend();
  }
  return (
    <div className={cx(styles.composer, invalid && styles.invalid)}>
      <textarea
        ref={inputRef}
        className={styles.input}
        rows={1}
        aria-label="Message to the AI"
        aria-describedby={describedBy}
        aria-invalid={invalid ? true : undefined}
        placeholder="Ask for a change"
        value={draft}
        onChange={(event) => onDraft(event.target.value)}
        onKeyDown={onKeyDown}
      />
      <button
        type="button"
        className={styles.send}
        disabled={!canSend}
        title="Send"
        onClick={onSend}
      >
        <Icon name="send" />
        <span className="visually-hidden">Send</span>
      </button>
    </div>
  );
}
