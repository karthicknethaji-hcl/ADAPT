// The account card (UIR-09): the single local user at the foot of the left rail. A light grey rounded
// card with the initials in a purple circle, the name in bold, the role muted and a chevron, as one
// button. It is the trigger of the account menu, so it takes the props the menu hands a trigger. With
// `collapsed` it is the circle alone, centred, with no card behind it, and the button is named by the
// user's name (or the label the caller gives). Expanded, the button is named by what it shows: the
// initials, the name and the role, so the accessible name holds every visible word (WCAG 2.5.3).
import type { ButtonHTMLAttributes, ReactNode, Ref } from "react";
import { cx } from "../cx";
import { Icon } from "../Icon/Icon";
import styles from "./AccountCard.module.css";

interface AccountCardProps extends Omit<
  ButtonHTMLAttributes<HTMLButtonElement>,
  "className" | "style" | "children"
> {
  /** What the circle shows: the initials, or a user icon while there is no user. */
  initials: ReactNode;
  name: string;
  /** The role line under the name, or its "Not recorded". Nothing for a user that is not loaded. */
  roleLine?: ReactNode;
  collapsed?: boolean;
  ref?: Ref<HTMLButtonElement>;
}

export function AccountCard({
  initials,
  name,
  roleLine,
  collapsed = false,
  type = "button",
  ...rest
}: AccountCardProps) {
  return (
    <button
      type={type}
      aria-label={collapsed ? name : undefined}
      className={cx(styles.card, collapsed && styles.collapsed)}
      {...rest}
    >
      <span className={styles.avatar} aria-hidden={collapsed ? true : undefined}>
        {initials}
      </span>
      {/* The spaces are for the accessible name: the words of the three parts must not run together. */}
      {collapsed ? null : (
        <>
          {" "}
          <span className={styles.who}>
            <span className={styles.name}>{name}</span>
            {roleLine ? (
              <>
                {" "}
                <span className={styles.role}>{roleLine}</span>
              </>
            ) : null}
          </span>
          <Icon name="chevron-up" />
        </>
      )}
    </button>
  );
}
