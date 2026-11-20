// A confirm dialog guards every delete and states what is removed and whether it can be undone
// (spec 01 FND-05). It traps focus, starts on Cancel so a stray Enter does not delete, closes on
// Escape, and gives focus back to the control that opened it.
import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Button } from "../Button/Button";
import { Heading } from "../Heading/Heading";
import { Text } from "../Text/Text";
import { useFocusTrap } from "../useFocusTrap";
import styles from "./ConfirmDialog.module.css";

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  /** What this removes, named, for example "its capability map, documents and findings". */
  removes: string;
  /** Whether the action can be undone. The dialog always says which. */
  canUndo: boolean;
  confirmLabel: string;
  cancelLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
  children?: ReactNode;
}

export function ConfirmDialog(props: ConfirmDialogProps) {
  return props.open ? createPortal(<OpenDialog {...props} />, document.body) : null;
}

function OpenDialog({
  title,
  removes,
  canUndo,
  confirmLabel,
  cancelLabel = "Cancel",
  onConfirm,
  onCancel,
  children,
}: ConfirmDialogProps) {
  const titleId = useId();
  const descriptionId = useId();
  const dialog = useRef<HTMLDivElement>(null);
  const cancelButton = useRef<HTMLButtonElement>(null);
  useFocusTrap(dialog, true, cancelButton);

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Escape") {
      event.stopPropagation();
      onCancel();
    }
  }

  return (
    <div className={styles.scrim} onMouseDown={onCancel}>
      <div
        ref={dialog}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        className={styles.dialog}
        onMouseDown={(event) => event.stopPropagation()}
        onKeyDown={onKeyDown}
      >
        <Heading level={2} id={titleId}>
          {title}
        </Heading>
        <div id={descriptionId} className={styles.body}>
          <Text>This removes {removes}.</Text>
          <Text>{canUndo ? "This can be undone." : "This cannot be undone."}</Text>
          {children}
        </div>
        <div className={styles.actions}>
          <Button ref={cancelButton} variant="secondary" onClick={onCancel}>
            {cancelLabel}
          </Button>
          <Button variant="danger" onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
