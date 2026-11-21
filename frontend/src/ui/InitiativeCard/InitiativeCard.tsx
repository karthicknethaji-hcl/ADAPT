// The Home card (spec 03 HOM-06), laid out as the prototype's: the name, a chip row (industry and
// the Reference run badge), the five-segment strip with "Phase 3 of 5, Design and Validate" under
// it, three counts, and a line with when it changed and what is next. It takes the fields of the
// Home index (spec 03 section 6) and shows exactly them: a count with no record reads "Not
// recorded", never 0 or None.
//
// The whole card opens the initiative: the name is the one button, and it stretches over the card.
// The actions menu sits above it, so it still takes its own press.
import type { ReactNode } from "react";
import { Badge } from "../Badge/Badge";
import { Card } from "../Card/Card";
import { Chip } from "../Chip/Chip";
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
  /** Each count is null when nothing records it yet. Shown as Not recorded, never 0. */
  capabilities: number | null;
  openItems: number | null;
  /** The computed open items (Not Read plus Outside the Map), already worded ("3 computed",
   * "computed: None", "computed: Not recorded"). Given, the card says its recorded count is
   * recorded and shows this beside it. Left out, the card shows the recorded count alone. */
  computedOpenItems?: string;
  deliverables: number | null;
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

/** "Phase 3 of 5, Design and Validate", "All phases complete", or null when no phase is recorded. */
export function phaseLine(phases: PhaseStates): string | null {
  if (phases.every((state) => state === "done")) return "All phases complete";
  const name = currentPhase(phases);
  if (name === null) return null;
  const index = PHASE_NAMES.indexOf(name as (typeof PHASE_NAMES)[number]);
  return `Phase ${index + 1} of ${PHASE_NAMES.length}, ${name}`;
}

export function InitiativeCard({
  name,
  industry,
  badge,
  phases,
  updated,
  capabilities,
  openItems,
  computedOpenItems,
  deliverables,
  next,
  onOpen,
  menu,
  notice,
}: InitiativeCardProps) {
  return (
    <Card interactive size="roomy">
      <button type="button" className={styles.open} onClick={onOpen}>
        {name}
      </button>
      <div className={styles.chips}>
        {industry === null ? (
          <Chip variant="neutral">Not recorded</Chip>
        ) : (
          <Chip variant="plain">{industry}</Chip>
        )}
        {badge ? <Badge kind={badge} /> : null}
      </div>
      <div className={styles.progress}>
        <ProgressStrip
          label={`Progress by phase for ${name}`}
          steps={PHASE_NAMES.map((label, index) => ({ label, state: phases[index] ?? "todo" }))}
        />
        <Text small>
          <Value value={phaseLine(phases)} />
        </Text>
      </div>
      <dl className={styles.counts}>
        <div className={styles.count}>
          <dt className={styles.label}>Capabilities</dt>
          <dd className={styles.number}>
            <Value value={capabilities} compact />
          </dd>
        </div>
        <div className={styles.count}>
          <dt className={styles.label}>Open Items</dt>
          <dd className={styles.number}>
            <Value value={openItems} compact />
            {computedOpenItems !== undefined ? (
              <span className={styles.beside}>
                {openItems !== null ? " recorded" : ""}, {computedOpenItems}
              </span>
            ) : null}
          </dd>
        </div>
        <div className={styles.count}>
          <dt className={styles.label}>Deliverables</dt>
          <dd className={styles.number}>
            <Value value={deliverables} compact />
          </dd>
        </div>
      </dl>
      <div className={styles.facts}>
        <Text small>
          <Value value={updated} />
        </Text>
        <Text small>
          <strong>Next:</strong> <Value value={next} />
        </Text>
      </div>
      {notice}
      {menu ? <div className={styles.menu}>{menu}</div> : null}
    </Card>
  );
}
