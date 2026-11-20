// The right-hand panel (spec 01 FND-04): one panel that serves one mode at a time and names it.
// Only Help is built in M1. Refine with AI and Evidence arrive with the modules that need them
// (M4 and M5); adding a mode means adding it to PanelMode and to MODE_LABELS.
import type { ReactNode } from "react";
import { Button, Heading, Text } from "../ui";
import styles from "./SidePanel.module.css";

export type PanelMode = "help";

const MODE_LABELS: Record<PanelMode, string> = { help: "Help" };

interface SidePanelProps {
  open: boolean;
  mode: PanelMode;
  /** Ties the Help button to this panel with aria-controls. */
  id: string;
  onClose: () => void;
  /** What this screen has to say. Without it the panel says there is no help yet. */
  children?: ReactNode;
}

export function SidePanel({ open, mode, id, onClose, children }: SidePanelProps) {
  if (!open) return null;
  const label = MODE_LABELS[mode];
  return (
    <aside id={id} aria-label={label} className={styles.side}>
      <div className={styles.head}>
        <Heading level={2}>{label}</Heading>
        <Button variant="tertiary" icon="close" onClick={onClose}>
          Close
        </Button>
      </div>
      <div className={styles.body}>
        {children ?? <Text tone="muted">Help is not available for this screen yet.</Text>}
      </div>
    </aside>
  );
}
