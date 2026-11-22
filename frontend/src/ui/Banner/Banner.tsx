import type { ReactNode } from "react";
import { cx } from "../cx";
import { Icon, type IconName } from "../Icon/Icon";
import styles from "./Banner.module.css";

export type BannerVariant = "info" | "warning" | "error" | "success" | "upcoming";

/** default is the icon of the variant; none draws no icon; check is a teal tick. */
type BannerIcon = "default" | "none" | "check";

const ICONS: Record<BannerVariant, IconName> = {
  info: "info",
  warning: "warning",
  error: "error",
  success: "success",
  upcoming: "info",
};

type BannerProps = {
  variant: BannerVariant;
  /** What the reader can do about it, such as a Retry button (spec 01 section 5.4, Error). */
  action?: ReactNode;
  /** A banner with a lead has no icon unless it asks for one. Without a lead it keeps its icon. */
  icon?: BannerIcon;
  /** Adds a close button at the right that calls this: for a note a person reads once and then
   * wants the room back. Nothing is lost by it: the banner is only a message in the page. */
  onDismiss?: () => void;
  children: ReactNode;
} & (
  | {
      /** A title on a line of its own, above the message. */
      title?: string;
      lead?: undefined;
    }
  | {
      /** A bold run-in first words, followed by the message in the same paragraph (the prototype's
       * notes). A lead and a title are not used together. */
      lead: string;
      title?: undefined;
    }
);

/** A message in the page. An error is announced at once; the rest wait their turn. */
export function Banner({ variant, title, lead, icon, action, onDismiss, children }: BannerProps) {
  const hasLead = lead !== undefined;
  const shown: BannerIcon = icon ?? (hasLead ? "none" : "default");
  return (
    <div
      className={cx(
        styles.banner,
        styles[variant],
        hasLead && styles.runIn,
        onDismiss && styles.dismissible,
      )}
      role={variant === "error" ? "alert" : "status"}
    >
      {shown === "default" ? <Icon name={ICONS[variant]} /> : null}
      {shown === "check" ? (
        <span className={styles.check}>
          <Icon name="check" />
        </span>
      ) : null}
      <div className={styles.body}>
        {title ? <strong className={styles.title}>{title}</strong> : null}
        <div>
          {hasLead ? (
            <>
              <strong className={styles.title}>{lead}</strong> {children}
            </>
          ) : (
            children
          )}
        </div>
        {action ? <div className={styles.action}>{action}</div> : null}
      </div>
      {onDismiss ? (
        <button type="button" className={styles.dismiss} onClick={onDismiss}>
          <Icon name="close" />
          <span className="visually-hidden">Dismiss</span>
        </button>
      ) : null}
    </div>
  );
}
