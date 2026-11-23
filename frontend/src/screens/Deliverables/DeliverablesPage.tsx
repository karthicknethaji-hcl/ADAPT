// Deliverables (spec 07 DLV-01 to DLV-08; prototype `07-deliverables`): everything the initiative has
// produced, in one table grouped by phase, with a search, a phase filter, Open and Download. The
// status of each row is read from what is recorded; a row not created says so and says why Download is
// off. The page title is the 26 px one the prototype gives this screen.
import { useCallback } from "react";
import { useMemo, useState } from "react";
import { useNavigate, useOutletContext } from "react-router";
import type { HomeEntry } from "../../api/client";
import {
  getDeliverables,
  type DeliverableRow,
  type DeliverablesState,
} from "../../api/deliverables";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { useHelp } from "../../shell/useHelp";
import { REFERENCE_HANDLING_NOTE } from "../Home/EntryNotice";
import { LoadGate } from "../Initiative/LoadGate";
import { useLoaded } from "../Initiative/useLoaded";
import {
  Badge,
  Banner,
  Button,
  EmptyState,
  FilterBar,
  GroupedTable,
  Page,
  PageHeader,
  Stack,
  Text,
} from "../../ui";
import { deliverableColumns } from "./deliverableColumns";
import { useDownloader } from "./useDownloads";
import {
  ALL_PHASES,
  downloadable,
  groupRows,
  PHASE_OPTIONS,
  summaryText,
} from "./deliverablesModel";
import { DELIVERABLES_HELP } from "./help";

/** Keyed by the initiative, so opening another one never shows the first one's rows under it. */
export function DeliverablesPage() {
  const entry = useOutletContext<HomeEntry>();
  return <DeliverablesBody key={entry.id} entry={entry} />;
}

function DeliverablesBody({ entry }: { entry: HomeEntry }) {
  useDocumentTitle(`Deliverables - ${entry.name}`);
  useHelp(DELIVERABLES_HELP);
  const load = useCallback(
    (signal: AbortSignal) => getDeliverables(entry.id, signal),
    // an updated initiative (a change made elsewhere) reads the state again
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [entry.id, entry.updated_at],
  );
  const { state, retry } = useLoaded(load, "The deliverables could not be loaded.");
  return (
    <LoadGate
      state={state}
      retry={retry}
      loading="Loading the deliverables…"
      failed="The deliverables could not be loaded"
    >
      {(deliverables) => <DeliverablesScreen deliverables={deliverables} />}
    </LoadGate>
  );
}

function DeliverablesScreen({ deliverables }: { deliverables: DeliverablesState }) {
  const navigate = useNavigate();
  const downloader = useDownloader(deliverables.initiative_id);
  const [search, setSearch] = useState("");
  const [phase, setPhase] = useState(ALL_PHASES);
  const groups = useMemo(
    () => groupRows(deliverables.rows, search, phase),
    [deliverables.rows, search, phase],
  );
  const shown = groups.reduce((sum, group) => sum + group.rows.length, 0);
  const columns = useMemo(
    () =>
      deliverableColumns({
        onOpen: (row: DeliverableRow) =>
          void navigate(`/initiatives/${deliverables.initiative_id}/${row.open_path}`),
        onDownload: (row: DeliverableRow, format: string) => downloader.one(row, format),
      }),
    [navigate, deliverables.initiative_id, downloader],
  );
  const canDownloadAll = downloadable(deliverables.rows).length > 0;
  return (
    <Page>
      <PageHeader
        large
        title="Deliverables"
        description="Everything generated in this initiative, across all phases."
        badges={
          deliverables.badge || deliverables.live ? (
            <>
              {deliverables.badge ? <Badge kind={deliverables.badge} /> : null}
              {deliverables.live ? <Badge kind="live" /> : null}
            </>
          ) : undefined
        }
        actions={
          <Button
            variant="secondary"
            disabled={!canDownloadAll}
            onClick={downloader.all}
            aria-describedby={canDownloadAll ? undefined : "download-all-reason"}
          >
            Download All
          </Button>
        }
      />
      {deliverables.badge === "reference" ? (
        <Banner variant="info">{REFERENCE_HANDLING_NOTE}</Banner>
      ) : null}
      <Stack gap="2">
        <FilterBar
          search={{ label: "Search deliverables", value: search, onChange: setSearch }}
          selects={[
            { label: "Filter by phase", value: phase, options: PHASE_OPTIONS, onChange: setPhase },
          ]}
          summary={summaryText(deliverables.rows, shown)}
        />
        {canDownloadAll ? null : (
          <Text small id="download-all-reason">
            Download All needs a deliverable that is ready and has a download format in this
            version.
          </Text>
        )}
      </Stack>
      <GroupedTable
        caption="Deliverables by phase"
        columns={columns}
        groups={groups}
        rowKey={(row) => row.key}
        empty={<EmptyState description="Nothing matches. Clear the search or the phase filter." />}
      />
      <Text small>{deliverables.layer}.</Text>
    </Page>
  );
}
