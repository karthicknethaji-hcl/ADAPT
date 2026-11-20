import type { ReactNode } from "react";
import { cx } from "../cx";
import { Icon, type IconName } from "../Icon/Icon";
import styles from "./Banner.module.css";

export type BannerVariant = "info" | "warning" | "error" | "success";

const ICONS: Record<BannerVariant, IconName> = {
  info: "info",
  warning: "warning",
  error: "error",
  success: "success",
};

interface BannerProps {
  variant: BannerVariant;
  title?: string;
  /** What the reader can do about it, such as a Retry button (spec 01 section 5.4, Error). */
  action?: ReactNode;
  children: ReactNode;
}

/** A message in the page. An error is announced at once; the rest wait their turn. */
export function Banner({ variant, title, action, children }: BannerProps) {
  return (
    <div
      className={cx(styles.banner, styles[variant])}
      role={variant === "error" ? "alert" : "status"}
    >
      <Icon name={ICONS[variant]} />
      <div className={styles.body}>
        {title ? <strong className={styles.title}>{title}</strong> : null}
        <div>{children}</div>
        {action}
      </div>
    </div>
  );
}
