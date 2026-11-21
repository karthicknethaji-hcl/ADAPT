import type { InputHTMLAttributes, Ref } from "react";
import styles from "./TextInput.module.css";

type TextInputProps = Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "className" | "style" | "type"
> & {
  type?: "text" | "search" | "email" | "url" | "number";
  /** Lets a screen move focus to the box, for example into a rename form. */
  ref?: Ref<HTMLInputElement>;
};

/** A text box. Put it inside a Field so it has a visible label. */
export function TextInput({ type = "text", ...rest }: TextInputProps) {
  return <input type={type} className={styles.input} {...rest} />;
}
