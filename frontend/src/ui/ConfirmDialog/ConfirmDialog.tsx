// A confirm dialog guards every delete and states what is removed and whether it can be undone
// (spec 01 FND-05). It traps focus, starts on Cancel so a stray Enter does not delete, closes on
// Escape (wherever focus is), makes the rest of the page inert, and gives focus back to the control
// that opened it, or to the page content if that control is gone.
import { useEffect, useId, useRef, type MouseEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Button } from "../Button/Button";
import { Heading } from "../Heading/Heading";
import { Text } from "../Text/Text";
import { useFocusTrap, useInertOutside } from "../useFocusTrap";
import styles from "./ConfirmDialog.module.css";

/** What the action does, in words: a delete names what it removes; any other action says its effect. */
type Consequence =
  | {
      /** What this removes, named, for example "its capability map, documents and findings". */
      removes: string;
      effect?: undefined;
      confirmVariant?: "danger";
    }
  | {
      removes?: undefined;
      /** What this does when it is not a delete, as a sentence ("Version 0.1 stays frozen ..."). */
      effect: string;
      /** A button that deletes nothing is not drawn as a danger. */
      confirmVariant?: "primary" | "danger";
    };

type ConfirmDialogProps = Consequence & {
  open: boolean;
  title: string;
  /** Whether the action can be undone. The dialog always says which. */
  canUndo: boolean;
  confirmLabel: string;
  cancelLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
  children?: ReactNode;
};

export function ConfirmDialog(props: ConfirmDialogProps) {
  return props.open ? createPortal(<OpenDialog {...props} />, document.body) : null;
}

function OpenDialog({
  title,
  removes,
  effect,
  confirmVariant = "danger",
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
  useInertOutside(dialog, true);
  useFocusTrap(dialog, true, cancelButton);

  // On the document, not on the dialog: clicking the title or body moves focus to <body>, and
  // Escape must still work there.
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onCancel();
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [onCancel]);

  // Cancel on a completed click on the backdrop, not on the press (WCAG 2.5.2), and not when a
  // press began inside the dialog and ended outside it.
  const pressedOnBackdrop = useRef(false);
  function onBackdropMouseDown(event: MouseEvent) {
    pressedOnBackdrop.current = event.target === event.currentTarget;
  }
  function onBackdropClick(event: MouseEvent) {
    if (pressedOnBackdrop.current && event.target === event.currentTarget) onCancel();
    pressedOnBackdrop.current = false;
  }

  return (
    <div className={styles.scrim} onMouseDown={onBackdropMouseDown} onClick={onBackdropClick}>
      <div
        ref={dialog}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        className={styles.dialog}
      >
        <Heading level={2} id={titleId}>
          {title}
        </Heading>
        <div id={descriptionId} className={styles.body}>
          <Text>{effect ?? `This removes ${removes}.`}</Text>
          <Text>{canUndo ? "This can be undone." : "This cannot be undone."}</Text>
          {children}
        </div>
        <div className={styles.actions}>
          <Button ref={cancelButton} variant="secondary" onClick={onCancel}>
            {cancelLabel}
          </Button>
          <Button variant={confirmVariant} onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
