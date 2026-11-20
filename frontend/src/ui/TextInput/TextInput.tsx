import type { InputHTMLAttributes } from "react";
import styles from "./TextInput.module.css";

type TextInputProps = Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "className" | "style" | "type"
> & {
  type?: "text" | "search" | "email" | "url" | "number";
};

/** A text box. Put it inside a Field so it has a visible label. */
export function TextInput({ type = "text", ...rest }: TextInputProps) {
  return <input type={type} className={styles.input} {...rest} />;
}
