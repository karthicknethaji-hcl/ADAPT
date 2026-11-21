import { Bubble } from "./Bubble";
import { LinkButton } from "./LinkButton";
import styles from "./ThinkingBubble.module.css";

interface ThinkingBubbleProps {
  /** The step the backend says the request is on, for example "Checking the proposal". */
  stage: string | null;
  onCancel: () => void;
}

/**
 * The assistant's bubble while a request runs (AIS-11): the prototype's "Thinking…", with the name
 * of the stage added in the smallest text and a Cancel link. The list that holds it is a polite
 * live region, so a new stage name is announced.
 */
export function ThinkingBubble({ stage, onCancel }: ThinkingBubbleProps) {
  return (
    <Bubble from="assistant">
      <div className={styles.row}>
        <span className={styles.words}>Thinking…</span>
        {stage ? <span className={styles.words}>{stage}</span> : null}
        <LinkButton onClick={onCancel}>Cancel</LinkButton>
      </div>
    </Bubble>
  );
}
