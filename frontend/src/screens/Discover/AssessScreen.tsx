// Assess, sources and reading coverage (spec 05 DIS-03 to DIS-07; the prototype's two panels): the
// As-Is Sources table at the left, Reading Coverage at the right. The table is a real table. The role
// is a select that saves at once; there is no delete. On the reference initiative the same panels
// are shown read-only, as the file recorded them: no role to change and no counts it did not record.
import { Fragment, type ReactNode } from "react";
import {
  acknowledgeUnreadWhere,
  acknowledgeLabel,
  notSuppliedText,
  pagesText,
  unreadCount,
} from "./discoverModel";
import {
  SOURCE_ROLES,
  type Disposition,
  type DiscoverState,
  type SourceItem,
} from "../../api/discover";
import {
  Checkbox,
  Columns,
  CoverageBar,
  DataTable,
  DetailList,
  Field,
  FileButton,
  Panel,
  Select,
  Text,
  Value,
  type Column,
  type CoverageNumbers,
} from "../../ui";
import styles from "./Discover.module.css";
import { NotSuppliedList } from "./NotSuppliedList";

interface AssessScreenProps {
  state: DiscoverState;
  /** The loaded reference data: no role to change, nothing to acknowledge. */
  readOnly: boolean;
  onRole: (sourceId: string, role: string) => void;
  /** More files are added from the sources panel, so a person who has landed here with one file
   * never has to find the way back to Collect Evidence. */
  onAddFiles: (files: File[]) => void;
  /** Files are being added: the button waits (no second batch until the first is done). */
  adding: boolean;
  onAcknowledge: () => void;
  /** Change a Not Supplied item to Needed or Decide, with a reason (DIS-07). Resolves when it is
   * kept and shown; rejects with the backend's words. */
  onEditItem: (itemId: string, disposition: Disposition, reason: string) => Promise<void>;
  /** Why the Not Supplied items cannot be changed (an approved baseline), or null. */
  lockedReason: string | null;
  /** The analysis has built the map: the backend refuses any change of a role, so the selects are
   * off and say why (DIS-03, FND-17: a control that cannot work is disabled with its reason). */
  rolesLocked?: boolean;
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

const ROLES_LOCKED_NOTE = "Documents and roles are fixed once the analysis has built the map.";

/** A file name with its underscores as places where a narrow column may break the line, so
 * "synthetic_s1_loan_procedure.pdf" wraps between words, not in the middle of one. */
function breakAfterUnderscores(name: string): ReactNode {
  return name.split(/(?<=_)/).map((part, index) => (
    <Fragment key={index}>
      {index > 0 ? <wbr /> : null}
      {part}
    </Fragment>
  ));
}

export function AssessScreen({
  state,
  readOnly,
  onRole,
  onAddFiles,
  adding,
  onAcknowledge,
  onEditItem,
  lockedReason,
  rolesLocked = false,
}: AssessScreenProps) {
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
      render: (source) =>
        source.file_name === null ? (
          <Value value={null} />
        ) : (
          <>{breakAfterUnderscores(source.file_name)}</>
        ),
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
                  disabled={rolesLocked}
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
        <Panel
          title="As-Is Sources"
          aside={
            readOnly ? undefined : (
              <FileButton
                accept=".pdf,application/pdf"
                multiple
                icon="plus"
                disabled={rolesLocked || adding}
                onFiles={onAddFiles}
              >
                Upload More Files
              </FileButton>
            )
          }
        >
          <DataTable
            caption="As-Is Sources"
            columns={columns}
            rows={state.sources}
            rowKey={(source) => source.id}
            compact
            empty="No source is recorded."
          />
          {rolesLocked ? <Text small>{ROLES_LOCKED_NOTE}</Text> : null}
        </Panel>
      }
      side={
        <CoveragePanel
          state={state}
          readOnly={readOnly}
          onAcknowledge={onAcknowledge}
          onEditItem={onEditItem}
          lockedReason={lockedReason}
        />
      }
    />
  );
}

interface CoveragePanelProps {
  state: DiscoverState;
  readOnly: boolean;
  onAcknowledge: () => void;
  onEditItem: AssessScreenProps["onEditItem"];
  lockedReason: string | null;
}

function CoveragePanel({
  state,
  readOnly,
  onAcknowledge,
  onEditItem,
  lockedReason,
}: CoveragePanelProps) {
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
      {items !== null && items.length > 0 ? (
        <NotSuppliedList items={items} lockedReason={lockedReason} onEdit={onEditItem} />
      ) : null}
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
