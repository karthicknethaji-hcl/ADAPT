import { useEffect, useRef, type KeyboardEvent } from "react";
import { cx } from "../cx";
import { Placed } from "../layout/Placed";
import { ScrollBox } from "../layout/ScrollBox";
import { SwimlaneBand } from "./SwimlaneBand";
import type { SwimlaneProps } from "./swimlaneTypes";
import styles from "./Swimlane.module.css";

export type { SwimlaneProps, SwimlaneStepInfo } from "./swimlaneTypes";

/**
 * The swimlane (the prototype's process map): a sticky stage header with a Role cell and a navy cell
 * per stage, lanes striped white and surface tint with the role's name in bold navy, column lines,
 * an SVG layer for the arrows, and the step cards. It scrolls inside its card. Where everything goes
 * comes from layoutSwimlane; this draws it.
 *
 * Keyboard (R14): the cards are buttons and the connect buttons are in the focus order. While
 * connect mode is on, Tab moves between the steps that can be chosen only, Enter chooses one, and
 * Escape cancels and puts focus back on the step that started it.
 */
export function Swimlane(props: SwimlaneProps) {
  const { label, layout, connect, onConnectCancel, maxHeight, fill = false } = props;
  const boxes = useRef(new Map<string, HTMLButtonElement>());
  const previousSource = useRef<string | null>(null);
  const targetsRef = useRef<ReadonlySet<string> | null>(null);
  useEffect(() => {
    targetsRef.current = connect?.targets ?? null;
  });

  const reveal = props.reveal;
  useEffect(() => {
    if (!reveal) return;
    boxes.current
      .get(reveal.stepId)
      ?.scrollIntoView?.({ block: "center", inline: "center", behavior: "auto" });
  }, [reveal]);

  const sourceId = connect?.sourceId ?? null;
  useEffect(() => {
    const before = previousSource.current;
    previousSource.current = sourceId;
    if (sourceId !== null && before === null) {
      // Connect mode has started: put focus on the first step that can be chosen, or, if there is
      // none, back on the source.
      const first = layout.cards.find((card) => targetsRef.current?.has(card.stepId));
      (first ? boxes.current.get(first.stepId) : boxes.current.get(sourceId))?.focus();
    } else if (sourceId === null && before !== null) {
      // It has ended (chosen, cancelled or Cancel pressed): focus returns to the step that began it.
      boxes.current.get(before)?.focus();
    }
  }, [sourceId, layout]);

  const boxRef = (stepId: string) => (element: HTMLButtonElement | null) => {
    if (element) boxes.current.set(stepId, element);
    else boxes.current.delete(stepId);
  };

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Escape" && connect) {
      event.stopPropagation();
      onConnectCancel?.();
    }
  }

  return (
    <ScrollBox
      className={cx(styles.scroller, fill && styles.fill)}
      maxHeight={maxHeight}
      role="region"
      aria-label={label}
      tabIndex={connect ? -1 : 0}
      onKeyDown={onKeyDown}
    >
      <Placed place="relative" width={layout.width} height={layout.height}>
        {layout.bands.map((band) => (
          <SwimlaneBand key={band.id} band={band} layout={layout} props={props} boxRef={boxRef} />
        ))}
      </Placed>
    </ScrollBox>
  );
}
