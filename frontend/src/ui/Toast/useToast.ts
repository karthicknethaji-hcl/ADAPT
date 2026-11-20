import { useContext } from "react";
import { ToastContext, type ToastApi } from "./ToastContext";

/** Show a toast from anywhere under a ToastProvider. */
export function useToast(): ToastApi {
  const api = useContext(ToastContext);
  if (api === null) throw new Error("useToast needs a ToastProvider above it.");
  return api;
}
