// Deliver (spec 07 RDM-01 to RDM-04; prototype `07-deliver`): the preview of the roadmap and features
// view, labelled Upcoming in a Future Release. Now, Next and Later hold cards from the requirements by
// their recorded disposition; a requirement with none is in its own column, never defaulted to Later.
// The Release Plan reads Not recorded for dates and owners. Nothing here saves.
import { useCallback } from "react";
import { useNavigate, useOutletContext } from "react-router";
import type { HomeEntry } from "../../api/client";
import { getDeliver, type DeliverState } from "../../api/deliverables";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { useHelp } from "../../shell/useHelp";
import { REFERENCE_HANDLING_NOTE } from "../Home/EntryNotice";
import { LoadGate } from "../Initiative/LoadGate";
import { useLoaded } from "../Initiative/useLoaded";
import {
  Badge,
  Banner,
  Button,
  Chip,
  DetailList,
  Dock,
  Grid,
  PageHeader,
  Panel,
  RoadmapColumn,
  ScreenFrame,
  Stack,
  Text,
} from "../../ui";
import { DELIVER_HELP } from "./help";

const NOT_RECORDED = "Not recorded";

export function DeliverPage() {
  const entry = useOutletContext<HomeEntry>();
  return <DeliverBody key={entry.id} entry={entry} />;
}

function DeliverBody({ entry }: { entry: HomeEntry }) {
  useDocumentTitle(`Deliver - ${entry.name}`);
  useHelp(DELIVER_HELP);
  const load = useCallback(
    (signal: AbortSignal) => getDeliver(entry.id, signal),
    // an updated initiative (a change made elsewhere) reads the state again
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [entry.id, entry.updated_at],
  );
  const { state, retry } = useLoaded(load, "The Deliver page could not be loaded.");
  return (
    <LoadGate
      state={state}
      retry={retry}
      loading="Loading the Deliver page…"
      failed="The Deliver page could not be loaded"
    >
      {(deliver) => <DeliverScreen deliver={deliver} />}
    </LoadGate>
  );
}

function DeliverScreen({ deliver }: { deliver: DeliverState }) {
  const navigate = useNavigate();
  return (
    <ScreenFrame
      dock={
        <Dock
          hint="Deliver is upcoming in a future release."
          action={
            <Button
              onClick={() => void navigate(`/initiatives/${deliver.initiative_id}/deliverables`)}
            >
              View Deliverables
            </Button>
          }
        />
      }
    >
      <Stack gap="3">
        <PageHeader
          title="Deliver"
          badges={
            <>
              <Chip variant="purple">Upcoming in a Future Release</Chip>
              {deliver.badge ? <Badge kind={deliver.badge} /> : null}
              {deliver.live ? <Badge kind="live" /> : null}
            </>
          }
        />
        {deliver.badge === "reference" ? (
          <Banner variant="info">{REFERENCE_HANDLING_NOTE}</Banner>
        ) : null}
        <Banner variant="upcoming" icon="none">
          {deliver.banner}
        </Banner>
        <Text small>{deliver.mapping_note}</Text>
        <Grid gap="3" aria-label="Now, Next and Later">
          {deliver.columns
            .filter((column) => column.key !== "unplaced" || column.cards.length > 0)
            .map((column) => (
              <RoadmapColumn
                key={column.key}
                title={column.title}
                sub={column.sub}
                cards={column.cards}
                cardChip="Illustrative"
                empty={
                  deliver.from_requirements
                    ? "No requirement sits here."
                    : "No requirement has a recorded disposition yet."
                }
              />
            ))}
        </Grid>
        <Panel title="Release Plan">
          <DetailList
            wide
            items={deliver.release_plan.map((line) => ({
              label: line.label,
              value: line.value ?? NOT_RECORDED,
            }))}
          />
        </Panel>
      </Stack>
    </ScreenFrame>
  );
}
