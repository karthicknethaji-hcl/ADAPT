// The Cards view of Home (HOM-06). Each initiative is an InitiativeCard; one being renamed shows the
// rename form in its place.
import type { HomeEntry } from "../../api/client";
import { Grid, InitiativeCard, KebabMenu } from "../../ui";
import { EntryNotice } from "./EntryNotice";
import { initiativeMenuItems } from "./initiativeMenu";
import { computedText, phaseStates, updatedText } from "./homeModel";
import { RenameForm } from "./RenameForm";

interface InitiativeCardsProps {
  entries: HomeEntry[];
  now: Date;
  renamingId: string | null;
  onOpen: (entry: HomeEntry) => void;
  onStartRename: (entry: HomeEntry) => void;
  onCancelRename: () => void;
  onSaveRename: (entry: HomeEntry, name: string) => Promise<string | null>;
  onAskDelete: (entry: HomeEntry) => void;
}

export function InitiativeCards({
  entries,
  now,
  renamingId,
  onOpen,
  onStartRename,
  onCancelRename,
  onSaveRename,
  onAskDelete,
}: InitiativeCardsProps) {
  return (
    <Grid as="ul" aria-label="Initiatives">
      {entries.map((entry) => (
        <li key={entry.id} id={`initiative-${entry.id}`}>
          {renamingId === entry.id ? (
            <RenameForm
              name={entry.name}
              onSave={(name) => onSaveRename(entry, name)}
              onCancel={onCancelRename}
            />
          ) : (
            <InitiativeCard
              name={entry.name}
              industry={entry.industry}
              badge={entry.badge}
              phases={phaseStates(entry)}
              updated={updatedText(entry.updated_at, now)}
              capabilities={entry.capabilities}
              openItems={entry.open_items}
              computedOpenItems={computedText(entry.computed_open_items)}
              deliverables={entry.deliverables}
              next={entry.next}
              onOpen={() => onOpen(entry)}
              notice={<EntryNotice entry={entry} />}
              menu={
                <KebabMenu
                  label={`Actions for ${entry.name}`}
                  items={initiativeMenuItems(entry, {
                    onRename: () => onStartRename(entry),
                    onDelete: () => onAskDelete(entry),
                  })}
                />
              }
            />
          )}
        </li>
      ))}
    </Grid>
  );
}
