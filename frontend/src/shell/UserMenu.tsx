// The account menu (spec 01 FND-01; spec 08 USR-01, USR-02; UIR-09 to UIR-12). It is a card at the foot
// of the left rail: the single local user's initials, name and role, and a chevron. Pressing it opens
// a menu above it with Profile, Settings and Sign Out. All three are disabled and each says "Not
// available in this version". There is no Sign Out screen and no other account control. When the rail
// is collapsed the card is the initials circle alone, and the menu opens beside it.
import { AccountCard, Button, Icon, Menu, Text, Value, type MenuItem } from "../ui";
import type { ActorState } from "./useActor";

export const NOT_AVAILABLE = "Not available in this version";

const ITEMS: MenuItem[] = ["Profile", "Settings", "Sign Out"].map((label) => ({
  id: label.toLowerCase().replace(" ", "-"),
  label,
  disabled: true,
  disabledReason: NOT_AVAILABLE,
}));

interface UserMenuProps {
  actor: ActorState;
  /** Shown as a Retry button when the user could not be loaded. */
  onRetry?: () => void;
  /** For the catalogue: show the menu open. A screen leaves it closed. */
  initiallyOpen?: boolean;
  /** The rail is collapsed: the initials circle alone, and the menu opens beside it. */
  collapsed?: boolean;
}

export function UserMenu({ actor, onRetry, initiallyOpen, collapsed = false }: UserMenuProps) {
  const ready = actor.status === "ready";
  // Collapsed, the circle shows only the initials, so the name holds them as plain words (WCAG 2.5.3
  // Label in Name; axe reads "(KN)" in brackets as a different word from the visible "KN"). Expanded,
  // the card is named by what it shows (initials, name, role), so no label is given.
  const label = ready
    ? `Account menu for ${actor.actor.name} ${actor.actor.initials}`
    : "Account menu";
  return (
    <Menu
      triggerLabel={label}
      fill
      align="start"
      side={collapsed ? "beside" : "below"}
      initiallyOpen={initiallyOpen}
      items={ITEMS}
      renderTrigger={(trigger) => (
        <AccountCard
          aria-label={collapsed || !ready ? label : undefined}
          title={collapsed ? label : undefined}
          collapsed={collapsed}
          initials={ready ? actor.actor.initials : <Icon name="user" />}
          name={ready ? actor.actor.name : actor.status === "loading" ? "Loading…" : "Account"}
          roleLine={ready ? <Value value={actor.actor.role} /> : undefined}
          {...trigger}
        />
      )}
      header={
        <>
          <Text as="div">
            <strong>
              <Value value={ready ? actor.actor.name : null} />
            </strong>
          </Text>
          <Text small tone="muted">
            {actor.status === "error"
              ? actor.message
              : "Working on this computer. There is no sign-in."}
          </Text>
          {actor.status === "error" && onRetry ? (
            <Button variant="secondary" onClick={onRetry}>
              Retry
            </Button>
          ) : null}
        </>
      }
    />
  );
}
