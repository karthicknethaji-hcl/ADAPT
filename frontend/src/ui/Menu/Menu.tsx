// A menu button with the WAI-ARIA menu pattern (spec 01 FND-05; spec 03 HOM-14, "arrow keys").
// The trigger opens it; Down, Up, Home and End move between items; Escape closes it and returns
// focus to the trigger; Tab and a click outside close it. A disabled item stays in the arrow-key
// order, announced as unavailable, and shows its reason as visible text, so nobody has to guess
// why it does nothing (spec 08 USR-01).
import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { cx } from "../cx";
import { Icon, type IconName } from "../Icon/Icon";
import styles from "./Menu.module.css";

export interface MenuItem {
  id: string;
  label: string;
  icon?: IconName;
  danger?: boolean;
  disabled?: boolean;
  /** Why a disabled item is unavailable. Shown under its label. */
  disabledReason?: string;
  onSelect?: () => void;
}

interface MenuProps {
  /** Names the menu button, for example "Actions for SWIFT PTW". */
  triggerLabel: string;
  /** What the trigger shows: an icon, or the initials in an avatar. */
  triggerContent: ReactNode;
  /** icon is a bordered square; avatar a round initials button; ghost an icon with no border, as
   * on the prototype's cards and rows. */
  triggerShape?: "icon" | "avatar" | "ghost";
  /** onDark is for a trigger that sits on the navy top bar: a white circle with navy initials. */
  triggerTone?: "default" | "onDark";
  items: MenuItem[];
  align?: "start" | "end";
  /** A narrower panel, for a short list of actions on a card or row. */
  compact?: boolean;
  /** Text above the items that is not itself an action, such as the user's name. */
  header?: ReactNode;
  /** Open on first render and kept open: it takes no focus and ignores a press outside, so the
   * catalogue can keep showing it. A screen leaves it closed. Using the trigger ends it. */
  initiallyOpen?: boolean;
}

export function Menu({
  triggerLabel,
  triggerContent,
  triggerShape = "icon",
  triggerTone = "default",
  items,
  align = "end",
  compact = false,
  header,
  initiallyOpen = false,
}: MenuProps) {
  const base = useId();
  const [open, setOpen] = useState(initiallyOpen);
  const pinned = useRef(initiallyOpen);
  const focusFirstItem = useRef(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([]);

  function focusItem(index: number) {
    itemRefs.current[(index + items.length) % items.length]?.focus();
  }

  function close(returnFocus: boolean) {
    setOpen(false);
    if (returnFocus) trigger.current?.focus();
  }

  // Move focus to the first item once the menu is on screen, when a person opened it. A menu that
  // starts open (the catalogue) must not take focus from the page on load.
  useEffect(() => {
    if (open && focusFirstItem.current) itemRefs.current[0]?.focus();
    focusFirstItem.current = false;
  }, [open]);

  // A press anywhere outside closes it.
  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (pinned.current) return;
      if (root.current && event.target instanceof Node && !root.current.contains(event.target)) {
        setOpen(false);
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [open]);

  function onTriggerKeyDown(event: KeyboardEvent) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      pinned.current = false;
      focusFirstItem.current = true;
      setOpen(true);
    }
  }

  function onMenuKeyDown(event: KeyboardEvent) {
    const current = itemRefs.current.findIndex((element) => element === document.activeElement);
    switch (event.key) {
      case "ArrowDown":
        event.preventDefault();
        focusItem(current + 1);
        break;
      case "ArrowUp":
        event.preventDefault();
        focusItem(current - 1);
        break;
      case "Home":
        event.preventDefault();
        focusItem(0);
        break;
      case "End":
        event.preventDefault();
        focusItem(items.length - 1);
        break;
      case "Escape":
        event.preventDefault();
        close(true);
        break;
      case "Tab":
        close(false);
        break;
    }
  }

  function choose(item: MenuItem) {
    if (item.disabled) return;
    close(true);
    item.onSelect?.();
  }

  return (
    <div ref={root} className={styles.root}>
      <button
        ref={trigger}
        type="button"
        aria-label={triggerLabel}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? `${base}-menu` : undefined}
        className={cx(
          styles.trigger,
          triggerShape === "avatar" && styles.avatar,
          triggerShape === "icon" && styles.icon,
          triggerShape === "ghost" && styles.ghost,
          triggerShape === "avatar" && triggerTone === "onDark" && styles.avatarOnDark,
        )}
        onClick={() => {
          pinned.current = false;
          focusFirstItem.current = !open;
          setOpen(!open);
        }}
        onKeyDown={onTriggerKeyDown}
      >
        {triggerContent}
      </button>
      {open ? (
        <div
          className={cx(
            styles.panel,
            compact && styles.compact,
            align === "end" ? styles.alignEnd : styles.alignStart,
          )}
        >
          {header ? <div className={styles.header}>{header}</div> : null}
          <div
            id={`${base}-menu`}
            role="menu"
            aria-label={triggerLabel}
            className={styles.menu}
            onKeyDown={onMenuKeyDown}
          >
            {items.map((item, index) => {
              const reasonId = `${base}-reason-${item.id}`;
              return (
                <button
                  key={item.id}
                  ref={(element) => {
                    itemRefs.current[index] = element;
                  }}
                  type="button"
                  role="menuitem"
                  tabIndex={-1}
                  aria-disabled={item.disabled ? true : undefined}
                  aria-describedby={item.disabled && item.disabledReason ? reasonId : undefined}
                  className={cx(
                    styles.item,
                    item.danger && styles.danger,
                    item.disabled && styles.disabled,
                  )}
                  onClick={() => choose(item)}
                >
                  <span className={styles.itemLabel}>
                    {item.icon ? <Icon name={item.icon} /> : null}
                    {item.label}
                  </span>
                  {item.disabled && item.disabledReason ? (
                    // Part of the description, not the name: read once, after the label.
                    <span id={reasonId} aria-hidden="true" className={styles.reason}>
                      {item.disabledReason}
                    </span>
                  ) : null}
                </button>
              );
            })}
          </div>
        </div>
      ) : null}
    </div>
  );
}
