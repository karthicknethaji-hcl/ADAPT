import type { ButtonHTMLAttributes, Ref } from "react";
import { cx } from "../cx";
import { Icon, type IconName } from "../Icon/Icon";
import styles from "./Button.module.css";

export type ButtonVariant = "primary" | "secondary" | "tertiary" | "danger" | "pill";

// className and style are left out on purpose: a screen picks a variant, it does not restyle.
interface ButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "className" | "style"> {
  variant?: ButtonVariant;
  icon?: IconName;
  /** For a toggle (a view switch, a filter pill): announces pressed or not pressed. */
  pressed?: boolean;
  /** Lets a dialog or menu move focus to the button. */
  ref?: Ref<HTMLButtonElement>;
}

export function Button({
  variant = "primary",
  icon,
  pressed,
  type = "button",
  children,
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cx(styles.button, styles[variant], pressed === true && styles.pressed)}
      aria-pressed={pressed}
      {...rest}
    >
      {icon ? <Icon name={icon} /> : null}
      {children}
    </button>
  );
}
