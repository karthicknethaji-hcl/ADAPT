import type { ButtonHTMLAttributes } from "react";
import styles from "./LinkButton.module.css";

type LinkButtonProps = Omit<
  ButtonHTMLAttributes<HTMLButtonElement>,
  "className" | "style" | "type"
>;

/**
 * An action that reads as a link: blue and underlined, with no box (the prototype's link button,
 * used in the Refine with AI panel for "Use the Whole Map", "Undo" and "Cancel"). It is a real
 * button, 44 px high. The underline carries the meaning, not the colour alone.
 */
export function LinkButton({ children, ...rest }: LinkButtonProps) {
  return (
    <button type="button" className={styles.link} {...rest}>
      {children}
    </button>
  );
}
