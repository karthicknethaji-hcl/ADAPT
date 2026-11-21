// Whether a note on a screen was closed, remembered for this initiative in this browser, so a
// person who closed it to get the room back is not asked to close it again on every visit. The note
// is named by what it says (its lead), so a different note, such as the one after the baseline is
// confirmed, shows again. Browser storage can be missing or refuse a write (a private window): the
// note is then closed for this visit only and the screen works the same.
import { useCallback, useState } from "react";

const PREFIX = "blueprint-studio.dismissed.";

function read(key: string): string | null {
  try {
    return window.localStorage.getItem(PREFIX + key);
  } catch {
    return null;
  }
}

export function useDismissed(key: string, what: string): [boolean, () => void] {
  const [closed, setClosed] = useState<string | null>(() => read(key));
  const dismiss = useCallback(() => {
    setClosed(what);
    try {
      window.localStorage.setItem(PREFIX + key, what);
    } catch {
      // not remembered; closed for this visit
    }
  }, [key, what]);
  return [closed === what, dismiss];
}
