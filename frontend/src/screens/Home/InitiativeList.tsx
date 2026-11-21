// The List view of Home (HOM-07): a real table with Name, Industry, Progress, Updated and Open Items,
// and the actions Rename and Delete. The reference initiative's actions are disabled, with the reason.
import type { HomeEntry } from "../../api/client";
import {
  Badge,
  Button,
  Cluster,
  DataTable,
  KebabMenu,
  ProgressStrip,
  Stack,
  Text,
  Value,
  PHASE_NAMES,
  currentPhase,
  type Column,
} from "../../ui";
import { EntryNotice } from "./EntryNotice";
import { phaseStates, updatedText } from "./homeModel";
import { initiativeMenuItems } from "./initiativeMenu";
import { RenameForm } from "./RenameForm";

interface InitiativeListProps {
  entries: HomeEntry[];
  now: Date;
  renamingId: string | null;
  onOpen: (entry: HomeEntry) => void;
  onStartRename: (entry: HomeEntry) => void;
  onCancelRename: () => void;
  onSaveRename: (entry: HomeEntry, name: string) => Promise<string | null>;
  onAskDelete: (entry: HomeEntry) => void;
}

export function InitiativeList(props: InitiativeListProps) {
  const { entries, now, renamingId, onOpen, onStartRename, onCancelRename, onSaveRename } = props;
  const columns: Column<HomeEntry>[] = [
    {
      key: "name",
      header: "Name",
      rowHeader: true,
      render: (entry) =>
        renamingId === entry.id ? (
          <span id={`initiative-${entry.id}`}>
            <RenameForm
              name={entry.name}
              onSave={(name) => onSaveRename(entry, name)}
              onCancel={onCancelRename}
            />
          </span>
        ) : (
          <Stack gap="1">
            <Cluster>
              <span id={`initiative-${entry.id}`}>
                <Button variant="tertiary" onClick={() => onOpen(entry)}>
                  {entry.name}
                </Button>
              </span>
              {entry.badge ? <Badge kind={entry.badge} /> : null}
            </Cluster>
            <EntryNotice entry={entry} />
          </Stack>
        ),
    },
    { key: "industry", header: "Industry", render: (entry) => <Value value={entry.industry} /> },
    {
      key: "progress",
      header: "Progress",
      render: (entry) => {
        const phases = phaseStates(entry);
        return (
          <Stack gap="1">
            <ProgressStrip
              label={`Progress by phase for ${entry.name}`}
              steps={PHASE_NAMES.map((label, index) => ({
                label,
                state: phases[index] ?? "todo",
              }))}
            />
            <Text small tone="muted">
              Phase: <Value value={currentPhase(phases)} />
            </Text>
          </Stack>
        );
      },
    },
    {
      key: "updated",
      header: "Updated",
      render: (entry) => <Value value={updatedText(entry.updated_at, now)} />,
    },
    {
      key: "open",
      header: "Open Items",
      render: (entry) => <Value value={entry.open_items} />,
    },
    {
      key: "actions",
      header: "Actions",
      render: (entry) => (
        <KebabMenu
          label={`Actions for ${entry.name}`}
          items={initiativeMenuItems(entry, {
            onRename: () => onStartRename(entry),
            onDelete: () => props.onAskDelete(entry),
          })}
        />
      ),
    },
  ];
  return (
    <DataTable
      caption="Initiatives"
      columns={columns}
      rows={entries}
      rowKey={(entry) => entry.id}
    />
  );
}
