// Assess, sources and reading coverage (spec 05 DIS-03 to DIS-07; the prototype's two panels): the
// As-Is Sources table at the left, Reading Coverage at the right. The table is a real table. The role
// is a select that saves at once; there is no delete. On the reference initiative the same panels
// are shown read-only, as the file recorded them: no role to change and no counts it did not record.
import {
  acknowledgeUnreadWhere,
  acknowledgeLabel,
  notSuppliedText,
  pagesText,
  plural,
  unreadCount,
} from "./discoverModel";
import {
  SOURCE_ROLES,
  type DiscoverState,
  type NotSuppliedItem,
  type SourceItem,
} from "../../api/discover";
import {
  Checkbox,
  Chip,
  Columns,
  CoverageBar,
  DataTable,
  DetailList,
  Field,
  Panel,
  NOT_RECORDED,
  Select,
  Stack,
  Text,
  Value,
  type Column,
  type CoverageNumbers,
} from "../../ui";
import styles from "./Discover.module.css";

interface AssessScreenProps {
  state: DiscoverState;
  /** The loaded reference data: no role to change, nothing to acknowledge. */
  readOnly: boolean;
  onRole: (sourceId: string, role: string) => void;
  onAcknowledge: () => void;
}

const COVERAGE_NOTE =
  "Pages read from images get a spot-check in the findings. Pages that can't be read are listed as open items, so nothing is skipped silently.";

const roleOptions = (current: string | null) => {
  const roles: string[] = [...SOURCE_ROLES];
  if (current !== null && !roles.includes(current)) roles.push(current);
  return roles.map((role) => ({ value: role, label: role }));
};

function totalCoverage(state: DiscoverState): CoverageNumbers | null {
  const { read_as_text, read_from_images, cannot_be_read } = state.totals;
  if (read_as_text === null || read_from_images === null || cannot_be_read === null) return null;
  return { read_as_text, read_from_images, cannot_be_read };
}

export function AssessScreen({ state, readOnly, onRole, onAcknowledge }: AssessScreenProps) {
  const columns: Column<SourceItem>[] = [
    {
      key: "id",
      header: "Source",
      rowHeader: true,
      fit: true,
      render: (source) => <strong>{source.id}</strong>,
    },
    {
      key: "file",
      header: "File",
      render: (source) => <Value value={source.file_name} />,
    },
    {
      key: "role",
      header: "Role",
      fit: true,
      render: (source) =>
        readOnly || source.role === null ? (
          <Value value={source.role} />
        ) : (
          <div className={styles.role}>
            <Field label={`Role of ${source.id}`} labelHidden>
              {(control) => (
                <Select
                  {...control}
                  value={source.role ?? ""}
                  options={roleOptions(source.role)}
                  onChange={(event) => onRole(source.id, event.target.value)}
                />
              )}
            </Field>
          </div>
        ),
    },
    { key: "pages", header: "Pages", fit: true, render: (source) => pagesText(source) },
    {
      key: "coverage",
      header: "Coverage",
      fit: true,
      render: (source) => (
        <CoverageBar label={`Coverage of ${source.id}`} coverage={source.coverage} />
      ),
    },
  ];
  return (
    <Columns
      proportion="wide"
      main={
        <Panel title="As-Is Sources">
          <DataTable
            caption="As-Is Sources"
            columns={columns}
            rows={state.sources}
            rowKey={(source) => source.id}
            compact
            empty="No source is recorded."
          />
        </Panel>
      }
      side={<CoveragePanel state={state} readOnly={readOnly} onAcknowledge={onAcknowledge} />}
    />
  );
}

interface CoveragePanelProps {
  state: DiscoverState;
  readOnly: boolean;
  onAcknowledge: () => void;
}

function CoveragePanel({ state, readOnly, onAcknowledge }: CoveragePanelProps) {
  const missing = unreadCount(state.unread);
  const items = state.mentioned_not_supplied;
  return (
    <Panel title="Reading Coverage">
      <CoverageBar
        size="total"
        legend
        label="Reading coverage across all sources"
        coverage={totalCoverage(state)}
      />
      <DetailList
        wide
        items={[
          { label: "Pages in Total", value: <Value value={state.totals.pages} /> },
          {
            label: "Mentioned, Not Supplied",
            value: items === null ? <Value value={null} /> : notSuppliedText(items),
          },
        ]}
      />
      {items !== null && items.length > 0 ? <NotSuppliedList items={items} /> : null}
      <Text small>{COVERAGE_NOTE}</Text>
      {!readOnly && state.unread.has_unreadable ? (
        <Checkbox
          label={acknowledgeLabel(missing)}
          checked={state.unread.acknowledged}
          disabled={state.unread.acknowledged}
          hint={
            state.unread.acknowledged
              ? "Recorded. It counts while it covers every page that can't be read."
              : acknowledgeUnreadWhere(state.unread)
          }
          onChange={(checked) => {
            if (checked) onAcknowledge();
          }}
        />
      ) : null}
    </Panel>
  );
}

/** Documents the sources mention and do not supply (DIS-07), each with Needed or Decide. A model's
 * proposal is labelled as one, with the provenance the item carries. */
function NotSuppliedList({ items }: { items: readonly NotSuppliedItem[] }) {
  const proposed = items.some((item) => item.disposition_is_proposal);
  return (
    <Stack gap="2">
      <Text small>
        {proposed
          ? `${plural(items.length, "document is", "documents are")} mentioned and not supplied. Needed or Decide is proposed by the model and can be changed.`
          : `${plural(items.length, "document is", "documents are")} mentioned and not supplied. Shown as the file recorded them.`}
      </Text>
      <Stack as="ul" gap="2" aria-label="Documents mentioned and not supplied">
        {items.map((item) => (
          <li key={item.id} className={styles.mentioned}>
            <span className={styles.mentionedName}>{item.name}</span>
            <Chip variant={item.disposition_is_proposal ? "purple" : "plain"}>
              {item.disposition ?? NOT_RECORDED}
            </Chip>
            <Text as="span" small tone="muted">
              {item.provenance_wording}
            </Text>
          </li>
        ))}
      </Stack>
    </Stack>
  );
}
