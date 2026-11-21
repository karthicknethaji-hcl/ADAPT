// The name of a thing in a row, as a button: bold, in the text colour, with no box. It opens the
// thing. The prototype's list rows use it for the initiative name.
import type { ReactNode } from "react";
import styles from "./NameButton.module.css";

interface NameButtonProps {
  onClick: () => void;
  children: ReactNode;
}

export function NameButton({ onClick, children }: NameButtonProps) {
  return (
    <button type="button" className={styles.button} onClick={onClick}>
      {children}
    </button>
  );
}
