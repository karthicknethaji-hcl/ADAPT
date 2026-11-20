// The right-hand panel (spec 01 FND-04): one panel that serves one mode at a time and names it.
// Only Help is built in M1. Refine with AI and Evidence arrive with the modules that need them
// (M4 and M5); adding a mode means adding it to PanelMode and to MODE_LABELS.
import { useEffect, useRef, type ReactNode } from "react";
import { Button, Heading, Text } from "../ui";
import styles from "./SidePanel.module.css";

export type PanelMode = "help";

const MODE_LABELS: Record<PanelMode, string> = { help: "Help" };

interface SidePanelProps {
  open: boolean;
  mode: PanelMode;
  /** Ties the Help button to this panel with aria-controls. */
  id: string;
  onClose: () => void;
  /** What this screen has to say. Without it the panel says there is no help yet. */
  children?: ReactNode;
}

export function SidePanel({ open, mode, id, onClose, children }: SidePanelProps) {
  const panel = useRef<HTMLElement>(null);

  // Focus moves into the panel when a person opens it and goes back to the button that opened it
  // when it closes, so a keyboard user is never left on a control that has just disappeared. A panel
  // that is already open on first render (the catalogue) takes no focus from the page. The last
  // value is compared, not a run count: React's development mode runs every effect twice on load.
  const wasOpen = useRef(open);
  useEffect(() => {
    const opening = open && !wasOpen.current;
    wasOpen.current = open;
    if (!opening) return;
    const before = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    panel.current?.focus();
    return () => before?.focus();
  }, [open]);

  // On the document, as for the dialog: after a click in the page, focus is outside the panel and
  // Escape must still close it. An open dialog takes the Escape instead.
  useEffect(() => {
    if (!open) return;
    function onDocumentKeyDown(event: globalThis.KeyboardEvent) {
      if (event.key === "Escape" && !document.querySelector('[role="alertdialog"]')) onClose();
    }
    document.addEventListener("keydown", onDocumentKeyDown);
    return () => document.removeEventListener("keydown", onDocumentKeyDown);
  }, [open, onClose]);

  if (!open) return null;
  const label = MODE_LABELS[mode];

  return (
    <aside ref={panel} id={id} aria-label={label} tabIndex={-1} className={styles.side}>
      <div className={styles.head}>
        <Heading level={2}>{label}</Heading>
        <Button variant="tertiary" icon="close" onClick={onClose}>
          Close
        </Button>
      </div>
      <div className={styles.body}>
        {children ?? <Text tone="muted">Help is not available for this screen yet.</Text>}
      </div>
    </aside>
  );
}
