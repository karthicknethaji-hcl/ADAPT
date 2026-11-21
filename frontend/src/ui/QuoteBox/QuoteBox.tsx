import type { ReactNode } from "react";
import styles from "./QuoteBox.module.css";

interface QuoteBoxProps {
  children: ReactNode;
  /** Mark the text as the passage a step rests on (the prototype's amber underline). */
  highlight?: boolean;
  /** Put the text in quotation marks, as the Evidence section does. */
  quoted?: boolean;
}

/**
 * A passage from a source document, in a bordered box (the prototype's `page`): Source Text and
 * Evidence in the Details panel. The text is document content, so it is only ever shown as text.
 * With `highlight` it carries the amber mark, which is also a heavier underline, not colour alone.
 */
export function QuoteBox({ children, highlight = false, quoted = false }: QuoteBoxProps) {
  const text = quoted ? <>&ldquo;{children}&rdquo;</> : children;
  return <div className={styles.box}>{highlight ? <mark>{text}</mark> : text}</div>;
}
