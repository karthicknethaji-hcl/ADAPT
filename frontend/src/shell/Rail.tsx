// The left rail (spec 01 FND-02). Home always; with an initiative open it also shows the initiative
// name, Overview, the five phases and Deliverables, in that order. It collapses to a mini rail that
// keeps the same items in the same order, each still named for a screen reader.
import { NavLink } from "react-router";
import { Button, cx, Icon, Text, type IconName } from "../ui";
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
  /** The navigation landmark name. Previews give each a different one. */
  label?: string;
  /** For the catalogue only: treat this path as the current page. The app lets the router decide. */
  previewActivePath?: string;
}

interface RailItem {
  label: string;
  icon: IconName;
  to: string;
  end?: boolean;
}

/** The order in FND-02 and story S-F1: Overview, the five phases, Deliverables. */
export function initiativeItems(id: string): RailItem[] {
  const base = `/initiatives/${encodeURIComponent(id)}`;
  return [
    { label: "Overview", icon: "overview", to: `${base}/overview` },
    { label: "Frame", icon: "frame", to: `${base}/frame` },
    { label: "Discover", icon: "discover", to: `${base}/discover` },
    { label: "Design and Validate", icon: "design", to: `${base}/design` },
    { label: "Decide", icon: "decide", to: `${base}/decide` },
    { label: "Deliver", icon: "deliver", to: `${base}/deliver` },
    { label: "Deliverables", icon: "deliverables", to: `${base}/deliverables` },
  ];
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

export function Rail({
  initiative,
  collapsed,
  onToggle,
  label = "Main",
  previewActivePath,
}: RailProps) {
  const home: RailItem = { label: "Home", icon: "home", to: "/", end: true };
  return (
    <nav aria-label={label} className={cx(styles.rail, collapsed && styles.collapsed)}>
      {onToggle ? (
        <div className={styles.head}>
          {collapsed ? null : (
            <Text as="span" small>
              <strong>Navigation</strong>
            </Text>
          )}
          {/* Icon only, as in the prototype. The words are the accessible name and the tooltip.
              They say what pressing does, so there is no aria-expanded as well: a screen reader
              would read "Expand navigation, expanded". */}
          <Button
            variant="secondary"
            icon={collapsed ? "expand" : "collapse"}
            iconOnly
            onClick={onToggle}
          >
            {collapsed ? "Expand navigation" : "Collapse navigation"}
          </Button>
        </div>
      ) : null}
      <ul className={styles.list}>
        <li>
          <RailLink item={home} collapsed={collapsed} previewActivePath={previewActivePath} />
        </li>
        {initiative ? (
          <>
            <li className={styles.initiative}>
              <Text as="span" small tone="muted">
                <span className={collapsed ? "visually-hidden" : undefined}>
                  Initiative: {initiative.name}
                </span>
              </Text>
            </li>
            {initiativeItems(initiative.id).map((item) => (
              <li key={item.to}>
                <RailLink item={item} collapsed={collapsed} previewActivePath={previewActivePath} />
              </li>
            ))}
          </>
        ) : null}
      </ul>
    </nav>
  );
}
