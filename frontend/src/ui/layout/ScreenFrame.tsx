import { useEffect, useRef, useState, type ReactNode } from "react";
import { cx } from "../cx";
import styles from "./ScreenFrame.module.css";

interface ScreenFrameProps {
  /** Fixed at the top of the screen, for example the phase header. It never scrolls. */
  header?: ReactNode;
  /** Fixed at the bottom of the screen, for example a Dock. It never scrolls. */
  dock?: ReactNode;
  /** Put the body's content in the middle of the area, both ways (the generation card). */
  centerBody?: boolean;
  /** The body's content takes the height of the area, at least `--size-fill-min`, and the block
   * inside it that grows (the Process Map's card) scrolls inside itself. Below that height the body
   * scrolls as a whole. */
  fill?: boolean;
  /** The body: the only part of the screen that scrolls. */
  children: ReactNode;
}

/** What a keyboard can land on: a control that is not disabled and not taken out of the order. */
const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * A screen that fills the height of the main column in three parts: a header at the top, a body
 * that scrolls, and a dock at the bottom (the prototype's phase header, scrolling area and dock).
 * The body has the prototype's room around it, 16 px above and below and 24 px at the sides, and
 * the same widest line of content as a Page. Home and the other pages do not use it: they scroll
 * as a whole, as before.
 *
 * Keyboard (M9, FND-17): a part that scrolls must be reachable by keyboard. When the body scrolls and
 * holds nothing a keyboard can focus (a screen of text), the body itself becomes one tab stop, so the
 * arrow and page keys scroll it. When it holds a control, it does not, so there is no extra stop.
 */
export function ScreenFrame({
  header,
  dock,
  centerBody = false,
  fill = false,
  children,
}: ScreenFrameProps) {
  const body = useRef<HTMLDivElement>(null);
  const [scrollOnly, setScrollOnly] = useState(false);
  useEffect(() => {
    const node = body.current;
    if (!node) return;
    const measure = () => {
      const scrolls = node.scrollHeight > node.clientHeight + 1;
      setScrollOnly(scrolls && node.querySelector(FOCUSABLE) === null);
    };
    measure();
    // Set up once: the sizes are watched, and so is what the body holds, so a screen that loads
    // its content later is measured again. (Depending on `children` rebuilt the observers on every
    // render.)
    const resizes = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(measure);
    resizes?.observe(node);
    if (node.firstElementChild) resizes?.observe(node.firstElementChild);
    const changes = typeof MutationObserver === "undefined" ? null : new MutationObserver(measure);
    changes?.observe(node, { childList: true, subtree: true });
    return () => {
      resizes?.disconnect();
      changes?.disconnect();
    };
  }, []);
  return (
    <div className={styles.frame}>
      {header ? <div className={styles.header}>{header}</div> : null}
      <div className={styles.body} ref={body} tabIndex={scrollOnly ? 0 : undefined}>
        <div className={cx(styles.content, centerBody && styles.centered, fill && styles.fill)}>
          {children}
        </div>
      </div>
      {dock ? <div className={styles.dock}>{dock}</div> : null}
    </div>
  );
}
