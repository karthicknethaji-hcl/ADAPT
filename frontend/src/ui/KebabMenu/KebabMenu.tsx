import { Icon } from "../Icon/Icon";
import { Menu, type MenuItem } from "../Menu/Menu";

interface KebabMenuProps {
  /** Names the button, for example "Actions for SWIFT PTW". */
  label: string;
  items: MenuItem[];
  /** Open and kept open, for the catalogue. A screen leaves it closed. */
  initiallyOpen?: boolean;
}

/** The three-dot actions menu of a card or a row, as the prototype draws it: dots with no border. */
export function KebabMenu({ label, items, initiallyOpen }: KebabMenuProps) {
  return (
    <Menu
      triggerLabel={label}
      triggerContent={<Icon name="kebab" />}
      triggerShape="ghost"
      compact
      items={items}
      initiallyOpen={initiallyOpen}
    />
  );
}
