import type { Ref, TextareaHTMLAttributes } from "react";
import styles from "./TextArea.module.css";

type TextAreaProps = Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "className" | "style"> & {
  /** Lets a screen move focus to the box. */
  ref?: Ref<HTMLTextAreaElement>;
};

/** A box for several lines of text. Put it inside a Field so it has a visible label. */
export function TextArea({ rows = 3, ...rest }: TextAreaProps) {
  return <textarea className={styles.textarea} rows={rows} {...rest} />;
}
