// The account menu (spec 01 FND-01; spec 08 USR-01, USR-02). It shows the single local user and
// three items, Profile, Preferences and Sign Out. All three are disabled and each says "Not
// available in this version". There is no Sign Out screen and no other account control.
import { Button, Icon, Menu, Text, Value, type MenuItem } from "../ui";
import type { ActorState } from "./useActor";

export const NOT_AVAILABLE = "Not available in this version";

const ITEMS: MenuItem[] = ["Profile", "Preferences", "Sign Out"].map((label) => ({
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
  /** onDark when the avatar sits on the navy top bar. */
  tone?: "default" | "onDark";
}

export function UserMenu({ actor, onRetry, initiallyOpen, tone = "default" }: UserMenuProps) {
  const ready = actor.status === "ready";
  return (
    <Menu
      // The name holds the initials the button shows, as plain words (WCAG 2.5.3 Label in Name; axe
      // reads "(LU)" in brackets as a different word from the visible "LU").
      triggerLabel={
        ready ? `Account menu for ${actor.actor.name} ${actor.actor.initials}` : "Account menu"
      }
      triggerShape="avatar"
      triggerTone={tone}
      initiallyOpen={initiallyOpen}
      triggerContent={ready ? actor.actor.initials : <Icon name="user" />}
      items={ITEMS}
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
