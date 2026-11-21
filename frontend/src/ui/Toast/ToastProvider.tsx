// A toast confirms an action and offers Undo where undo exists (spec 01 FND-05). The region is a
// polite live region, so a screen reader announces each toast without taking focus. A toast
// without an action goes away by itself after a few seconds; one with Undo stays until it is used
// or dismissed, because a timed-out chance to undo is no chance (WCAG 2.2.1). A toast that would
// time out waits while the pointer is over it or focus is inside it, and restarts when it leaves.
// The region is a portal to <body>, outside the app root: a confirm dialog makes the app root inert,
// and an inert live region is not announced (a toast raised under an open dialog would be lost).
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { ToastContext, type ToastApi, type ToastOptions } from "./ToastContext";
import styles from "./Toast.module.css";

export const TOAST_SECONDS = 6;

interface ActiveToast extends ToastOptions {
  id: string;
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ActiveToast[]>([]);
  const counter = useRef(0);
  const timers = useRef(new Map<string, ReturnType<typeof setTimeout>>());

  const dismiss = useCallback((id: string) => {
    const timer = timers.current.get(id);
    if (timer !== undefined) clearTimeout(timer);
    timers.current.delete(id);
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const startTimer = useCallback(
    (id: string) => {
      const running = timers.current.get(id);
      if (running !== undefined) clearTimeout(running); // never two timers for one toast
      timers.current.set(
        id,
        setTimeout(() => dismiss(id), TOAST_SECONDS * 1000),
      );
    },
    [dismiss],
  );

  const pauseTimer = useCallback((id: string) => {
    const timer = timers.current.get(id);
    if (timer !== undefined) clearTimeout(timer);
    timers.current.delete(id);
  }, []);

  const show = useCallback(
    (options: ToastOptions) => {
      counter.current += 1;
      const id = `toast-${counter.current}`;
      setToasts((current) => [...current, { ...options, id }]);
      if (!options.undo) startTimer(id);
      return id;
    },
    [startTimer],
  );

  useEffect(() => {
    const active = timers.current;
    return () => {
      for (const timer of active.values()) clearTimeout(timer);
      active.clear();
    };
  }, []);

  const api = useMemo<ToastApi>(() => ({ show, dismiss }), [show, dismiss]);

  return (
    <ToastContext.Provider value={api}>
      {children}
      {createPortal(
        // data-live-region is the attribute useInertOutside leaves alone (KEEP_LIVE_ATTRIBUTE).
        <div className={styles.region} role="region" aria-label="Notifications" data-live-region="">
          {/* Not atomic: a toast that arrives is read on its own, not the whole list again. */}
          <div role="status" aria-live="polite" aria-atomic="false" className={styles.list}>
            {toasts.map((toast) => (
              <div
                key={toast.id}
                className={styles.toast}
                onMouseEnter={() => pauseTimer(toast.id)}
                onMouseLeave={(event) => {
                  // Focus inside still holds the toast.
                  if (!toast.undo && !event.currentTarget.contains(document.activeElement)) {
                    startTimer(toast.id);
                  }
                }}
                onFocus={() => pauseTimer(toast.id)}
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
                <span className={styles.message}>{toast.message}</span>
                {toast.undo ? (
                  <button
                    type="button"
                    className={styles.action}
                    onClick={() => {
                      toast.undo?.onUndo();
                      dismiss(toast.id);
                    }}
                  >
                    {toast.undo.label}
                  </button>
                ) : null}
                <button type="button" className={styles.action} onClick={() => dismiss(toast.id)}>
                  Dismiss
                </button>
              </div>
            ))}
          </div>
        </div>,
        document.body,
      )}
    </ToastContext.Provider>
  );
}
