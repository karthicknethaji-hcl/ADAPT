import { useId, type ReactNode } from "react";
import { Heading } from "../Heading/Heading";
import { Text } from "../Text/Text";
import styles from "./NextActionCard.module.css";

interface NextActionCardProps {
  /** The next action, in a few words ("Confirm the baseline"). */
  title: string;
  /** One line that says why, in 56 characters of width or fewer. */
  body: string;
  /** The one button of the card. */
  action: ReactNode;
}

/**
 * The Overview's next-action card (the prototype's purple-edged panel): a title and a line of text
 * at the left, the one primary button at the right. It is the one prominent element of the screen
 * (Von Restorff), so nothing else on the Overview takes a purple edge.
 */
export function NextActionCard({ title, body, action }: NextActionCardProps) {
  const headingId = useId();
  return (
    <section className={styles.card} aria-labelledby={headingId}>
      <div className={styles.text}>
        <Heading level={2} id={headingId}>
          {title}
        </Heading>
        <Text>{body}</Text>
      </div>
      {action}
    </section>
  );
}
