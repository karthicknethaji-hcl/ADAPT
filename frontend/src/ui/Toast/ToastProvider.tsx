// A toast confirms an action and offers Undo where undo exists (spec 01 FND-05). It is drawn as a
// Banner (teal for a confirmation, amber for a warning, red for an error) with a Dismiss button, in
// one place for every message: at the top of the screen, under the top bar. Only one is shown: a new
// message replaces the one before it, so the top never fills with a stack. A toast without an action
// goes away by itself after ten seconds; one with Undo stays until it is used or dismissed, because a
// timed-out chance to undo is no chance (WCAG 2.2.1). A toast that would time out waits while the
// pointer is over it or focus is inside it, and restarts when it leaves. The region is a polite live
// region, so a screen reader announces each toast without taking focus, and it is a portal to <body>,
// outside the app root: a confirm dialog makes the app root inert, and an inert live region is not
// announced (a toast raised under an open dialog would be lost).
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Banner } from "../Banner/Banner";
import { Button } from "../Button/Button";
import { ToastContext, type ToastApi, type ToastOptions } from "./ToastContext";
import styles from "./Toast.module.css";

export const TOAST_SECONDS = 10;

interface ActiveToast extends ToastOptions {
  id: string;
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<ActiveToast | null>(null);
  const counter = useRef(0);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const stopTimer = useCallback(() => {
    if (timer.current !== undefined) clearTimeout(timer.current);
    timer.current = undefined;
  }, []);

  const dismiss = useCallback(
    (id: string) => {
      setToast((current) => {
        if (current?.id !== id) return current;
        stopTimer();
        return null;
      });
    },
    [stopTimer],
  );

  const startTimer = useCallback(
    (id: string) => {
      stopTimer(); // never two timers
      timer.current = setTimeout(() => dismiss(id), TOAST_SECONDS * 1000);
    },
    [dismiss, stopTimer],
  );

  const show = useCallback(
    (options: ToastOptions) => {
      counter.current += 1;
      const id = `toast-${counter.current}`;
      stopTimer();
      setToast({ ...options, id }); // replaces the one before
      if (!options.undo) startTimer(id);
      return id;
    },
    [startTimer, stopTimer],
  );

  useEffect(() => stopTimer, [stopTimer]);

  const api = useMemo<ToastApi>(() => ({ show, dismiss }), [show, dismiss]);

  return (
    <ToastContext.Provider value={api}>
      {children}
      {createPortal(
        // data-live-region is the attribute useInertOutside leaves alone (KEEP_LIVE_ATTRIBUTE).
        <div className={styles.region} role="region" aria-label="Notifications" data-live-region="">
          {/* Not atomic: a toast that arrives is read on its own, not the whole region again. */}
          <div aria-live="polite" aria-atomic="false">
            {toast ? (
              <div
                key={toast.id}
                className={styles.toast}
                onMouseEnter={stopTimer}
                onMouseLeave={(event) => {
                  // Focus inside still holds the toast.
                  if (!toast.undo && !event.currentTarget.contains(document.activeElement)) {
                    startTimer(toast.id);
                  }
                }}
                onFocus={stopTimer}
                onBlur={(event) => {
                  // The pointer over it still holds the toast.
                  if (
                    !toast.undo &&
                    !event.currentTarget.contains(event.relatedTarget) &&
                    !event.currentTarget.matches(":hover")
                  ) {
                    startTimer(toast.id);
                  }
                }}
              >
                <Banner
                  variant={toast.kind ?? "success"}
                  onDismiss={() => dismiss(toast.id)}
                  action={
                    toast.undo ? (
                      <Button
                        variant="secondary"
                        onClick={() => {
                          toast.undo?.onUndo();
                          dismiss(toast.id);
                        }}
                      >
                        {toast.undo.label}
                      </Button>
                    ) : undefined
                  }
                >
                  {toast.message}
                </Banner>
              </div>
            ) : null}
          </div>
        </div>,
        document.body,
      )}
    </ToastContext.Provider>
  );
}
