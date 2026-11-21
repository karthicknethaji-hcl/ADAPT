// The Home card (spec 03 HOM-06). It takes the fields of the Home index (spec 03 section 6) and
// shows exactly them: a count with no record reads "Not recorded", never 0, and a reference
// initiative carries the Reference run badge.
import type { ReactNode } from "react";
import { Badge } from "../Badge/Badge";
import { Button } from "../Button/Button";
import { Card } from "../Card/Card";
import { ProgressStrip, type StepState } from "../ProgressStrip/ProgressStrip";
import { Text } from "../Text/Text";
import { Value } from "../Value/Value";
import styles from "./InitiativeCard.module.css";

export const PHASE_NAMES = [
  "Frame",
  "Discover",
  "Design and Validate",
  "Decide",
  "Deliver",
] as const;

export type PhaseStates = [StepState, StepState, StepState, StepState, StepState];

interface InitiativeCardProps {
  name: string;
  industry: string | null;
  /** reference: replayed from the reference data. live: made by a model call. synthetic: made by
   * the developer's script for review. null: none. Never two of them. */
  badge: "reference" | "live" | "synthetic" | null;
  phases: PhaseStates;
  /** Already worded, for example "Updated 2 days ago". null when no change time is recorded. */
  updated: string | null;
  /** null when the initiative has not reached the step that counts them. Shown as Not recorded. */
  openItems: number | null;
  next: string | null;
  onOpen: () => void;
  /** The actions menu (a KebabMenu), or nothing. */
  menu?: ReactNode;
  /** A message about this initiative that the reader must not miss, such as "Could not be fully
   * loaded" or the handling note of the reference data. Say it in words. */
  notice?: ReactNode;
}

/** The phase an initiative is in: the first one marked current, else the furthest one done (spec 03 5.2). */
export function currentPhase(phases: PhaseStates): string | null {
  const current = phases.indexOf("current");
  if (current >= 0) return PHASE_NAMES[current] ?? null;
  const done = phases.lastIndexOf("done");
  return done >= 0 ? (PHASE_NAMES[done] ?? null) : null;
}

export function InitiativeCard({
  name,
  industry,
  badge,
  phases,
  updated,
  openItems,
  next,
  onOpen,
  menu,
  notice,
}: InitiativeCardProps) {
  return (
    <Card interactive>
      <div className={styles.top}>
        <div className={styles.name}>
          <Button variant="tertiary" onClick={onOpen}>
            {name}
          </Button>
          {badge ? <Badge kind={badge} /> : null}
        </div>
        {menu}
      </div>
      <Text tone="muted">
        Industry: <Value value={industry} />
      </Text>
      <Text>
        Phase: <Value value={currentPhase(phases)} />
      </Text>
      <ProgressStrip
        label={`Progress by phase for ${name}`}
        steps={PHASE_NAMES.map((label, index) => ({ label, state: phases[index] ?? "todo" }))}
      />
      <div className={styles.facts}>
        <Text small tone="muted">
          <Value value={updated} />
        </Text>
        <Text small tone="muted">
          Open items: <Value value={openItems} />
        </Text>
      </div>
      <Text>
        Next: <Value value={next} />
      </Text>
      {notice}
    </Card>
  );
}
