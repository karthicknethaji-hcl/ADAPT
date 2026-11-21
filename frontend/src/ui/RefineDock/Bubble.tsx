import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./Bubble.module.css";

interface BubbleProps {
  /** user: purple, at the right. assistant: light grey with a hairline edge, at the left. */
  from: "user" | "assistant";
  /** A failed answer keeps the assistant's look and adds a red edge. */
  failed?: boolean;
  children: ReactNode;
}

/**
 * One speech bubble of the Refine with AI conversation. Who is speaking is said in words for a
 * screen reader as well as shown by the side and the colour (FND-17: meaning is never colour alone).
 */
export function Bubble({ from, failed = false, children }: BubbleProps) {
  return (
    <div className={cx(styles.bubble, styles[from], failed && styles.failed)}>
      <span className="visually-hidden">{from === "user" ? "You: " : "The AI: "}</span>
      {children}
    </div>
  );
}
