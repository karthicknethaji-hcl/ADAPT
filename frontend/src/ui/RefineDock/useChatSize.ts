// How tall the conversation of Refine with AI may grow, as one of a few steps, kept in this browser.
// The steps are drawn by the stylesheet (RefineDock.module.css, from the token chat-log), because
// the style check allows no height to be set from code; this holds only which step is chosen.
import { useCallback, useState } from "react";

export const CHAT_SIZES = 6;
/** The step that is the prototype's 210 px. */
export const NORMAL_CHAT_SIZE = 1;
const STORAGE_KEY = "blueprint-studio.refine-chat-size";

function read(): number {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    const value = raw === null ? Number.NaN : Number(raw); // nothing kept is the usual height
    return Number.isInteger(value) && value >= 0 && value < CHAT_SIZES ? value : NORMAL_CHAT_SIZE;
  } catch {
    return NORMAL_CHAT_SIZE;
  }
}

export function useChatSize(): [number, (size: number) => void] {
  const [size, setSize] = useState(read);
  const choose = useCallback((wanted: number) => {
    const next = Math.min(CHAT_SIZES - 1, Math.max(0, Math.round(wanted)));
    setSize(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, String(next));
    } catch {
      // not remembered; the step holds for this visit
    }
  }, []);
  return [size, choose];
}
