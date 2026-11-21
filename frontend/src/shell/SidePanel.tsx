// The right-hand panel (spec 01 FND-04): one panel that serves one mode at a time and names it.
// Help is the M1 mode. Details (M4) shows the item selected on the screen: an id chip, its name and
// what is known about it. Refine with AI and Evidence arrive with the modules that need them (M4b
// and M5); adding a mode means adding it to PanelMode and to MODE_LABELS.
import { useEffect, useRef, type ReactNode } from "react";
import { Button, Heading, IdChip, Text, cx } from "../ui";
import styles from "./SidePanel.module.css";

export type PanelMode = "help" | "details";

const MODE_LABELS: Record<PanelMode, string> = {
  help: "Help",
  details: "Details of the selected item",
};

type SidePanelProps = {
  open: boolean;
  /** Ties the Help button to this panel with aria-controls. */
  id: string;
  onClose: () => void;
  /** What this screen has to say (help) or knows about the item (details). Help with nothing to say
   * says there is no help yet. */
  children?: ReactNode;
} & (
  | { mode: "help"; heading?: never; chip?: never }
  | {
      mode: "details";
      /** The selected item's name, on one line in the header; the full text is its tooltip. */
      heading: string;
      /** The item's short id, in the navy chip before the name. */
      chip?: string;
    }
);

export function SidePanel({ open, mode, id, onClose, heading, chip, children }: SidePanelProps) {
  const panel = useRef<HTMLElement>(null);

  // Focus moves into the panel when a person opens it and goes back to the button that opened it
  // when it closes, so a keyboard user is never left on a control that has just disappeared. A panel
  // that is already open on first render (the catalogue) takes no focus from the page. The last
  // value is compared, not a run count: React's development mode runs every effect twice on load.
  //
  // "The button that opened it" follows the person: a panel that stays open while another item is
  // chosen (a click on another card) returns focus to the control used last outside the panel, not
  // to the first one, which may be a different card (found in the M5 end-to-end check).
  const wasOpen = useRef(open);
  useEffect(() => {
    const opening = open && !wasOpen.current;
    wasOpen.current = open;
    if (!opening) return;
    let back = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    function onFocusIn(event: FocusEvent) {
      const target = event.target;
      if (target instanceof HTMLElement && !panel.current?.contains(target)) back = target;
    }
    document.addEventListener("focusin", onFocusIn);
    panel.current?.focus();
    return () => {
      document.removeEventListener("focusin", onFocusIn);
      if (back?.isConnected) back.focus();
    };
  }, [open]);

  // On the document, as for the dialog: after a click in the page, focus is outside the panel and
  // Escape must still close it. An open dialog takes the Escape instead, and so does anything that
  // already used it (an open menu closes on Escape and prevents the default), so one press never
  // closes two layers.
  useEffect(() => {
    if (!open) return;
    function onDocumentKeyDown(event: globalThis.KeyboardEvent) {
      if (
        event.key === "Escape" &&
        !event.defaultPrevented &&
        !document.querySelector('[role="alertdialog"]')
      ) {
        onClose();
      }
    }
    document.addEventListener("keydown", onDocumentKeyDown);
    return () => document.removeEventListener("keydown", onDocumentKeyDown);
  }, [open, onClose]);

  if (!open) return null;
  const label = MODE_LABELS[mode];
  const details = mode === "details";

  return (
    <aside ref={panel} id={id} aria-label={label} tabIndex={-1} className={styles.side}>
      {details ? (
        <div className={cx(styles.head, styles.headDetails)}>
          {chip ? <IdChip>{chip}</IdChip> : null}
          <div className={styles.itemName} title={heading}>
            <Heading level={2}>{heading}</Heading>
          </div>
          <Button variant="secondary" iconOnly icon="close" onClick={onClose}>
            Close
          </Button>
        </div>
      ) : (
        <div className={styles.head}>
          <Heading level={2}>{label}</Heading>
          <Button variant="tertiary" icon="close" onClick={onClose}>
            Close
          </Button>
        </div>
      )}
      <div className={cx(styles.body, details && styles.bodyDetails)}>
        {children ??
          (details ? null : <Text tone="muted">Help is not available for this screen yet.</Text>)}
      </div>
    </aside>
  );
}
