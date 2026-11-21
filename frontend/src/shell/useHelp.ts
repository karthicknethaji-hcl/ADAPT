// A screen says what it has to say in the Help panel (spec 01 FND-04) with this hook. The content
// should be a constant (a module-level element), so it is not set again on every render. When the
// screen goes away its help goes with it.
import { useEffect, type ReactNode } from "react";
import { useSidePanel } from "./SidePanelContext";

export function useHelp(content: ReactNode): void {
  const panel = useSidePanel();
  const setHelp = panel?.setHelp;
  useEffect(() => {
    setHelp?.(content);
    return () => setHelp?.(null);
  }, [setHelp, content]);
}
