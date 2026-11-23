// A button that opens a floating panel of read-only explanation (UIR-14: the RACI key). It is a
// disclosure, not a menu: the panel holds words and symbols, no actions. The button announces whether
// the panel is open (aria-expanded) and what it opens (aria-haspopup, aria-controls). Opening moves
// focus into the panel; Escape, a press outside, the Close button and a Tab past the end of the panel
// close it, and focus goes back to the button. The panel is drawn on the page layer, so a table or a card that scrolls cannot
// clip it, and it goes under the button or above it when there is no room (the same placement as a
// menu).
import {
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { Button } from "../Button/Button";
import type { IconName } from "../Icon/Icon";
import { Heading } from "../Heading/Heading";
import { Floating } from "../layout/Floating";
import { placeMenu, type Placement } from "../Menu/placement";
import styles from "./Popover.module.css";

interface PopoverProps {
  /** The words on the button, for example "Key". */
  label: string;
  icon?: IconName;
  /** The panel's heading, and its accessible name. */
  title: string;
  align?: "start" | "end";
  /** Open on first render and kept open: it takes no focus and ignores a press outside, so the
   * catalogue can keep showing it. A screen leaves it closed. Using the button ends it. */
  initiallyOpen?: boolean;
  children: ReactNode;
}

export function Popover({
  label,
  icon,
  title,
  align = "end",
  initiallyOpen = false,
  children,
}: PopoverProps) {
  const base = useId();
  const [open, setOpen] = useState(initiallyOpen);
  const pinned = useRef(initiallyOpen);
  const focusPanel = useRef(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const dialog = useRef<HTMLDivElement>(null);
  const [placement, setPlacement] = useState<Placement>({ top: 0, left: 0 });

  const place = useCallback(() => {
    const anchor = trigger.current?.getBoundingClientRect();
    const size = box.current?.getBoundingClientRect();
    if (!anchor || !size) return;
    setPlacement(
      placeMenu(
        anchor,
        { width: size.width, height: size.height },
        { width: window.innerWidth, height: window.innerHeight },
        align,
        tokenPixels("--space-1"),
        tokenPixels("--space-2"),
      ),
    );
  }, [align]);

  useLayoutEffect(() => {
    if (open) place();
  }, [open, place]);

  useEffect(() => {
    if (!open) return;
    window.addEventListener("resize", place);
    window.addEventListener("scroll", place, true);
    return () => {
      window.removeEventListener("resize", place);
      window.removeEventListener("scroll", place, true);
    };
  }, [open, place]);

  // Focus goes into the panel when a person opened it, once it is on screen.
  useEffect(() => {
    if (open && focusPanel.current) dialog.current?.focus();
    focusPanel.current = false;
  }, [open]);

  function close(returnFocus: boolean) {
    setOpen(false);
    if (returnFocus) trigger.current?.focus();
  }

  // A press anywhere outside closes it; Escape closes it from anywhere while it is open.
  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (pinned.current) return;
      if (!(event.target instanceof Node)) return;
      if (root.current?.contains(event.target) || box.current?.contains(event.target)) return;
      setOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (pinned.current || event.key !== "Escape") return;
      event.preventDefault();
      close(true);
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  function toggle() {
    pinned.current = false;
    focusPanel.current = !open;
    setOpen(!open);
  }

  const panelId = `${base}-panel`;
  return (
    <div ref={root} className={styles.root}>
      <Button
        ref={trigger}
        variant="secondary"
        icon={icon}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        onClick={toggle}
      >
        {label}
      </Button>
      {open ? (
        <Floating ref={box} top={placement.top} left={placement.left} className={styles.panel}>
          <div
            ref={dialog}
            id={panelId}
            role="dialog"
            aria-label={title}
            tabIndex={-1}
            className={styles.dialog}
            onKeyDown={(event) => {
              if (event.key !== "Tab" || pinned.current) return;
              // Tab walks the panel (its Close button). Past the last control, or back from the panel
              // itself, it leaves: the panel closes and the walk goes on from the button.
              const onPanel = event.target === dialog.current;
              if (event.shiftKey ? onPanel : !onPanel) close(true);
            }}
          >
            <div className={styles.head}>
              <Heading level={3} small>
                {title}
              </Heading>
              <Button variant="tertiary" icon="close" iconOnly onClick={() => close(true)}>
                Close
              </Button>
            </div>
            {children}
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
