import { createContext } from "react";

export interface ToastOptions {
  message: string;
  /** Where undo exists, the toast offers it (spec 01 FND-05). */
  undo?: { label: string; onUndo: () => void };
}

export interface ToastApi {
  show: (options: ToastOptions) => string;
  dismiss: (id: string) => void;
}

export const ToastContext = createContext<ToastApi | null>(null);
