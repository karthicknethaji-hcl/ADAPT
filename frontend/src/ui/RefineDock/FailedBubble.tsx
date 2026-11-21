import { Button } from "../Button/Button";
import { Icon } from "../Icon/Icon";
import { Bubble } from "./Bubble";
import type { RefineFailure } from "./types";
import styles from "./FailedBubble.module.css";

interface FailedBubbleProps {
  failure: RefineFailure;
  onRetry: () => void;
}

/**
 * An answer that could not be given (AIS-13): what failed and what was kept, in the assistant's
 * own bubble, with Retry. Every failure offers Retry; one a repeat may not fix says so. Not drawn
 * by the prototype: proposed, not approved.
 */
export function FailedBubble({ failure, onRetry }: FailedBubbleProps) {
  const text =
    `I could not answer that: ${failure.message} ${failure.kept}` +
    (failure.retryable ? "" : " A repeat may fail the same way until the cause is fixed.");
  return (
    <Bubble from="assistant" failed>
      <div className={styles.row}>
        <span className={styles.icon}>
          <Icon name="error" />
        </span>
        <p className={styles.text}>{text}</p>
      </div>
      <div className={styles.actions}>
        <Button variant="secondary" icon="reset" onClick={onRetry}>
          Retry
        </Button>
      </div>
    </Bubble>
  );
}
