import { cx } from "../cx";
import { Drawing } from "../layout/Drawing";
import { Placed } from "../layout/Placed";
import { StepCard } from "../StepCard/StepCard";
import { RemoveFlowButton } from "./RemoveFlowButton";
import {
  SWIMLANE_GEOMETRY,
  type LayoutBand,
  type LayoutEdge,
  type SwimlaneLayout,
} from "./layoutSwimlane";
import type { SwimlaneProps } from "./swimlaneTypes";
import styles from "./Swimlane.module.css";

const G = SWIMLANE_GEOMETRY;

/** One band of the swimlane: its variant line (when there are several), its sticky stage header,
 * its lanes, column lines, arrows and cards. Everything is placed from the layout. */
export function SwimlaneBand({
  band,
  layout,
  props,
  boxRef,
}: {
  band: LayoutBand;
  layout: SwimlaneLayout;
  props: SwimlaneProps;
  boxRef: (stepId: string) => (element: HTMLButtonElement | null) => void;
}) {
  const { steps, selectedId, dimmedIds, rejectedIds, connect, onSelect, onRemoveFlow } = props;
  const cards = layout.cards.filter((card) => card.bandId === band.id);
  const edges = layout.edges.filter((edge) => edge.bandId === band.id);
  const removable: LayoutEdge[] =
    onRemoveFlow && selectedId && !connect
      ? edges.filter((edge) => edge.from === selectedId || edge.to === selectedId)
      : [];
  const columns = layout.stageColumns;
  return (
    <Placed
      top={band.top}
      width={layout.width}
      height={band.height}
      role={band.label === null ? undefined : "group"}
      aria-label={band.label === null ? undefined : `Variant: ${band.label}`}
    >
      {band.label === null ? null : (
        <Placed width={layout.width} height={band.labelHeight} className={styles.bandLabel}>
          Variant: {band.label}
        </Placed>
      )}
      <Placed
        place="sticky"
        top={band.labelHeight}
        width={layout.width}
        height={band.headerHeight}
        className={styles.header}
      >
        <Placed width={G.labelColumn} height={band.headerHeight} className={styles.roleCell}>
          Role
        </Placed>
        {columns.map((column) => (
          <Placed
            key={column.id}
            left={column.left}
            width={column.width}
            height={band.headerHeight}
            className={styles.stageCell}
          >
            {column.name}
          </Placed>
        ))}
      </Placed>
      {band.lanes.map((lane, index) => (
        <Placed
          key={lane.id}
          top={lane.top - band.top}
          width={layout.width}
          height={lane.height}
          className={index % 2 === 0 ? styles.stripe : styles.stripeTint}
        >
          <Placed width={G.labelColumn} height={lane.height} className={styles.laneName}>
            {lane.name}
          </Placed>
        </Placed>
      ))}
      {columns.map((column, index) => (
        <Placed
          key={column.id}
          left={column.left - (index === 0 ? 0 : 1)}
          top={band.bodyTop - band.top}
          width={0}
          height={band.bodyHeight}
          className={styles.columnLine}
        />
      ))}
      <Placed
        left={layout.width - 1}
        top={band.bodyTop - band.top}
        width={0}
        height={band.bodyHeight}
        className={styles.columnLine}
      />
      <Drawing width={layout.width} height={band.height}>
        <g transform={`translate(0 ${-band.top})`}>
          {edges.map((edge) => {
            const backward = edge.direction === "backward";
            const added = edge.kind === "added";
            return (
              <g key={edge.key} data-edge={edge.key} data-route={edge.route}>
                <path
                  d={edge.path}
                  className={cx(
                    styles.line,
                    added ? styles.purple : styles.blue,
                    backward ? styles.dotted : added ? styles.dashed : undefined,
                  )}
                />
                <path
                  d={edge.head.path}
                  className={cx(
                    styles.head,
                    added ? styles.headPurple : styles.headBlue,
                    backward && styles.hollow,
                  )}
                />
              </g>
            );
          })}
        </g>
      </Drawing>
      {cards.map((card) => {
        const info = steps[card.stepId];
        const isSource = connect?.sourceId === card.stepId;
        const isTarget = connect?.targets.has(card.stepId) ?? false;
        const rejected = rejectedIds?.has(card.stepId) ?? false;
        const state = connect
          ? isSource
            ? "source"
            : isTarget
              ? "target"
              : "unavailable"
          : selectedId === card.stepId
            ? "selected"
            : "default";
        return (
          <Placed
            key={card.stepId}
            left={card.x}
            top={card.y - band.top}
            width={card.width}
            height={card.height}
          >
            <StepCard
              id={card.stepId}
              label={card.label}
              stage={card.stageName}
              role={card.laneName}
              source={info?.source ?? null}
              badges={info?.badges}
              shape={card.shape}
              notStated={card.notStated}
              state={state}
              dimmed={!connect && (dimmedIds?.has(card.stepId) ?? false)}
              rejected={rejected}
              unavailableReason={connect?.unavailable[card.stepId]}
              ports={!connect && !props.readOnly}
              tabbable={connect ? isTarget : true}
              boxRef={boxRef(card.stepId)}
              onSelect={() => {
                if (connect) props.onConnectComplete?.(card.stepId);
                else onSelect(card.stepId);
              }}
              onConnect={(direction) => props.onConnectStart?.(card.stepId, direction)}
            />
          </Placed>
        );
      })}
      {removable.map((edge) => (
        <Placed
          key={edge.key}
          left={edge.mid.x - G.hitArea / 2}
          top={edge.mid.y - band.top - G.hitArea / 2}
          width={G.hitArea}
          height={G.hitArea}
        >
          <RemoveFlowButton
            from={edge.from}
            to={edge.to}
            onClick={() => onRemoveFlow?.(edge.from, edge.to)}
          />
        </Placed>
      ))}
    </Placed>
  );
}
