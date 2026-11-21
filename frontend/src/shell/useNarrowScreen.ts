// True while the window is at or below the narrow breakpoint (tokens.json, breakpoint-narrow). The
// width comes from the generated CSS variable, so the number lives in one place. Without matchMedia
// or the variable (a test with no stylesheet) the screen is not narrow.
import { useEffect, useState } from "react";

function narrowQuery(): string | null {
  if (typeof window.matchMedia !== "function") return null;
  const width = getComputedStyle(document.documentElement)
    .getPropertyValue("--breakpoint-narrow")
    .trim();
  return width === "" ? null : `(max-width: ${width})`;
}

function isNarrowNow(): boolean {
  const query = narrowQuery();
  return query === null ? false : window.matchMedia(query).matches;
}

export function useNarrowScreen(): boolean {
  const [narrow, setNarrow] = useState(isNarrowNow);
  useEffect(() => {
    const query = narrowQuery();
    if (query === null) return;
    const list = window.matchMedia(query);
    const update = () => setNarrow(list.matches);
    update();
    list.addEventListener("change", update);
    return () => list.removeEventListener("change", update);
  }, []);
  return narrow;
}
