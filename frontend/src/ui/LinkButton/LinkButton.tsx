import type { ButtonHTMLAttributes, Ref } from "react";
import styles from "./LinkButton.module.css";

interface LinkButtonProps extends Omit<
  ButtonHTMLAttributes<HTMLButtonElement>,
  "className" | "style" | "type"
> {
  ref?: Ref<HTMLButtonElement>;
}

/**
 * An action that reads as a link (the prototype's `btnl`): blue and underlined, with no box. It is
 * a real button, at least 44 px high. It does something on this page (choose a step, start a
 * connection); anything that goes to another page is a real link.
 */
export function LinkButton({ children, ...rest }: LinkButtonProps) {
  return (
    <button type="button" className={styles.link} {...rest}>
      {children}
    </button>
  );
}
