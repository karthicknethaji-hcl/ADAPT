// The Process Map tab of the findings screen (spec 05 DIS-10 to DIS-19; M5 plan sections 2 and 4; the
// prototype's process card): a card with a three-way switch (Swimlane, Control Points, Handovers),
// the Variant select, Needs Review, Review Next and Add Step; under it the map, or a table; and the
// legend. The map is drawn by the layout engine from the stored findings. A selected step opens its
// Details in the right-hand panel; Add Step opens its form there; the round buttons on a step start
// connect mode, which the connect bar announces and which keyboard and mouse both finish.
//
// A change is made through the backend and the state is read again, so the counts, the handovers and
// the Needs Review number on screen are always the stored ones. Once the baseline is approved the map
// can be looked at but not changed: the note at the top says why and how to open the next version.
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { ApiError, type DiscoverState } from "../../api/discover";
import { connectSteps, disconnectSteps, type StepDetails } from "../../api/discoverMap";
import { DetailsContent, useSidePanel } from "../../shell";
import {
  Banner,
  Button,
  ConfirmDialog,
  Cluster,
  ConnectBar,
  Field,
  Select,
  SegmentedControl,
  Swimlane,
  SwimlaneLegend,
  Text,
  connectTargets,
  connectText,
  layoutSwimlane,
  useToast,
  type ConnectDirection,
  type ConnectState,
} from "../../ui";
import { nextVersion } from "../Frame/frameModel";
import { AddStepForm } from "./details/AddStepForm";
import type { FlowPair } from "./details/FlowSection";
import { StepDetailsPanel } from "./details/StepDetailsPanel";
import styles from "./ProcessMap.module.css";
import { ControlPointsTable, HandoversTable } from "./ProcessTables";
import {
  ALL_VARIANTS,
  frozenReason,
  frozenText,
  layoutInput,
  legendLead,
  legendTail,
  nextToReview,
  NO_VARIANT_NAMED,
  PROCESS_VIEWS,
  rejectedIds,
  reviewOrder,
  stepInfo,
  variantOfValue,
  variantOptions,
  type ProcessView,
} from "./processMapModel";

const reasonOf = (error: unknown, fallback: string): string => {
  if (error instanceof ApiError) return error.detail ?? error.message;
  return error instanceof Error ? error.message : fallback;
};

interface ProcessMapTabProps {
  state: DiscoverState;
  /** A change was kept: read the state again. */
  onChanged: () => Promise<void>;
  /** Open version 0.2 of an approved baseline. Rejects with the backend's refusal. */
  onOpenNextVersion: () => Promise<void>;
  /** The chosen step. The findings screen holds it, so Refine's scope follows it and it is still
   * chosen when the person comes back to this tab. */
  selectedId: string | null;
  setSelectedId: (stepId: string | null) => void;
  /** Whether this tab is the one on screen. The tab stays mounted while hidden: its view, variant,
   * filter and chosen step are kept, and its Details panel is closed while it is away. */
  active: boolean;
}

export function ProcessMapTab({
  state,
  onChanged,
  onOpenNextVersion,
  selectedId,
  setSelectedId,
  active,
}: ProcessMapTabProps) {
  const findings = state.findings;
  if (findings === null) {
    return <Text>The Process Map has no findings to show yet.</Text>;
  }
  return (
    <MapBody
      state={state}
      findings={findings}
      onChanged={onChanged}
      onOpenNextVersion={onOpenNextVersion}
      selectedId={selectedId}
      setSelectedId={setSelectedId}
      active={active}
    />
  );
}

interface MapBodyProps extends ProcessMapTabProps {
  findings: NonNullable<DiscoverState["findings"]>;
}

function MapBody({
  state,
  findings,
  onChanged,
  onOpenNextVersion,
  selectedId,
  setSelectedId,
  active,
}: MapBodyProps) {
  const initiativeId = state.initiative_id;
  const toast = useToast();
  const side = useSidePanel();
  const frozen = state.phase.approved;
  const nextLabel = nextVersion(state.approval.version);

  const [view, setView] = useState<ProcessView>("swim");
  const [choice, setChoice] = useState(ALL_VARIANTS);
  const [onlyReview, setOnlyReview] = useState(false);
  const [reveal, setReveal] = useState<{ stepId: string } | null>(null);
  const [adding, setAdding] = useState(false);
  const [connect, setConnect] = useState<{ sourceId: string; direction: ConnectDirection } | null>(
    null,
  );
  const [problem, setProblem] = useState<{ title: string; text: string } | null>(null);
  const [removeRequest, setRemoveRequest] = useState<FlowPair | null>(null);
  const [asking, setAsking] = useState(false);
  const [opening, setOpening] = useState(false);

  const variantNoteId = useId();
  const noVariants = findings.variants.length === 0;
  const variant = variantOfValue(choice);
  const options = useMemo(() => variantOptions(findings), [findings]);
  // A chosen variant that is no longer in the data (a new state) falls back to all variants.
  const chosenValid = options.some((option) => option.value === choice);
  const shownVariant = chosenValid ? variant : undefined;

  const input = useMemo(() => layoutInput(findings, shownVariant), [findings, shownVariant]);
  const layout = useMemo(() => layoutSwimlane(input), [input]);
  // Review Next runs over every band, so the order is read from the all-variants layout.
  const everything = useMemo(
    () => (shownVariant === undefined ? layout : layoutSwimlane(layoutInput(findings, undefined))),
    [findings, layout, shownVariant],
  );
  const order = useMemo(() => reviewOrder(everything, findings), [everything, findings]);
  const info = useMemo(() => stepInfo(findings), [findings]);
  const rejected = useMemo(() => rejectedIds(findings), [findings]);
  const dimmed = useMemo(
    () =>
      onlyReview
        ? new Set(findings.steps.filter((step) => !order.includes(step.id)).map((step) => step.id))
        : undefined,
    [onlyReview, findings, order],
  );
  const connectState: ConnectState | null = useMemo(
    () =>
      connect === null
        ? null
        : connectTargets(layout, input.flows, connect.sourceId, connect.direction, rejected),
    [connect, layout, input.flows, rejected],
  );
  // A step that is gone from the data (a new version) counts as not selected.
  const selected = findings.steps.find((step) => step.id === selectedId) ?? null;

  // --- the right-hand panel -----------------------------------------------------------------

  const openDetails = side?.openDetails;
  const panel = side?.panel;
  const closeDetails = side?.closeDetails;
  useEffect(() => {
    if (!active || panel !== "details") return;
    if (adding) openDetails?.({ heading: "Add a Step" });
    else if (selected) openDetails?.({ chip: selected.id, heading: selected.label });
  }, [active, panel, adding, selected, openDetails]);

  // Closing the panel puts the selection away, so no step stays marked with nothing beside it. While
  // this tab is hidden the panel is closed on purpose and the selection is kept for the way back.
  const wasDetails = useRef(false);
  useEffect(() => {
    if (!active) {
      wasDetails.current = false;
      return;
    }
    if (panel === "details") wasDetails.current = true;
    else if (panel === "closed" && wasDetails.current) {
      wasDetails.current = false;
      setSelectedId(null);
      setAdding(false);
      setConnect(null);
    }
  }, [active, panel, setSelectedId]);

  // Going to another tab closes this one's Details panel, the Add Step form and any connect in
  // progress; the chosen step, the view, the variant and the filter stay.
  const [wasActive, setWasActive] = useState(active);
  if (wasActive !== active) {
    setWasActive(active);
    if (!active) {
      setConnect(null);
      setAdding(false);
    }
  }
  useEffect(() => {
    if (!active) closeDetails?.();
  }, [active, closeDetails]);

  // The panel of a step that is gone is closed.
  const gone = selectedId !== null && selected === null && !adding;
  useEffect(() => {
    if (gone) closeDetails?.();
  }, [gone, closeDetails]);

  // After a step is added the form is gone and the panel shows the new step: focus goes to the panel
  // (as it does when Review Next opens it), or it would fall to the page and a keyboard user would
  // start again from the top (found in the M5 end-to-end check).
  const focusPanelOnSelect = useRef(false);
  const panelSlot = side?.slot ?? null;
  useEffect(() => {
    if (!focusPanelOnSelect.current || !selected || adding) return;
    focusPanelOnSelect.current = false;
    panelSlot?.closest("aside")?.focus({ preventScroll: true });
  }, [selected, adding, panelSlot]);

  const select = (stepId: string, bringIntoView = false) => {
    setSelectedId(stepId);
    if (bringIntoView) setReveal({ stepId });
    setAdding(false);
    setRemoveRequest(null);
    const step = findings.steps.find((candidate) => candidate.id === stepId);
    if (step) openDetails?.({ chip: step.id, heading: step.label });
  };

  const openAdd = () => {
    setAdding(true);
    setConnect(null);
    openDetails?.({ heading: "Add a Step" });
  };

  const closeAdd = () => {
    setAdding(false);
    if (selected) openDetails?.({ chip: selected.id, heading: selected.label });
    else closeDetails?.();
  };

  // --- view, variant, review -----------------------------------------------------------------

  const changeView = (next: ProcessView) => {
    setView(next);
    setConnect(null);
  };

  const changeVariant = (value: string) => {
    setChoice(value);
    setConnect(null);
  };

  const reviewNext = () => {
    const target = nextToReview(order, selectedId);
    if (target === null) return;
    const step = findings.steps.find((candidate) => candidate.id === target);
    // A step in another variant: all variants are shown, so the step is on screen.
    if (shownVariant !== undefined && step && step.variant !== shownVariant) {
      setChoice(ALL_VARIANTS);
    }
    select(target, true);
  };

  // --- connect mode -------------------------------------------------------------------------

  const startConnect = (stepId: string, direction: ConnectDirection) => {
    if (frozen) return;
    setProblem(null);
    setSelectedId(stepId);
    setAdding(false);
    setConnect({ sourceId: stepId, direction });
  };

  const completeConnect = async (targetId: string) => {
    if (connect === null) return;
    const { sourceId, direction } = connect;
    const [from, to] = direction === "next" ? [sourceId, targetId] : [targetId, sourceId];
    setConnect(null);
    setProblem(null);
    try {
      await connectSteps(initiativeId, from, to);
      await onChanged();
      toast.show({ message: `Connected ${from} to ${to}.` });
    } catch (failure: unknown) {
      setProblem({
        title: "The flow was not added",
        text: reasonOf(failure, "The two steps were not connected."),
      });
    }
  };

  // The red x on the map: a flow a person added goes at once; one the sources state asks its reason
  // in the Details panel, where the reason field is.
  const removeFromMap = async (from: string, to: string) => {
    const flow = findings.flows.find(
      (candidate) => candidate.from_id === from && candidate.to_id === to && !candidate.removed,
    );
    if (flow?.kind === "added") {
      try {
        await disconnectSteps(initiativeId, from, to);
        await onChanged();
        toast.show({ message: `Removed the flow from ${from} to ${to}.` });
      } catch (failure: unknown) {
        setProblem({
          title: "The flow was not removed",
          text: reasonOf(failure, "The flow was not removed."),
        });
      }
      return;
    }
    setRemoveRequest({ from, to });
    if (selected) openDetails?.({ chip: selected.id, heading: selected.label });
  };

  const openNext = async () => {
    setAsking(false);
    setOpening(true);
    try {
      await onOpenNextVersion();
    } catch (failure: unknown) {
      setProblem({
        title: `Version ${nextLabel} was not opened`,
        text: reasonOf(failure, "The next version could not be opened."),
      });
    } finally {
      setOpening(false);
    }
  };

  const swim = view === "swim";
  const noSteps = findings.steps.length === 0;

  return (
    <div className={styles.mapArea}>
      {frozen ? (
        <Banner
          variant="info"
          lead="Baseline approved."
          action={
            <Cluster gap="3">
              <Button variant="secondary" disabled={opening} onClick={() => setAsking(true)}>
                Open Version {nextLabel}
              </Button>
            </Cluster>
          }
        >
          {frozenText(state.approval)} To change the map, open version {nextLabel}.
        </Banner>
      ) : null}
      {problem ? (
        <Banner variant="error" title={problem.title} onDismiss={() => setProblem(null)}>
          {problem.text}
        </Banner>
      ) : null}

      <section className={styles.frame} aria-label="As-is process">
        <div className={styles.head}>
          <SegmentedControl
            variant="joined"
            label="Process view"
            options={[...PROCESS_VIEWS]}
            value={view}
            onChange={changeView}
          />
          <div className={styles.variant}>
            <Field label="Variant" labelHidden>
              {(control) => (
                <Select
                  {...control}
                  aria-describedby={noVariants ? variantNoteId : control["aria-describedby"]}
                  disabled={noVariants}
                  value={chosenValid ? choice : ALL_VARIANTS}
                  onChange={(event) => changeVariant(event.target.value)}
                  options={options}
                />
              )}
            </Field>
          </div>
          {noVariants ? (
            <Text small tone="muted" id={variantNoteId}>
              {NO_VARIANT_NAMED}
            </Text>
          ) : null}
          <span className={styles.spacer} />
          {swim ? (
            <>
              <Button
                variant="pill"
                pressed={onlyReview}
                onClick={() => setOnlyReview((on) => !on)}
              >
                Needs Review ({findings.needs_review})
              </Button>
              <Button variant="secondary" disabled={order.length === 0} onClick={reviewNext}>
                Review Next
              </Button>
            </>
          ) : null}
          <Button variant="secondary" disabled={frozen} onClick={openAdd}>
            Add Step
          </Button>
        </div>
        {connect !== null ? (
          <ConnectBar onCancel={() => setConnect(null)}>
            {connectText(connect.sourceId, connect.direction)}
          </ConnectBar>
        ) : null}
        <div className={styles.body}>
          {swim ? (
            noSteps ? (
              <Text>No steps were found in the documents.</Text>
            ) : (
              <Swimlane
                fill
                label="Process map, swimlane"
                layout={layout}
                steps={info}
                selectedId={selectedId}
                reveal={reveal}
                dimmedIds={dimmed}
                rejectedIds={rejected}
                connect={connectState}
                readOnly={frozen}
                onSelect={select}
                onConnectStart={startConnect}
                onConnectComplete={(id) => void completeConnect(id)}
                onConnectCancel={() => setConnect(null)}
                onRemoveFlow={frozen ? undefined : (from, to) => void removeFromMap(from, to)}
              />
            )
          ) : view === "control" ? (
            <ControlPointsTable
              findings={findings}
              variant={shownVariant}
              selectedId={selectedId}
              onSelect={select}
            />
          ) : (
            <HandoversTable
              findings={findings}
              variant={shownVariant}
              selectedId={selectedId}
              onSelect={select}
            />
          )}
        </div>
      </section>

      {swim ? (
        <div className={styles.legend}>
          <SwimlaneLegend
            lead={legendLead(findings, shownVariant)}
            backwardDrawn={0}
            backwardListed={layout.backward.length}
            drawBackward={false}
          >
            {legendTail(findings, layout)}
          </SwimlaneLegend>
        </div>
      ) : null}

      <ConfirmDialog
        open={asking}
        title={`Open version ${nextLabel}?`}
        effect={`This opens version ${nextLabel}. The frozen version ${state.phase.version} stays as it is.`}
        confirmVariant="primary"
        canUndo={false}
        confirmLabel={`Open Version ${nextLabel}`}
        onCancel={() => setAsking(false)}
        onConfirm={() => void openNext()}
      />

      {active ? (
        <DetailsContent>
          {adding ? (
            <AddStepForm
              initiativeId={initiativeId}
              findings={findings}
              variant={shownVariant}
              onCancel={closeAdd}
              onAdded={(details: StepDetails) => {
                setAdding(false);
                void onChanged().then(() => {
                  focusPanelOnSelect.current = true;
                  select(details.id);
                  toast.show({ message: `Added ${details.id}. The change is logged.` });
                });
              }}
            />
          ) : selected ? (
            <StepDetailsPanel
              key={selected.id}
              initiativeId={initiativeId}
              stepId={selected.id}
              findings={findings}
              version={state}
              locked={frozen}
              frozenReason={frozenReason(state.approval.version)}
              removeRequest={removeRequest}
              onRequestDone={() => setRemoveRequest(null)}
              onSelect={(stepId) => select(stepId, true)}
              onConnect={startConnect}
              onChanged={onChanged}
            />
          ) : null}
        </DetailsContent>
      ) : null}
    </div>
  );
}
