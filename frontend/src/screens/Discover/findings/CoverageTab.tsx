// The Map vs Evidence tab (spec 05 DIS-17, DIS-31, DIS-32, DIS-39; the prototype's coverage list): each
// capability group and capability with a status the backend computed from the evidence units placed
// on it, and under the list "Steps Outside the Map". A selected capability opens its units in the
// right-hand panel. Nothing is typed here and nothing is worked out here.
import { useEffect, useRef, useState } from "react";
import {
  getCoverage,
  getCoverageDetails,
  type CoverageDetails,
  type CoverageState,
} from "../../../api/discoverFindings";
import type { DiscoverState } from "../../../api/discover";
import { DetailsContent, useSidePanel } from "../../../shell";
import {
  Banner,
  Button,
  Chip,
  CoverageList,
  DetailList,
  EmptyState,
  Heading,
  NOT_RECORDED,
  QuoteBox,
  RowButton,
  SectionLabel,
  Stack,
  Text,
  coverageVariant,
} from "../../../ui";
import styles from "./Findings.module.css";
import { useLoaded } from "./useLoaded";

interface CoverageTabProps {
  state: DiscoverState;
  active: boolean;
  /** Open a step on the Process Map, where its Details are. */
  onShowStep: (stepId: string) => void;
}

export function CoverageTab({ state, active, onShowStep }: CoverageTabProps) {
  const { load, retry } = useLoaded(
    (signal) => getCoverage(state.initiative_id, signal),
    state.initiative_id,
    "Map vs Evidence could not be loaded.",
  );
  if (load.status === "loading") return <Text>Loading Map vs Evidence.</Text>;
  if (load.status === "error") {
    return (
      <Banner
        variant="error"
        title="Map vs Evidence could not be loaded"
        action={<Button onClick={retry}>Retry</Button>}
      >
        {load.message}
      </Banner>
    );
  }
  const coverage = load.value;
  if (!coverage.has_map) {
    return (
      <EmptyState icon="frame" title="There is no capability map yet" description={coverage.note} />
    );
  }
  return (
    <CoverageBody
      initiativeId={state.initiative_id}
      coverage={coverage}
      active={active}
      onShowStep={onShowStep}
    />
  );
}

function CoverageBody({
  initiativeId,
  coverage,
  active,
  onShowStep,
}: {
  initiativeId: string;
  coverage: CoverageState;
  active: boolean;
  onShowStep: (stepId: string) => void;
}) {
  const side = useSidePanel();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const rows = coverage.groups.flatMap((group) => group.rows);
  const selected = rows.find((row) => row.id === selectedId) ?? null;

  const openDetails = side?.openDetails;
  const closeDetails = side?.closeDetails;
  const panel = side?.panel;
  useEffect(() => {
    if (active && selected) openDetails?.({ chip: selected.number, heading: selected.name });
  }, [active, selected, openDetails]);
  useEffect(() => {
    if (!active) closeDetails?.();
  }, [active, closeDetails]);
  const wasOpen = useRef(false);
  useEffect(() => {
    if (!active) {
      wasOpen.current = false;
      return;
    }
    if (panel === "details") wasOpen.current = true;
    else if (panel === "closed" && wasOpen.current) {
      wasOpen.current = false;
      setSelectedId(null);
    }
  }, [active, panel]);

  return (
    <div className={styles.area}>
      <section className={styles.frame} aria-label="Map against evidence">
        <div className={`${styles.body} ${styles.padded}`}>
          <CoverageList
            groups={coverage.groups}
            selectedId={selectedId}
            onSelect={(id) => setSelectedId(id)}
          />
          <div className={styles.section}>
            <Heading level={2} small>
              Steps Outside the Map
            </Heading>
          </div>
          {coverage.outside === null ? (
            <Text tone="muted">
              Not recorded. Which steps lie outside the map is worked out once the steps are linked
              to the capability map.
            </Text>
          ) : coverage.outside.length === 0 ? (
            <Text tone="muted">None. Every step lines up with a capability.</Text>
          ) : (
            <ul className={styles.list}>
              {coverage.outside.map((step) => (
                <li key={step.id}>
                  <RowButton
                    title={`${step.id} ${step.label}`}
                    description="Outside the Map"
                    lead={<Chip variant="red">Outside the Map</Chip>}
                    onClick={() => onShowStep(step.id)}
                  />
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>
      <Text small>{coverage.note}</Text>
      {active ? (
        <DetailsContent>
          {selected === null ? (
            <Text tone="muted">
              Select a step, a capability or an open item to see its source, quote and checks.
            </Text>
          ) : (
            <CapabilityPanel
              key={selected.id}
              initiativeId={initiativeId}
              nodeId={selected.id}
              onShowStep={onShowStep}
            />
          )}
        </DetailsContent>
      ) : null}
    </div>
  );
}

function CapabilityPanel({
  initiativeId,
  nodeId,
  onShowStep,
}: {
  initiativeId: string;
  nodeId: string;
  onShowStep: (stepId: string) => void;
}) {
  const { load, retry } = useLoaded<CoverageDetails>(
    (signal) => getCoverageDetails(initiativeId, nodeId, signal),
    `${initiativeId}/${nodeId}`,
    "The capability could not be loaded.",
  );
  if (load.status === "loading") return <Text>Loading the capability.</Text>;
  if (load.status === "error") {
    return (
      <Banner
        variant="error"
        title="The capability could not be loaded"
        action={<Button onClick={retry}>Retry</Button>}
      >
        {load.message}
      </Banner>
    );
  }
  const details = load.value;
  return (
    <Stack gap="3">
      <SectionLabel first>Where It Sits</SectionLabel>
      <Text>{details.path}</Text>
      <SectionLabel>Coverage</SectionLabel>
      <div>
        {details.status === null ? (
          <Chip variant="neutral">{NOT_RECORDED}</Chip>
        ) : (
          <Chip variant={coverageVariant(details.status)}>{details.status}</Chip>
        )}
      </div>
      <Text>{details.text}</Text>
      <SectionLabel>Evidence Units ({details.units.length})</SectionLabel>
      {details.units.length === 0 ? (
        <Text tone="muted">No evidence unit is placed on this capability.</Text>
      ) : (
        <ul className={styles.list}>
          {details.units.map((unit) => (
            <li key={unit.id} className={styles.stack}>
              <QuoteBox>{unit.quote === "" ? NOT_RECORDED : unit.quote}</QuoteBox>
              <span className={styles.inline}>
                <span className={styles.foot}>
                  {[unit.id, unit.source_id, unit.location]
                    .map((part) => (part === "" ? NOT_RECORDED : part))
                    .join(", ")}
                </span>
                {unit.awaiting_check ? <Chip variant="amber">Page check pending</Chip> : null}
              </span>
            </li>
          ))}
        </ul>
      )}
      {details.placed_on_l4.length > 0 ? (
        <>
          <SectionLabel>Also Placed On</SectionLabel>
          <DetailList
            items={details.placed_on_l4.map((name) => ({ label: "Level 4", value: name }))}
          />
        </>
      ) : null}
      <SectionLabel>Steps That Support It</SectionLabel>
      {details.steps === null ? (
        <Text tone="muted">Not recorded. The steps of this initiative cite no evidence units.</Text>
      ) : details.steps.length === 0 ? (
        <Text tone="muted">No step rests on these units.</Text>
      ) : (
        <ul className={styles.list}>
          {details.steps.map((step) => (
            <li key={step.id}>
              <Button variant="tertiary" onClick={() => onShowStep(step.id)}>
                {step.id} {step.label}
              </Button>
            </li>
          ))}
        </ul>
      )}
    </Stack>
  );
}
