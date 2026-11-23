// The Overview of an initiative (spec 07 OVW-01 to OVW-06; prototype `07-overview`): at the left the
// title, the next-action card and the Pipeline; at the right what is in the initiative, what needs a
// decision and the recent activity. The phase states and the next action are Home's own: the backend
// derives them once for both screens.
import { useCallback } from "react";
import { useNavigate, useOutletContext } from "react-router";
import type { HomeEntry } from "../../api/client";
import { getOverview, type OverviewState } from "../../api/deliverables";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { useHelp } from "../../shell/useHelp";
import { whenText } from "../Discover/details/detailsModel";
import { REFERENCE_HANDLING_NOTE } from "../Home/EntryNotice";
import { LoadGate } from "../Initiative/LoadGate";
import { useLoaded } from "../Initiative/useLoaded";
import {
  ActivityList,
  Badge,
  Banner,
  Button,
  Columns,
  DecisionList,
  DetailList,
  Heading,
  NextActionCard,
  Page,
  PageHeader,
  Panel,
  Pipeline,
  Stack,
} from "../../ui";
import { OVERVIEW_HELP } from "./help";

const NOT_RECORDED = "Not recorded";

/** Keyed by the initiative, so opening another one never shows the first one's state under it. */
export function OverviewPage() {
  const entry = useOutletContext<HomeEntry>();
  return <OverviewBody key={entry.id} entry={entry} />;
}

function OverviewBody({ entry }: { entry: HomeEntry }) {
  useDocumentTitle(`Overview - ${entry.name}`);
  useHelp(OVERVIEW_HELP);
  const load = useCallback(
    (signal: AbortSignal) => getOverview(entry.id, signal),
    // an updated initiative (a change made elsewhere) reads the state again
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [entry.id, entry.updated_at],
  );
  const { state, retry } = useLoaded(load, "The Overview could not be loaded.");
  return (
    <LoadGate
      state={state}
      retry={retry}
      loading="Loading the Overview…"
      failed="The Overview could not be loaded"
    >
      {(overview) => <OverviewScreen overview={overview} />}
    </LoadGate>
  );
}

function OverviewScreen({ overview }: { overview: OverviewState }) {
  const navigate = useNavigate();
  const go = (path: string) => void navigate(`/initiatives/${overview.initiative_id}/${path}`);
  return (
    <Page>
      <Columns
        proportion="wide"
        main={
          <Stack gap="4">
            <PageHeader
              title={overview.name}
              description="Everything for this discovery initiative lives here."
              badges={
                overview.badge || overview.live ? (
                  <>
                    {overview.badge ? <Badge kind={overview.badge} /> : null}
                    {overview.live ? <Badge kind="live" /> : null}
                  </>
                ) : undefined
              }
            />
            {overview.badge === "reference" ? (
              <Banner variant="info">{REFERENCE_HANDLING_NOTE}</Banner>
            ) : null}
            <NextActionCard
              title={overview.next_action.title}
              body={overview.next_action.body}
              action={
                <Button onClick={() => go(overview.next_action.path)}>
                  {overview.next_action.button}
                </Button>
              }
            />
            <section aria-labelledby="pipeline-heading">
              <Stack gap="2">
                <Heading level={2} id="pipeline-heading">
                  Pipeline
                </Heading>
                <Pipeline
                  label="Pipeline of this initiative"
                  steps={overview.pipeline}
                  onOpen={(step) => go(overview.pipeline[step.number - 1]?.path ?? "overview")}
                />
              </Stack>
            </section>
          </Stack>
        }
        side={
          <Stack gap="4">
            <Panel title="In This Initiative">
              <DetailList
                items={overview.counts.map((line) => ({
                  label: line.label,
                  value: line.value ?? NOT_RECORDED,
                }))}
              />
            </Panel>
            <Panel title="Needs Your Decision">
              <DecisionList
                label="Decisions waiting"
                empty="Nothing needs you right now"
                notEvaluated={overview.not_evaluated}
                items={overview.decisions.map((decision) => ({
                  text: decision.text,
                  onOpen: () => go(decision.path),
                }))}
              />
            </Panel>
            <Panel title="Recent Activity">
              <ActivityList
                label="Recent activity"
                empty="No activity yet"
                items={overview.activity.map((item) => ({
                  text: item.text,
                  at: item.at,
                  when: whenText(item.at),
                }))}
              />
            </Panel>
          </Stack>
        }
      />
    </Page>
  );
}
