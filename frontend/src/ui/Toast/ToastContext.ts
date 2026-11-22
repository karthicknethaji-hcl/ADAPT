import { createContext, type ReactNode } from "react";

/** success: a confirmation (teal). warning: something to know (amber). error: it did not work or
 * cannot be undone (red). The same three as a Banner, and drawn as one. */
export type ToastKind = "success" | "warning" | "error";

export interface ToastOptions {
  /** Words, or a short list of lines (a Heading, a CheckList) where one sentence cannot say it. */
  message: ReactNode;
  /** Defaults to success. */
  kind?: ToastKind;
  /** Where undo exists, the toast offers it (spec 01 FND-05). */
  undo?: { label: string; onUndo: () => void };
}

export interface ToastApi {
  show: (options: ToastOptions) => string;
  dismiss: (id: string) => void;
}

export const ToastContext = createContext<ToastApi | null>(null);
