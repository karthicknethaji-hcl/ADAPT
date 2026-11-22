// Decide (spec 07 DCD-01 to DCD-05; prototype `07-decide`): the preview of the business case template,
// labelled Upcoming in a Future Release. Nothing on it saves and nothing is generated: cost and
// benefits read Not recorded, and what is pulled in from earlier phases is counted from what is stored.
import { useCallback } from "react";
import { useNavigate, useOutletContext } from "react-router";
import type { HomeEntry } from "../../api/client";
import { getDecide, type DecideState } from "../../api/deliverables";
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
  Columns,
  DetailList,
  Dock,
  FormPage,
  Heading,
  PageHeader,
  Panel,
  ScreenFrame,
  Stack,
  TemplateList,
  Text,
} from "../../ui";
import { DECIDE_HELP } from "./help";

const NOT_RECORDED = "Not recorded";

export function DecidePage() {
  const entry = useOutletContext<HomeEntry>();
  return <DecideBody key={entry.id} entry={entry} />;
}

function DecideBody({ entry }: { entry: HomeEntry }) {
  useDocumentTitle(`Decide - ${entry.name}`);
  useHelp(DECIDE_HELP);
  const load = useCallback(
    (signal: AbortSignal) => getDecide(entry.id, signal),
    // an updated initiative (a change made elsewhere) reads the state again
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [entry.id, entry.updated_at],
  );
  const { state, retry } = useLoaded(load, "The Decide page could not be loaded.");
  return (
    <LoadGate
      state={state}
      retry={retry}
      loading="Loading the Decide page…"
      failed="The Decide page could not be loaded"
    >
      {(decide) => <DecideScreen decide={decide} />}
    </LoadGate>
  );
}

function DecideScreen({ decide }: { decide: DecideState }) {
  const navigate = useNavigate();
  return (
    <ScreenFrame
      dock={
        <Dock
          hint="Decide is upcoming in a future release. Next: the roadmap and features."
          action={
            <Button onClick={() => void navigate(`/initiatives/${decide.initiative_id}/deliver`)}>
              Continue to Deliver
            </Button>
          }
        />
      }
    >
      <FormPage>
        <Stack gap="3">
          <PageHeader
            title="Decide"
            badges={
              <>
                <Chip variant="purple">Upcoming in a Future Release</Chip>
                {decide.badge ? <Badge kind={decide.badge} /> : null}
              </>
            }
          />
          {decide.badge === "reference" ? (
            <Banner variant="info">{REFERENCE_HANDLING_NOTE}</Banner>
          ) : null}
          <Banner variant="upcoming" icon="none">
            {decide.banner}
          </Banner>
          <Columns
            proportion="wide"
            main={
              <Panel title="Business Case Template">
                <TemplateList
                  label="Parts of the business case template"
                  items={decide.rows.map((row) => ({
                    number: row.number,
                    title: row.title,
                    text: row.text,
                    chip: <Chip variant={row.variant}>{row.chip}</Chip>,
                  }))}
                />
              </Panel>
            }
            side={
              <Panel title="Pulled in from Earlier Phases">
                <DetailList
                  items={decide.pulled.map((line) => ({
                    label: line.label,
                    value: line.value ?? NOT_RECORDED,
                  }))}
                />
                <Heading level={3}>What You Will Be Able to Do</Heading>
                <Stack as="ul" gap="1">
                  {decide.can_do_later.map((item) => (
                    <li key={item}>
                      <Text>{item}</Text>
                    </li>
                  ))}
                </Stack>
              </Panel>
            }
          />
        </Stack>
      </FormPage>
    </ScreenFrame>
  );
}
