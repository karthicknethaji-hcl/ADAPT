// The phase header (spec 01 FND-03, changed by UIR-04): one row with the phase title, the Reference
// run or Live badge where the content has one (FND-07, placed here per spec 01 S-F3), the phase's
// steps, and at the right whatever the screen offers, such as Download (the prototype's `.phasebar`).
// The status chip is not here any more: it sits with the artefact it describes, because that is what is
// in progress or baselined, not the phase: beside the Capability Map heading on Frame, and at the right
// end of the tab strip on the Discover findings and the Design fit-gap screens. The progress strip of M1 is gone: the steps are the StepNav of the prototype.
import type { ReactNode } from "react";
import { Badge, Heading, StepNav, type StepNavStep } from "../ui";
import styles from "./PhaseBar.module.css";

interface PhaseBarProps {
  title: string;
  /** The steps of this phase, in order, each done, current or not reached yet. */
  steps: readonly StepNavStep[];
  /** Names the steps for a screen reader, for example "Steps in Frame". */
  stepsLabel: string;
  /** reference for replayed content, live for content made now. Leave it out where the content is
   * neither (an imported map): the header never shows both and never shows a wrong one. */
  badge?: "reference" | "live";
  /** At the right of the row: the Download control, once the screen has something to download. */
  actions?: ReactNode;
  /** The title's heading level. Level 2 where the screen has its own page title (a form), so the
   * page has one level-one heading. */
  titleLevel?: 1 | 2;
}

export function PhaseBar({
  title,
  steps,
  stepsLabel,
  badge,
  actions,
  titleLevel = 1,
}: PhaseBarProps) {
  return (
    <header className={styles.bar}>
      <div className={styles.title}>
        <Heading level={titleLevel} title>
          {title}
        </Heading>
        {badge === "reference" ? <Badge kind="reference" /> : null}
      </div>
      <StepNav label={stepsLabel} steps={steps} />
      {actions ? <div className={styles.actions}>{actions}</div> : null}
    </header>
  );
}
