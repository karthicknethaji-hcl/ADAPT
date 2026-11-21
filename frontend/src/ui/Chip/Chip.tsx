import type { ReactNode } from "react";
import { cx } from "../cx";
import styles from "./Chip.module.css";

/**
 * What a chip means (spec 01 section 5.3). The label is always text; colour only adds to it.
 *   green   verified, accepted, evidenced
 *   amber   needs review, inferred, low confidence
 *   red     rejected, failed, unsupported
 *   blue    information
 *   purple  AI-involved or reference content
 *   neutral not recorded, not started (dashed border)
 *   plain   a label with no status, such as the industry of an initiative (solid light border)
 */
export type ChipVariant = "green" | "amber" | "red" | "blue" | "purple" | "neutral" | "plain";

interface ChipProps {
  variant: ChipVariant;
  children: ReactNode;
}

export function Chip({ variant, children }: ChipProps) {
  return <span className={cx(styles.chip, styles[variant])}>{children}</span>;
}
