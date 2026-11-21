// How tall the conversation of Refine with AI may grow before it scrolls, in pixels, as the person
// dragged it, kept in this browser. null is the usual height, which the stylesheet gives.
import { useCallback, useState } from "react";

const STORAGE_KEY = "blueprint-studio.refine-chat-height";

function read(): number | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    const value = raw === null ? Number.NaN : Number(raw); // nothing kept is the usual height
    return Number.isFinite(value) && value > 0 ? value : null;
  } catch {
    return null;
  }
}

export function useChatHeight(): [number | null, (height: number | null) => void] {
  const [height, setHeight] = useState<number | null>(read);
  const choose = useCallback((wanted: number | null) => {
    const next = wanted === null ? null : Math.round(wanted);
    setHeight(next);
    try {
      if (next === null) window.localStorage.removeItem(STORAGE_KEY);
      else window.localStorage.setItem(STORAGE_KEY, String(next));
    } catch {
      // not remembered; the height holds for this visit
    }
  }, []);
  return [height, choose];
}
