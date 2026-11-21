import { Icon } from "../Icon/Icon";
import { Menu, type MenuItem } from "../Menu/Menu";

interface KebabMenuProps {
  /** Names the button, for example "Actions for SWIFT PTW". */
  label: string;
  items: MenuItem[];
}

/** The three-dot actions menu of a card or a row, as the prototype draws it: dots with no border. */
export function KebabMenu({ label, items }: KebabMenuProps) {
  return (
    <Menu
      triggerLabel={label}
      triggerContent={<Icon name="kebab" />}
      triggerShape="ghost"
      compact
      items={items}
    />
  );
}
