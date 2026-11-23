// A menu button with the WAI-ARIA menu pattern (spec 01 FND-05; spec 03 HOM-14, "arrow keys").
// The trigger opens it; Down, Up, Home and End move between items; Escape closes it and returns
// focus to the trigger; Tab and a click outside close it. A disabled item stays in the arrow-key
// order, announced as unavailable, and shows its reason as visible text, so nobody has to guess
// why it does nothing (spec 08 USR-01).
import {
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { cx } from "../cx";
import { Icon, type IconName } from "../Icon/Icon";
import { Floating } from "../layout/Floating";
import styles from "./Menu.module.css";
import { placeBeside, placeMenu, type Placement } from "./placement";
import { TriggerSlot, type MenuTriggerRenderProps } from "./TriggerSlot";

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

export type { MenuTriggerRenderProps } from "./TriggerSlot";

/** The menu draws its own button, or the caller draws one with renderTrigger. Not both. */
type MenuTriggerProps =
  | {
      /** What the trigger shows: an icon, or the initials in an avatar. */
      triggerContent: ReactNode;
      /** icon is a bordered square; avatar a round initials button; ghost an icon with no border,
       * as on the prototype's cards and rows. */
      triggerShape?: "icon" | "avatar" | "ghost";
      /** onDark is for a trigger that sits on the navy top bar: a white circle with navy initials. */
      triggerTone?: "default" | "onDark";
      renderTrigger?: undefined;
    }
  | {
      /** Draws the trigger, for a button the library already has (the Download button). Spread the
       * props it is given onto one button. */
      renderTrigger: (props: MenuTriggerRenderProps) => ReactNode;
      triggerContent?: undefined;
      triggerShape?: undefined;
      triggerTone?: undefined;
    };

type MenuProps = MenuTriggerProps & {
  /** Names the menu button, for example "Actions for SWIFT PTW". With renderTrigger the button
   * has its own words, and this names the menu (unless there is a heading). */
  triggerLabel: string;
  items: MenuItem[];
  align?: "start" | "end";
  /** below (the default): under the button, or above when there is no room. beside: to the right
   * of it, for a button at the foot of a narrow rail. */
  side?: "below" | "beside";
  /** The menu's own box takes the full width of its place, for a trigger that is a wide card. */
  fill?: boolean;
  /** A narrower panel, for a short list of actions on a card or row. */
  compact?: boolean;
  /** Text above the items that is not itself an action, such as the user's name. */
  header?: ReactNode;
  /** A title line above the items, drawn as the prototype's small line ("Capability Map, Version
   * 0.1"). It is not an item, and it is the menu's accessible name. */
  heading?: string;
  /** Open on first render and kept open: it takes no focus and ignores a press outside, so the
   * catalogue can keep showing it. A screen leaves it closed. Using the trigger ends it. */
  initiallyOpen?: boolean;
};

export function Menu({
  triggerLabel,
  triggerContent,
  triggerShape = "icon",
  triggerTone = "default",
  renderTrigger,
  items,
  align = "end",
  side = "below",
  fill = false,
  compact = false,
  header,
  heading,
  initiallyOpen = false,
}: MenuProps) {
  const base = useId();
  const [open, setOpen] = useState(initiallyOpen);
  const pinned = useRef(initiallyOpen);
  const focusFirstItem = useRef(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement | null>(null);
  // A trigger the caller draws takes this as its ref, so the menu can measure it and return focus.
  const setTrigger = useCallback((element: HTMLButtonElement | null) => {
    trigger.current = element;
  }, []);
  const panel = useRef<HTMLDivElement>(null);
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const [placement, setPlacement] = useState<Placement>({ top: 0, left: 0 });

  // The panel is drawn on the page layer, so a table or a card that scrolls or clips cannot cut it.
  // Its place is measured from the button, and again when the window or any scroller moves.
  const place = useCallback(() => {
    const anchor = trigger.current?.getBoundingClientRect();
    const box = panel.current?.getBoundingClientRect();
    if (!anchor || !box) return;
    const size = { width: box.width, height: box.height };
    const viewport = { width: window.innerWidth, height: window.innerHeight };
    const gap = tokenPixels("--space-1");
    const edge = tokenPixels("--space-2");
    setPlacement(
      side === "beside"
        ? placeBeside(anchor, size, viewport, gap, edge)
        : placeMenu(anchor, size, viewport, align, gap, edge),
    );
  }, [align, side]);

  useLayoutEffect(() => {
    if (open) place();
  }, [open, place, items.length, header, heading]);

  useEffect(() => {
    if (!open) return;
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [open, place]);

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
      if (!(event.target instanceof Node)) return;
      // The panel is not inside the root in the page, so a press on it must count as inside.
      if (root.current?.contains(event.target) || panel.current?.contains(event.target)) return;
      setOpen(false);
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

  function onTriggerClick() {
    pinned.current = false;
    focusFirstItem.current = !open;
    setOpen(!open);
  }

  const headingId = `${base}-heading`;

  return (
    <div ref={root} className={cx(styles.root, fill && styles.fill)}>
      {renderTrigger ? (
        <TriggerSlot
          render={renderTrigger}
          ref={setTrigger}
          aria-haspopup="menu"
          aria-expanded={open}
          aria-controls={open ? `${base}-menu` : undefined}
          onClick={onTriggerClick}
          onKeyDown={onTriggerKeyDown}
        />
      ) : (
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
          onClick={onTriggerClick}
          onKeyDown={onTriggerKeyDown}
        >
          {triggerContent}
        </button>
      )}
      {open ? (
        <Floating
          ref={panel}
          top={placement.top}
          left={placement.left}
          className={cx(styles.panel, compact && styles.compact)}
        >
          {header ? <div className={styles.header}>{header}</div> : null}
          {heading ? (
            <div id={headingId} className={styles.heading}>
              {heading}
            </div>
          ) : null}
          <div
            id={`${base}-menu`}
            role="menu"
            aria-label={heading ? undefined : triggerLabel}
            aria-labelledby={heading ? headingId : undefined}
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
        </Floating>
      ) : null}
    </div>
  );
}

/** A spacing token's size in pixels, read from the page's own styles, so the code holds no sizes. */
function tokenPixels(name: string): number {
  const value = Number.parseFloat(
    getComputedStyle(document.documentElement).getPropertyValue(name),
  );
  return Number.isFinite(value) ? value : 0;
}
