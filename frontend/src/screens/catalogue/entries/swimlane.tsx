// Catalogue entries for the parts of the process map (M5, spec 05 DIS-10 to DIS-13; plan sections 2
// R13 and R14, 4 and 7): StepBadge, StepCard with its connect buttons, ConnectBar, the Swimlane with
// its legend and remove buttons, and Swimlane at scale. Synthetic content only: no BASF text and no
// recorded value. Each swimlane state is a small working demo, so a card can be chosen, a connect
// button pressed and a flow removed here; nothing is sent anywhere.
import { useMemo, useState } from "react";
import {
  Button,
  ConnectBar,
  DetailList,
  SegmentedControl,
  StepBadge,
  StepCard,
  Swimlane,
  SwimlaneLegend,
  Text,
  connectTargets,
  connectText,
  layoutSwimlane,
  measureLayout,
  type ConnectState,
  type StepBadgeSpec,
  type StepCardState,
  type SwimlaneFlow,
  type SwimlaneLane,
  type SwimlaneMode,
  type SwimlaneStage,
  type SwimlaneStep,
  type SwimlaneStepInfo,
} from "../../../ui";
import type { CatalogueEntry } from "../types";
import styles from "./SwimlaneEntries.module.css";
import { syntheticSwimlane, type SyntheticShape } from "./swimlaneSynthetic";

const noop = () => undefined;

const EVERY_BADGE: StepBadgeSpec[] = [
  { kind: "open-item", id: "U-05" },
  { kind: "handover", label: "H1" },
  { kind: "review" },
  { kind: "edited" },
  { kind: "rejected" },
  { kind: "to-check" },
  { kind: "no-a" },
  { kind: "joint-a" },
  { kind: "no-role" },
];

const CARD = {
  id: "SY-04",
  label: "Check the identity papers against the application",
  stage: "Stage 2: Check",
  role: "Clerk",
  source: "S1, page 6",
};

const LONG_LABEL =
  "Check that the signed agreement, the identity papers and the payment schedule all match the application before the file goes on";

function Cell({ children }: { children: React.ReactNode }) {
  return <div className={styles.cell}>{children}</div>;
}

// ---- a small synthetic map, for the swimlane states ----

const STAGES: SwimlaneStage[] = ["Apply", "Check", "Approve", "Release"].map((name, index) => ({
  id: `s-${index + 1}`,
  name: `Stage ${index + 1}: ${name}`,
}));

const LANES: SwimlaneLane[] = ["Applicant", "Clerk", "Officer"].map((name, index) => ({
  id: `l-${index + 1}`,
  name,
}));

function makeStep(
  id: string,
  lane: string | null,
  stage: string | null,
  extra: Partial<SwimlaneStep> = {},
): SwimlaneStep {
  return {
    id,
    label: `Synthetic step ${id}`,
    laneId: lane,
    stageId: stage,
    variant: null,
    shape: "normal",
    ...extra,
  };
}

const STEPS: SwimlaneStep[] = [
  makeStep("SY-01", "l-1", "s-1", { shape: "start", label: "Receive the loan application" }),
  makeStep("SY-02", "l-1", "s-1", { label: "Give the identity papers" }),
  makeStep("SY-03", "l-2", "s-2", { label: "Check the identity papers" }),
  makeStep("SY-04", "l-2", "s-2", { label: "Record the check in the file" }),
  makeStep("SY-05", "l-3", "s-3", { label: "Approve the loan or send it back" }),
  makeStep("SY-06", "l-3", "s-4", { label: "Sign the signed agreement" }),
  makeStep("SY-07", "l-1", "s-4", { shape: "added", label: "Collect the signed agreement" }),
];

const FLOWS: SwimlaneFlow[] = [
  { from: "SY-01", to: "SY-02", kind: "stated" },
  { from: "SY-02", to: "SY-03", kind: "stated" },
  { from: "SY-03", to: "SY-04", kind: "stated" },
  { from: "SY-04", to: "SY-05", kind: "stated" },
  { from: "SY-05", to: "SY-06", kind: "stated" },
  { from: "SY-06", to: "SY-07", kind: "added" },
  { from: "SY-05", to: "SY-02", kind: "stated" },
];

const INFO: Record<string, SwimlaneStepInfo> = {
  "SY-01": { source: "S1, page 2" },
  "SY-02": { source: "S1, page 3", badges: [{ kind: "handover", label: "H1" }] },
  "SY-03": { source: "S2, page 1", badges: [{ kind: "review" }] },
  "SY-04": { source: "S2, page 2", badges: [{ kind: "open-item", id: "U-01" }] },
  "SY-05": {
    source: "S1, page 9",
    badges: [{ kind: "handover", label: "H2" }, { kind: "edited" }],
  },
  "SY-06": { source: "S3, page 4", badges: [{ kind: "to-check" }] },
  "SY-07": { source: null },
};

interface DemoProps {
  steps?: SwimlaneStep[];
  lanes?: SwimlaneLane[];
  flows?: SwimlaneFlow[];
  mode?: SwimlaneMode;
  drawBackward?: boolean;
  selected?: string | null;
  connectFrom?: { id: string; direction: "next" | "prev" };
  dimmed?: string[];
  rejected?: string[];
  removable?: boolean;
  noSteps?: boolean;
}

/** A small working map: choose a card, press its connect buttons, remove a flow. */
function SwimlaneDemo({
  steps = STEPS,
  lanes = LANES,
  flows: initialFlows = FLOWS,
  mode = "union",
  drawBackward = false,
  selected: initiallySelected = null,
  connectFrom,
  dimmed = [],
  rejected = [],
  removable = false,
}: DemoProps) {
  const [flows, setFlows] = useState(initialFlows);
  const [selected, setSelected] = useState<string | null>(initiallySelected);
  const layout = useMemo(
    () => layoutSwimlane({ stages: STAGES, lanes, steps, flows, mode, drawBackward }),
    [lanes, steps, flows, mode, drawBackward],
  );
  const rejectedIds = useMemo(() => new Set(rejected), [rejected]);
  const startConnect = (id: string, direction: "next" | "prev"): ConnectState =>
    connectTargets(layout, flows, id, direction, rejectedIds);
  const [connect, setConnect] = useState<ConnectState | null>(
    connectFrom ? startConnect(connectFrom.id, connectFrom.direction) : null,
  );
  return (
    <div className={styles.frame}>
      {connect ? (
        <ConnectBar onCancel={() => setConnect(null)}>
          {connectText(connect.sourceId, connect.direction)}
        </ConnectBar>
      ) : null}
      <Swimlane
        label="Synthetic process map"
        layout={layout}
        steps={INFO}
        selectedId={selected}
        dimmedIds={new Set(dimmed)}
        rejectedIds={rejectedIds}
        connect={connect}
        maxHeight={420}
        onSelect={setSelected}
        onConnectStart={(id, direction) => {
          setSelected(id);
          setConnect(startConnect(id, direction));
        }}
        onConnectComplete={(id) => {
          if (connect) {
            const [from, to] =
              connect.direction === "next" ? [connect.sourceId, id] : [id, connect.sourceId];
            setFlows((current) => [...current, { from, to, kind: "added" }]);
          }
          setConnect(null);
        }}
        onConnectCancel={() => setConnect(null)}
        onRemoveFlow={
          removable
            ? (from, to) =>
                setFlows((current) => current.filter((f) => !(f.from === from && f.to === to)))
            : undefined
        }
      />
      <div className={styles.legend}>
        <SwimlaneLegend
          backwardDrawn={layout.edges.filter((edge) => edge.direction === "backward").length}
          backwardListed={layout.backward.length}
          drawBackward={drawBackward}
        />
      </div>
    </div>
  );
}

// ---- Swimlane at scale ----

const SHAPE_OPTIONS = [
  { value: "one-band" as const, label: "One band" },
  { value: "three-bands" as const, label: "Bands" },
];

/** The synthetic data of the V7 checkpoint, with toggles and the measured readout. */
function SwimlaneAtScale() {
  const [shape, setShape] = useState<SyntheticShape>("one-band");
  const [drawBackward, setDrawBackward] = useState(true);
  const [selected, setSelected] = useState<string | null>(null);
  const data = useMemo(() => syntheticSwimlane(shape), [shape]);
  const mode: SwimlaneMode = shape === "one-band" ? "union" : "bands";
  const measured = useMemo(() => {
    const layout = layoutSwimlane({
      stages: data.stages,
      lanes: data.lanes,
      steps: data.steps,
      flows: data.flows,
      mode,
      drawBackward,
    });
    const measure = measureLayout(layout);
    return { layout, measure };
  }, [data, mode, drawBackward]);
  const { layout, measure } = measured;
  const heights = measure.laneHeights.map((lane) => lane.height);
  return (
    <div className={styles.scale}>
      <div className={styles.controls}>
        <SegmentedControl
          label="Bands"
          variant="joined"
          options={SHAPE_OPTIONS}
          value={shape}
          onChange={setShape}
        />
        <Button variant="pill" pressed={drawBackward} onClick={() => setDrawBackward((on) => !on)}>
          Draw backward flows
        </Button>
        <Text small tone="muted">
          Synthetic: invented wording, seeded random flows. A pass here shows how the layout behaves
          on synthetic data, nothing about any real process.
        </Text>
      </div>
      <div className={styles.frame}>
        <Swimlane
          label="Synthetic process map at scale"
          layout={layout}
          steps={data.info}
          selectedId={selected}
          maxHeight={520}
          onSelect={setSelected}
        />
        <div className={styles.legend}>
          <SwimlaneLegend
            backwardDrawn={measure.backwardDrawn}
            backwardListed={measure.backwardListed}
            drawBackward={drawBackward}
          />
        </div>
      </div>
      <DetailList
        items={[
          {
            label: "Mode",
            value: mode === "union" ? "One band (union)" : "Bands, one per variant",
          },
          { label: "Canvas", value: `${measure.canvas.width} by ${measure.canvas.height} px` },
          { label: "Bands", value: layout.bands.length },
          { label: "Lanes", value: heights.length },
          {
            label: "Lane heights",
            value: `${Math.min(...heights)} to ${Math.max(...heights)} px`,
          },
          { label: "Cards", value: measure.cards },
          {
            label: "Cards with a line through the label area",
            value: measure.cardsWithLabelIntersections,
          },
          { label: "Line crossings", value: measure.edgeCrossings },
          { label: "Flows drawn", value: measure.edgesDrawn },
          { label: "Backward flows drawn", value: measure.backwardDrawn },
          { label: "Backward flows listed", value: measure.backwardListed },
          { label: "Flows not placed", value: measure.undrawn },
        ]}
      />
    </div>
  );
}

const CARD_STATES: [string, StepCardState, Partial<Parameters<typeof StepCard>[0]>][] = [
  ["Default (point at it or tab to it to show its connect buttons)", "default", {}],
  [
    "Selected, with its connect buttons shown",
    "selected",
    { badges: [{ kind: "handover", label: "H1" }, { kind: "review" }] },
  ],
  ["Connect source", "source", {}],
  ["Connect target (dashed amber edge)", "target", {}],
  [
    "Unavailable while connecting, with its reason",
    "unavailable",
    { unavailableReason: "Flows run left to right: a flow cannot go back to an earlier stage." },
  ],
];

export const SWIMLANE_ENTRIES: CatalogueEntry[] = [
  {
    id: "stepbadge",
    title: "StepBadge",
    covers: ["StepBadge"],
    description:
      "The small badges on a step card, 12 px, always words: an open item shows its id, a handover shows H1, H2 and so on, and Review, Edited, Rejected and To check say what they are. A screen reader also hears Open item and Handover before the id. On a dimmed card a badge takes muted text, a neutral border and the surface fill. The prototype's solid amber Review is a tint with an amber border here (amber is for borders only).",
    states: [
      {
        name: "Every kind",
        render: () => (
          <div className={styles.row}>
            {EVERY_BADGE.map((badge) => (
              <StepBadge key={badge.kind} badge={badge} />
            ))}
          </div>
        ),
      },
      {
        name: "Dimmed",
        render: () => (
          <div className={styles.row}>
            {EVERY_BADGE.map((badge) => (
              <StepBadge key={badge.kind} badge={badge} dimmed />
            ))}
          </div>
        ),
      },
    ],
  },
  {
    id: "stepcard",
    title: "StepCard",
    covers: ["StepCard", "ConnectPort"],
    description:
      "A step on the process map: a strip with the id and badges, a 62 px box with the label clamped to two lines at 14 px, and the source line, 178 px wide. The box is one button; its accessible name is the whole label with the id, stage, role, flags and source, so nothing the clamp cuts is lost. Two real buttons beside it start connect mode: a 24 px circle in a 44 px hit area, shown on hover, on focus and while selected, and always in the focus order. A start step is a pill; an added step, or one whose role or stage the source does not state, is dashed grey. A dimmed step is muted text on the surface fill with a neutral border, never opacity.",
    states: [
      ...CARD_STATES.map(([name, state, extra]) => ({
        name,
        render: () => (
          <Cell>
            <StepCard {...CARD} state={state} {...extra} />
          </Cell>
        ),
      })),
      {
        name: "Start step, a pill",
        render: () => (
          <Cell>
            <StepCard {...CARD} id="SY-01" label="Receive the loan application" shape="start" />
          </Cell>
        ),
      },
      {
        name: "Added step, dashed grey, not in the source",
        render: () => (
          <Cell>
            <StepCard {...CARD} id="SY-07" shape="added" source={null} />
          </Cell>
        ),
      },
      {
        name: "Role or stage not stated, dashed grey",
        render: () => (
          <Cell>
            <StepCard {...CARD} stage={null} role={null} notStated />
          </Cell>
        ),
      },
      {
        name: "Dimmed by a filter",
        render: () => (
          <Cell>
            <StepCard {...CARD} dimmed badges={[{ kind: "handover", label: "H1" }]} />
          </Cell>
        ),
      },
      {
        name: "Rejected",
        render: () => (
          <Cell>
            <StepCard {...CARD} rejected />
          </Cell>
        ),
      },
      {
        name: "Every badge on one card",
        render: () => (
          <Cell>
            <StepCard {...CARD} badges={EVERY_BADGE} />
          </Cell>
        ),
      },
      {
        name: "A long label, clamped to two lines",
        render: () => (
          <Cell>
            <StepCard {...CARD} label={LONG_LABEL} />
          </Cell>
        ),
      },
      {
        name: "Source not recorded",
        render: () => (
          <Cell>
            <StepCard {...CARD} source={null} />
          </Cell>
        ),
      },
    ],
  },
  {
    id: "connectbar",
    title: "ConnectBar",
    covers: ["ConnectBar"],
    description:
      "The amber band under a card's header while connect mode is on: the bold sentence, the rule in small text and Cancel. It is a status region, so starting connect is announced, and Escape in it cancels.",
    states: [
      {
        name: "Choose the next step",
        render: () => <ConnectBar onCancel={noop}>Choose the step that follows SY-04.</ConnectBar>,
      },
      {
        name: "Choose the previous step",
        render: () => (
          <ConnectBar onCancel={noop}>Choose the step that comes before SY-04.</ConnectBar>
        ),
      },
    ],
  },
  {
    id: "swimlane",
    title: "Swimlane",
    covers: ["Swimlane", "SwimlaneLegend", "RemoveFlowButton"],
    description:
      "The process map: a sticky stage header with a Role cell and a navy cell per stage, lanes striped white and surface tint with the role in bold navy, column lines, an arrow layer and the step cards, scrolling inside its card. A solid blue line with a filled head is a flow the sources give, a dashed purple line with a filled head is a flow a person added, and a dotted line with a hollow head goes back to an earlier stage; the legend names all three. The selected step's arrows get a red remove button each. Connect mode: Tab moves between the steps that can be chosen only, Enter chooses, Escape cancels and returns focus to the step that began it. Everything is placed by layoutSwimlane.",
    states: [
      {
        name: "Stated and added flows, nothing selected",
        render: () => <SwimlaneDemo />,
      },
      {
        name: "A step selected, with its arrows' remove buttons",
        render: () => <SwimlaneDemo selected="SY-03" removable />,
      },
      {
        name: "Backward flows drawn, dotted with a hollow head",
        render: () => <SwimlaneDemo drawBackward />,
      },
      {
        name: "Backward flows not drawn, counted in the legend",
        render: () => <SwimlaneDemo />,
      },
      {
        name: "Connect mode, from SY-03 to a next step",
        render: () => (
          <SwimlaneDemo selected="SY-03" connectFrom={{ id: "SY-03", direction: "next" }} />
        ),
      },
      {
        name: "Dimmed steps and a rejected step",
        render: () => <SwimlaneDemo dimmed={["SY-01", "SY-02", "SY-07"]} rejected={["SY-06"]} />,
      },
      {
        name: "Role and stage not stated, in a trailing lane and column",
        render: () => (
          <SwimlaneDemo
            steps={[
              ...STEPS,
              makeStep("SY-08", null, "s-3", { label: "Tell the applicant" }),
              makeStep("SY-09", "l-2", null, { label: "Keep the file for later" }),
            ]}
          />
        ),
      },
      {
        name: "Bands, one per variant, each with its own stage header",
        render: () => (
          <SwimlaneDemo
            mode="bands"
            lanes={[
              { id: "l-1", name: "Applicant", variant: "Small loan" },
              { id: "l-2", name: "Clerk", variant: "Small loan" },
              { id: "l-3", name: "Officer", variant: "Equipment loan" },
            ]}
            steps={STEPS.map((step, index) => ({
              ...step,
              variant: index < 4 ? "Small loan" : "Equipment loan",
              laneId: index < 4 ? step.laneId : "l-3",
            }))}
            flows={FLOWS.filter((flow) => flow.from < "SY-05" && flow.to < "SY-05")}
          />
        ),
      },
      {
        name: "No steps",
        render: () => <SwimlaneDemo steps={[]} flows={[]} />,
      },
    ],
  },
  {
    id: "swimlane-scale",
    title: "Swimlane at scale",
    covers: [],
    description:
      "The V7 checkpoint data: 90 steps, 24 lanes, 6 stages, one flow per step and 9 flows that go back to an earlier stage (one in ten), seeded and invented, in one band or in three bands of 30 steps and 8 lanes. The readout is what measureLayout counts from the geometry, with no threshold: canvas size, lane heights, cards with a line through their label area (C1), line crossings, and the backward flows drawn and listed.",
    states: [
      {
        name: "Synthetic data, with the mode and backward-flow toggles and the readout",
        render: () => <SwimlaneAtScale />,
      },
    ],
  },
];
