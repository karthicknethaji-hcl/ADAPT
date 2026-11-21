import type { KeyboardEvent, ReactNode, Ref } from "react";

/** What the menu hands a trigger it did not draw itself (see renderTrigger): spread all of it onto
 * one button, and the menu's keyboard and focus behaviour work as they do for its own trigger. */
export interface MenuTriggerRenderProps {
  ref: Ref<HTMLButtonElement>;
  "aria-haspopup": "menu";
  "aria-expanded": boolean;
  "aria-controls": string | undefined;
  onClick: () => void;
  onKeyDown: (event: KeyboardEvent) => void;
}

/**
 * Draws the trigger a caller supplied to Menu. It exists so the menu hands its props over as the
 * props of an element, as it does for its own button, and not as the argument of a plain function
 * call made while the menu renders.
 */
export function TriggerSlot({
  render,
  ...props
}: MenuTriggerRenderProps & { render: (props: MenuTriggerRenderProps) => ReactNode }) {
  return render(props);
}
