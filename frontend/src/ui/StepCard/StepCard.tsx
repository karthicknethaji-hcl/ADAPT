import { useId, type Ref } from "react";
import { cx } from "../cx";
import { StepBadge, badgeWords, type StepBadgeSpec } from "../StepBadge/StepBadge";
import { NOT_RECORDED } from "../Value/Value";
import { ConnectPort } from "./ConnectPort";
import styles from "./StepCard.module.css";

export type StepCardShape = "start" | "normal" | "added";

/**
 * default      an ordinary step
 * selected     the step whose details are open (tint, heavier purple edge)
 * source       the step connect mode started from (looks selected)
 * target       a step that can be chosen while connecting (dashed amber edge, tint)
 * unavailable  a step that cannot be chosen while connecting; the reason is its description
 */
export type StepCardState = "default" | "selected" | "source" | "target" | "unavailable";

interface StepCardProps {
  /** The step's id, for example ST-04. */
  id: string;
  /** The full label. The box shows two lines; the accessible name always has all of it. */
  label: string;
  /** The stage's name, or null when the source names none. */
  stage: string | null;
  /** The role (lane) name, or null when the source names none. */
  role: string | null;
  /** Where the step comes from, for example "S1, page 6". Null: Not recorded. */
  source: string | null;
  badges?: readonly StepBadgeSpec[];
  /** start: a pill. added: dashed grey, and the source line says it is not in the source. */
  shape?: StepCardShape;
  /** The role or the stage is not stated: dashed grey. */
  notStated?: boolean;
  state?: StepCardState;
  /** Dimmed by a filter (Needs Review) or because it is rejected. Never by opacity (R13). */
  dimmed?: boolean;
  rejected?: boolean;
  /** Why the card cannot be chosen, for state unavailable. */
  unavailableReason?: string;
  /** Show the two connect buttons: on hover, on focus and while selected. Off while connecting. */
  ports?: boolean;
  /** False takes the card out of the tab order (it stays focusable by code). */
  tabbable?: boolean;
  onSelect?: () => void;
  onConnect?: (direction: "prev" | "next") => void;
  /** The box's own button, so a swimlane can move focus to it. */
  boxRef?: Ref<HTMLButtonElement>;
}

function sourceLine(source: string | null, shape: StepCardShape): string {
  if (source !== null && source.trim() !== "") return source;
  return shape === "added" ? "Added by you, not in source" : NOT_RECORDED;
}

/** The words a screen reader gets for a card: nothing the card shows is lost to the clamp (R14). */
export function stepAccessibleName(props: {
  id: string;
  label: string;
  stage: string | null;
  role: string | null;
  source: string | null;
  badges: readonly StepBadgeSpec[];
  shape: StepCardShape;
}): string {
  const flags = props.badges.map(badgeWords);
  const parts = [
    `${props.id}. ${props.label}.`,
    props.shape === "start" ? "Start of the flow." : "",
    `Stage: ${props.stage ?? "not stated"}.`,
    `Role: ${props.role ?? "not stated"}.`,
    flags.length > 0 ? `Flags: ${flags.join(", ")}.` : "",
    `Source: ${sourceLine(props.source, props.shape)}.`,
  ];
  return parts.filter(Boolean).join(" ");
}

/**
 * A step on the process map (the prototype's pmw block): a strip with the id and badges, the box
 * that holds the label, and the source line, 178 px wide. The box is the one button; the strip and
 * the source line repeat what the button's name already says, so they are hidden from a screen
 * reader. The two connect buttons are real buttons beside it, in the focus order.
 */
export function StepCard({
  id,
  label,
  stage,
  role,
  source,
  badges = [],
  shape = "normal",
  notStated = false,
  state = "default",
  dimmed = false,
  rejected = false,
  unavailableReason,
  ports = true,
  tabbable = true,
  onSelect,
  onConnect,
  boxRef,
}: StepCardProps) {
  const describedBy = useId();
  const shownBadges: readonly StepBadgeSpec[] =
    rejected && !badges.some((badge) => badge.kind === "rejected")
      ? [...badges, { kind: "rejected" }]
      : badges;
  const unavailable = state === "unavailable";
  const faded = dimmed || rejected || unavailable;
  const name = stepAccessibleName({ id, label, stage, role, source, badges: shownBadges, shape });
  const description =
    state === "source"
      ? "Connecting from this step."
      : state === "target"
        ? "You can connect here."
        : unavailable
          ? `Unavailable. ${unavailableReason ?? "This step cannot be chosen."}`
          : null;
  return (
    <div className={styles.block}>
      <div className={cx(styles.strip, faded && styles.fadedStrip)} aria-hidden="true">
        <span className={styles.id}>{id}</span>
        {shownBadges.map((badge) => (
          <StepBadge key={badgeWords(badge)} badge={badge} dimmed={faded} />
        ))}
      </div>
      <button
        ref={boxRef}
        type="button"
        className={cx(
          styles.box,
          shape === "start" && styles.pill,
          (shape === "added" || notStated) && styles.dashed,
          state === "target" && styles.target,
          (state === "selected" || state === "source") && styles.selected,
          faded && styles.dimmed,
        )}
        aria-label={name}
        aria-current={state === "selected" || state === "source" ? "true" : undefined}
        aria-disabled={unavailable ? "true" : undefined}
        aria-describedby={description === null ? undefined : describedBy}
        tabIndex={tabbable ? 0 : -1}
        onClick={unavailable ? undefined : onSelect}
      >
        <span className={styles.label} aria-hidden="true">
          {label}
        </span>
      </button>
      {description === null ? null : (
        <span id={describedBy} className="visually-hidden">
          {description}
        </span>
      )}
      <div className={cx(styles.foot, faded && styles.fadedFoot)} aria-hidden="true">
        <span className={styles.source}>{sourceLine(source, shape)}</span>
      </div>
      {ports && !rejected ? (
        <>
          <ConnectPort
            side="prev"
            stepId={id}
            shown={state === "selected"}
            onClick={() => onConnect?.("prev")}
          />
          <ConnectPort
            side="next"
            stepId={id}
            shown={state === "selected"}
            onClick={() => onConnect?.("next")}
          />
        </>
      ) : null}
    </div>
  );
}
