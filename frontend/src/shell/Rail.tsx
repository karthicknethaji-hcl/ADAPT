// The left rail (spec 01 FND-02, changed by UIR-06 to UIR-12). Its top row holds Home and the collapse
// toggle, with a divider under it. With an initiative open it then shows Overview and the five phases,
// a second divider, and Deliverables, in that order. The user card sits at the foot. It collapses to a
// mini rail that keeps the same items in the same order, each still named for a screen reader, with
// the toggle stacked above Home. The initiative's name is not drawn: it is in the breadcrumb, and in
// the name of this navigation landmark, so a screen reader still says which initiative it is in.
import type { ReactNode } from "react";
import { NavLink } from "react-router";
import { Button, cx, Icon, type IconName } from "../ui";
import styles from "./Rail.module.css";

export interface RailInitiative {
  id: string;
  name: string;
}

interface RailProps {
  initiative: RailInitiative | null;
  collapsed: boolean;
  /** Without it the rail has no toggle (a narrow screen keeps it collapsed). */
  onToggle?: () => void;
  /** The navigation landmark name. Previews give each a different one. With an initiative open its
   * name follows, for example "Main, Permit-to-work discovery". */
  label?: string;
  /** For the catalogue only: treat this path as the current page. The app lets the router decide. */
  previewActivePath?: string;
  /** The user card at the foot of the rail. */
  account?: ReactNode;
}

interface RailItem {
  label: string;
  icon: IconName;
  to: string;
  end?: boolean;
}

/** The order in FND-02 and story S-F1: Overview, then the five phases (the first group). */
export function phaseItems(id: string): RailItem[] {
  const base = `/initiatives/${encodeURIComponent(id)}`;
  return [
    { label: "Overview", icon: "overview", to: `${base}/overview` },
    { label: "Frame", icon: "frame", to: `${base}/frame` },
    { label: "Discover", icon: "discover", to: `${base}/discover` },
    { label: "Design and Validate", icon: "design", to: `${base}/design` },
    { label: "Decide", icon: "decide", to: `${base}/decide` },
    { label: "Deliver", icon: "deliver", to: `${base}/deliver` },
  ];
}

/** Deliverables stands apart, after a divider (the second group). */
export function deliverablesItem(id: string): RailItem {
  return {
    label: "Deliverables",
    icon: "deliverables",
    to: `/initiatives/${encodeURIComponent(id)}/deliverables`,
  };
}

function RailLink({
  item,
  collapsed,
  previewActivePath,
}: {
  item: RailItem;
  collapsed: boolean;
  previewActivePath?: string;
}) {
  return (
    <NavLink
      to={item.to}
      end={item.end}
      title={collapsed ? item.label : undefined}
      className={({ isActive }) =>
        cx(
          styles.link,
          (previewActivePath === undefined ? isActive : item.to === previewActivePath) &&
            styles.active,
        )
      }
    >
      <Icon name={item.icon} />
      <span className={collapsed ? "visually-hidden" : undefined}>{item.label}</span>
    </NavLink>
  );
}

function RailGroup({
  items,
  collapsed,
  previewActivePath,
}: {
  items: RailItem[];
  collapsed: boolean;
  previewActivePath?: string;
}) {
  return (
    <ul className={styles.list}>
      {items.map((item) => (
        <li key={item.to}>
          <RailLink item={item} collapsed={collapsed} previewActivePath={previewActivePath} />
        </li>
      ))}
    </ul>
  );
}

export function Rail({
  initiative,
  collapsed,
  onToggle,
  label = "Main",
  previewActivePath,
  account,
}: RailProps) {
  const home: RailItem = { label: "Home", icon: "home", to: "/", end: true };
  // Icon only, as in the prototype. The words are the accessible name and the tooltip. They say what
  // pressing does, so there is no aria-expanded as well: a screen reader would read "Expand
  // navigation, expanded".
  const toggle = onToggle ? (
    <Button
      variant="secondary"
      icon={collapsed ? "expand" : "collapse"}
      iconOnly
      onClick={onToggle}
    >
      {collapsed ? "Expand navigation" : "Collapse navigation"}
    </Button>
  ) : null;
  const homeLink = (
    <div className={styles.home}>
      <RailLink item={home} collapsed={collapsed} previewActivePath={previewActivePath} />
    </div>
  );
  return (
    <nav
      aria-label={initiative ? `${label}, ${initiative.name}` : label}
      className={cx(styles.rail, collapsed && styles.collapsed)}
    >
      {/* Expanded: Home, then the toggle at the right. Collapsed: the toggle above Home. The order in
          the page follows what is seen. */}
      <div className={styles.head}>
        {collapsed ? (
          <>
            {toggle}
            {homeLink}
          </>
        ) : (
          <>
            {homeLink}
            {toggle}
          </>
        )}
      </div>
      <hr className={styles.divider} />
      {initiative ? (
        <>
          <RailGroup
            items={phaseItems(initiative.id)}
            collapsed={collapsed}
            previewActivePath={previewActivePath}
          />
          <hr className={styles.divider} />
          <RailGroup
            items={[deliverablesItem(initiative.id)]}
            collapsed={collapsed}
            previewActivePath={previewActivePath}
          />
        </>
      ) : null}
      {account ? <div className={styles.account}>{account}</div> : null}
    </nav>
  );
}
