// The account menu (spec 01 FND-01; spec 08 USR-01, USR-02). It shows the single local user and
// three items, Profile, Preferences and Sign Out. All three are disabled and each says "Not
// available in this version". There is no Sign Out screen and no other account control.
import { Icon, Menu, Text, type MenuItem } from "../ui";
import { Value } from "../ui";
import type { ActorState } from "./useActor";

export const NOT_AVAILABLE = "Not available in this version";

const ITEMS: MenuItem[] = ["Profile", "Preferences", "Sign Out"].map((label) => ({
  id: label.toLowerCase().replace(" ", "-"),
  label,
  disabled: true,
  disabledReason: NOT_AVAILABLE,
}));

export function UserMenu({ actor }: { actor: ActorState }) {
  const ready = actor.status === "ready";
  return (
    <Menu
      triggerLabel={ready ? `Account menu for ${actor.actor.name}` : "Account menu"}
      triggerShape="avatar"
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
        </>
      }
    />
  );
}
