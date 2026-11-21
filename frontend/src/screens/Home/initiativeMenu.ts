// The actions menu of an initiative (HOM-07, HOM-12). On the reference initiative, Rename and Delete
// stay in the menu and in the arrow-key order, disabled, and say why in words.
import type { HomeEntry } from "../../api/client";
import type { MenuItem } from "../../ui";

export const PROTECTED_REASON = "The reference initiative cannot be renamed or deleted.";

export function initiativeMenuItems(
  entry: HomeEntry,
  actions: { onRename: () => void; onDelete: () => void },
): MenuItem[] {
  const reason = entry.protected ? { disabled: true, disabledReason: PROTECTED_REASON } : {};
  return [
    { id: "rename", label: "Rename", icon: "edit", onSelect: actions.onRename, ...reason },
    {
      id: "delete",
      label: "Delete",
      icon: "delete",
      danger: true,
      onSelect: actions.onDelete,
      ...reason,
    },
  ];
}
