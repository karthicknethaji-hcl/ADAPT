// Keep keyboard focus inside a dialog while it is open, and give it back afterwards (spec 01
// FND-17; frontend rules: "dialogs trap and restore focus").
import { useEffect, type RefObject } from "react";

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * While `active`, Tab and Shift+Tab cycle inside `container`. Focus starts on `initialFocus` (or
 * the first focusable element) and returns to whatever had it before when the dialog closes.
 */
export function useFocusTrap(
  container: RefObject<HTMLElement | null>,
  active: boolean,
  initialFocus?: RefObject<HTMLElement | null>,
): void {
  useEffect(() => {
    const root = container.current;
    if (!active || !root) return;
    const before = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const focusables = () => Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE));
    (initialFocus?.current ?? focusables()[0] ?? root).focus();

    function onKeyDown(event: KeyboardEvent) {
      if (event.key !== "Tab") return;
      const items = focusables();
      const first = items[0];
      const last = items[items.length - 1];
      if (!first || !last) {
        event.preventDefault();
        return;
      }
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      } else if (!root?.contains(document.activeElement)) {
        event.preventDefault();
        first.focus();
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      // The control that opened the dialog may be gone (a card that was just deleted). Focus then
      // goes to the page content, never to <body>, where a keyboard user would start again.
      if (before?.isConnected) before.focus();
      else focusPageContent();
    };
  }, [active, container, initialFocus]);
}

function focusPageContent(): void {
  const main = document.querySelector<HTMLElement>("main");
  if (!main) return;
  if (!main.hasAttribute("tabindex")) main.setAttribute("tabindex", "-1");
  main.focus();
}

/**
 * While `active`, everything on the page outside `container` is inert: not focusable, not clickable
 * and hidden from a screen reader's virtual cursor, which `aria-modal` alone does not guarantee.
 * Declare it before useFocusTrap, so it is lifted first when the dialog closes and focus can return.
 */
export function useInertOutside(container: RefObject<HTMLElement | null>, active: boolean): void {
  useEffect(() => {
    const root = container.current;
    if (!active || !root) return;
    const made: Element[] = [];
    for (const child of Array.from(document.body.children)) {
      if (child.contains(root) || child.hasAttribute("inert")) continue;
      child.setAttribute("inert", "");
      made.push(child);
    }
    return () => {
      for (const child of made) child.removeAttribute("inert");
    };
  }, [active, container]);
}
