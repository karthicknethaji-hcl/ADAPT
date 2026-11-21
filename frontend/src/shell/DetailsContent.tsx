// The content of the right-hand panel while it shows Details. A screen renders this where it keeps
// the selected item's state, so the content stays live (a form in it keeps its text while the screen
// re-renders) and is drawn inside the panel. It draws nothing while the panel is closed or shows
// Help. Leaving the screen closes a Details panel the screen opened.
import { useEffect, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useSidePanel } from "./SidePanelContext";

export function DetailsContent({ children }: { children: ReactNode }) {
  const panel = useSidePanel();
  const close = panel?.closeDetails;
  useEffect(() => close, [close]);
  if (panel === null || panel.panel !== "details" || panel.slot === null) return null;
  return createPortal(children, panel.slot);
}
