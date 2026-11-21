import { useState } from "react";
import { cx } from "../cx";
import { Icon } from "../Icon/Icon";
import styles from "./StageList.module.css";

/**
 * Where one stage of a run stands (spec 02 AIS-11, AIS-12).
 *   waiting, in_progress, done   drawn by the prototype (Waiting, In progress, Done)
 *   failed, stopped, not_run     not drawn by the prototype: a run that failed, one the user
 *                                stopped, and the stages after either. Proposed, not approved.
 */
export type StageStatus = "waiting" | "in_progress" | "done" | "failed" | "stopped" | "not_run";

export interface StageItem {
  name: string;
  status: StageStatus;
}

export const STAGE_WORDS: Record<StageStatus, string> = {
  waiting: "Waiting",
  in_progress: "In progress",
  done: "Done",
  failed: "Failed",
  stopped: "Stopped",
  not_run: "Not run",
};

interface StageListProps {
  /** Names the list for a screen reader, for example "Progress of this run". */
  label: string;
  stages: readonly StageItem[];
}

/** What a screen reader is told when stages change: the stage's name with its new word. */
function changes(before: readonly StageItem[], after: readonly StageItem[]): string {
  const was = new Map(before.map((stage) => [stage.name, stage.status]));
  return after
    .filter((stage) => was.has(stage.name) && was.get(stage.name) !== stage.status)
    .map((stage) => `${stage.name}: ${STAGE_WORDS[stage.status]}`)
    .join(". ");
}

/**
 * The named steps of a run, each with a marker and a word (the prototype's staged card). The word
 * always says where the stage stands, so the marker is never the only carrier of the meaning
 * (FND-17). A change is announced politely with the stage's name and its new word: the prototype
 * puts the live region on the list, which can announce the changed word alone ("Done").
 */
export function StageList({ label, stages }: StageListProps) {
  // The stages of the last render, kept in state so a change can be compared with them while
  // rendering. Nothing is announced on the first render.
  const [seen, setSeen] = useState(stages);
  const [announcement, setAnnouncement] = useState("");
  if (seen !== stages) {
    setSeen(stages);
    const said = changes(seen, stages);
    if (said) {
      setAnnouncement(said);
    }
  }
  return (
    <>
      <ol className={styles.list} role="list" aria-label={label}>
        {stages.map((stage, index) => (
          <li key={stage.name} className={styles.row}>
            <span className={cx(styles.marker, styles[stage.status])} aria-hidden="true">
              {stage.status === "done" ? <Icon name="check" size="sm" /> : null}
              {stage.status === "failed" ? <Icon name="close" size="sm" /> : null}
              {stage.status !== "done" && stage.status !== "failed" ? index + 1 : null}
            </span>
            <span className={styles.name}>{stage.name}</span>
            <span className={styles.state}>{STAGE_WORDS[stage.status]}</span>
          </li>
        ))}
      </ol>
      <span className="visually-hidden" aria-live="polite" aria-atomic="true">
        {announcement}
      </span>
    </>
  );
}
