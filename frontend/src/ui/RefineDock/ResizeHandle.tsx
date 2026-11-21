import { useRef, type KeyboardEvent, type PointerEvent, type RefObject } from "react";
import styles from "./ResizeHandle.module.css";

const STEP = 40;
const PAGE = 120;
// The least a conversation may be, and what the rest of the screen keeps at the most (the token
// --size-chat-keep is read from the page; this is for a page without the stylesheet).
const LEAST = 96;
const FALLBACK_KEEP = 380;
const FALLBACK_USUAL = 210;

interface ResizeHandleProps {
  /** The chosen height, or null for the usual one. */
  height: number | null;
  onHeight: (height: number | null) => void;
  /** The scrolling list the handle sizes: the tokens are read through it. */
  target: RefObject<HTMLElement | null>;
}

/**
 * The separator between the map and the conversation, with a grip in the middle, as in an editor or
 * a mail client: drag it up for more room, down for less. It is a focusable separator (the window
 * splitter pattern): the up and down arrow keys move it, Home and End go to the least and the most,
 * and a double press goes back to the usual height. Its hit area is 44 px high, the row plus 10 px
 * each side, though it takes 24 px of the layout. It sets how tall the message list may grow before
 * it scrolls, so the room goes to the messages.
 */
export function ResizeHandle({ height, onHeight, target }: ResizeHandleProps) {
  const drag = useRef<{ startY: number; startHeight: number } | null>(null);

  const limits = () => {
    const element = target.current;
    const keep = element
      ? parseFloat(getComputedStyle(element).getPropertyValue("--size-chat-keep"))
      : Number.NaN;
    // The usual height is read from the token, not from the element's own max-height, which holds
    // the height the person chose until the page is drawn again.
    const declared = element
      ? parseFloat(getComputedStyle(element).getPropertyValue("--size-chat-log"))
      : Number.NaN;
    const most = Math.max(
      LEAST,
      window.innerHeight - (Number.isFinite(keep) ? keep : FALLBACK_KEEP),
    );
    return {
      usual: Math.min(Number.isFinite(declared) ? declared : FALLBACK_USUAL, most),
      least: LEAST,
      most,
    };
  };
  const clamp = (value: number) => {
    const { least, most } = limits();
    return Math.min(most, Math.max(least, value));
  };
  const current = () => height ?? limits().usual;

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const { least, most } = limits();
    if (event.key === "ArrowUp") onHeight(clamp(current() + STEP));
    else if (event.key === "ArrowDown") onHeight(clamp(current() - STEP));
    else if (event.key === "PageUp") onHeight(clamp(current() + PAGE));
    else if (event.key === "PageDown") onHeight(clamp(current() - PAGE));
    else if (event.key === "Home") onHeight(least);
    else if (event.key === "End") onHeight(most);
    else return;
    event.preventDefault();
  };

  const onPointerDown = (event: PointerEvent<HTMLDivElement>) => {
    // So the drag keeps going when the pointer leaves the handle. (A test browser may lack it.)
    if (typeof event.currentTarget.setPointerCapture === "function") {
      event.currentTarget.setPointerCapture(event.pointerId);
    }
    drag.current = { startY: event.clientY, startHeight: current() };
  };
  const onPointerMove = (event: PointerEvent<HTMLDivElement>) => {
    if (drag.current === null) return;
    onHeight(clamp(drag.current.startHeight + (drag.current.startY - event.clientY)));
  };
  const endDrag = () => {
    drag.current = null;
  };

  const { least, most, usual } = limits();
  return (
    <div
      role="separator"
      aria-orientation="horizontal"
      aria-label="Resize the chat"
      aria-valuemin={least}
      aria-valuemax={most}
      aria-valuenow={Math.round(height ?? usual)}
      tabIndex={0}
      title="Drag up or down to change the height of the chat (or use the up and down arrow keys)"
      className={styles.handle}
      onKeyDown={onKeyDown}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={endDrag}
      onPointerCancel={endDrag}
      onDoubleClick={() => onHeight(null)}
    >
      <span className={styles.grip} aria-hidden="true" />
    </div>
  );
}
