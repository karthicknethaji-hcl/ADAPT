// What a screen can ask of the right-hand panel (spec 01 FND-04): open it in Details mode for the
// item that is selected, change what it says, and close it. The panel is the shell's; the screen
// supplies the words (SidePanelContext.tsx puts the screen's content in it).
import { createContext, useContext, type ReactNode } from "react";

export interface DetailsSpec {
  /** The selected item's short id, in the navy chip. */
  chip?: string;
  /** The selected item's name, the panel's title. */
  heading: string;
}

export type PanelState = "closed" | "help" | "details";

export interface SidePanelApi {
  panel: PanelState;
  /** Show Details for an item, or change what it names. Opens the panel if it is closed. */
  openDetails: (spec: DetailsSpec) => void;
  /** Close the panel if it shows Details (a screen that goes away closes its own). */
  closeDetails: () => void;
  /** Where the Details content is drawn. null until the panel is on screen. */
  slot: HTMLElement | null;
  /** What the screen says in the Help panel; null takes it away (a screen that goes away does). */
  setHelp: (content: ReactNode | null) => void;
}

/** Null outside the shell (a screen shown on its own in a test or the catalogue). */
export const SidePanelContext = createContext<SidePanelApi | null>(null);

export function useSidePanel(): SidePanelApi | null {
  return useContext(SidePanelContext);
}
