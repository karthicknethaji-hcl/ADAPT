import type { InputHTMLAttributes, Ref } from "react";
import { cx } from "../cx";
import styles from "./TextInput.module.css";

type TextInputProps = Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "className" | "style" | "type"
> & {
  type?: "text" | "search" | "email" | "url" | "number";
  /** Lets a screen move focus to the box, for example into a rename form. */
  ref?: Ref<HTMLInputElement>;
  /** search is the fixed width of the search box on Home; the default fills its column. */
  width?: "fill" | "search";
};

/** A text box. Put it inside a Field so it has a visible label. */
export function TextInput({ type = "text", width = "fill", ...rest }: TextInputProps) {
  return (
    <input
      type={type}
      className={cx(styles.input, width === "search" && styles.search)}
      {...rest}
    />
  );
}
