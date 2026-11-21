import { useRef, type KeyboardEvent, type PointerEvent } from "react";
import { Icon } from "../Icon/Icon";
import { CHAT_SIZES, NORMAL_CHAT_SIZE } from "./useChatSize";
import styles from "./ResizeHandle.module.css";

/** How far a drag goes for one step. */
const PIXELS_PER_STEP = 70;

interface ResizeHandleProps {
  /** The chosen step, 0 (the shortest) to CHAT_SIZES - 1 (the tallest). */
  size: number;
  onSize: (size: number) => void;
}

/**
 * The handle that makes the conversation of Refine with AI taller or shorter: drag it up for more
 * room, down for less, or use the up and down arrow keys (Home and End for the least and the most;
 * a double press goes back to the usual height). It sets how tall the message list may grow before
 * it scrolls, so the room goes to the messages. It is a 44 px control like the minimise button beside
 * it: a focusable separator (the "window splitter" pattern) whose value is announced.
 */
export function ResizeHandle({ size, onSize }: ResizeHandleProps) {
  const drag = useRef<{ startY: number; startSize: number } | null>(null);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "ArrowUp" || event.key === "PageUp") onSize(size + 1);
    else if (event.key === "ArrowDown" || event.key === "PageDown") onSize(size - 1);
    else if (event.key === "Home") onSize(0);
    else if (event.key === "End") onSize(CHAT_SIZES - 1);
    else return;
    event.preventDefault();
  };

  const onPointerDown = (event: PointerEvent<HTMLDivElement>) => {
    // So the drag keeps going when the pointer leaves the handle. (A test browser may lack it.)
    if (typeof event.currentTarget.setPointerCapture === "function") {
      event.currentTarget.setPointerCapture(event.pointerId);
    }
    drag.current = { startY: event.clientY, startSize: size };
  };
  const onPointerMove = (event: PointerEvent<HTMLDivElement>) => {
    if (drag.current === null) return;
    const steps = Math.round((drag.current.startY - event.clientY) / PIXELS_PER_STEP);
    onSize(drag.current.startSize + steps);
  };
  const endDrag = () => {
    drag.current = null;
  };

  return (
    <div
      role="separator"
      aria-orientation="horizontal"
      aria-label="Resize the chat"
      aria-valuemin={0}
      aria-valuemax={CHAT_SIZES - 1}
      aria-valuenow={size}
      aria-valuetext={`Height ${size + 1} of ${CHAT_SIZES}`}
      tabIndex={0}
      title="Drag up or down, or use the up and down arrow keys, to change the height of the chat"
      className={styles.handle}
      onKeyDown={onKeyDown}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={endDrag}
      onPointerCancel={endDrag}
      onDoubleClick={() => onSize(NORMAL_CHAT_SIZE)}
    >
      <Icon name="resize" />
    </div>
  );
}
