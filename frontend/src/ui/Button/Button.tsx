import type { ButtonHTMLAttributes, Ref } from "react";
import { cx } from "../cx";
import { Icon, type IconName } from "../Icon/Icon";
import styles from "./Button.module.css";

export type ButtonVariant = "primary" | "secondary" | "tertiary" | "danger" | "pill" | "inverse";

// className and style are left out on purpose: a screen picks a variant, it does not restyle.
interface ButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "className" | "style"> {
  variant?: ButtonVariant;
  icon?: IconName;
  /** For a toggle (a view switch, a filter pill): announces pressed or not pressed. */
  pressed?: boolean;
  /** Show the icon only. The words stay as the accessible name and as a hover tooltip. */
  iconOnly?: boolean;
  /** Lets a dialog or menu move focus to the button. */
  ref?: Ref<HTMLButtonElement>;
}

export function Button({
  variant = "primary",
  icon,
  pressed,
  iconOnly = false,
  type = "button",
  children,
  ...rest
}: ButtonProps) {
  const tooltip = iconOnly && typeof children === "string" ? children : undefined;
  return (
    <button
      type={type}
      className={cx(
        styles.button,
        styles[variant],
        pressed === true && styles.pressed,
        iconOnly && styles.iconOnly,
      )}
      aria-pressed={pressed}
      title={tooltip}
      {...rest}
    >
      {icon ? <Icon name={icon} /> : null}
      {iconOnly ? <span className="visually-hidden">{children}</span> : children}
    </button>
  );
}
