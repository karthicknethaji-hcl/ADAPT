// The documents the sources mention and do not supply, after the analysis (spec 05 DIS-07; the M5 plan
// section 4). Each shows Needed or Decide as a chip, where it comes from in words ("Proposed by the
// model", "Proposed by the model, changed by you"), and what the model proposed once a person changed
// it. An Edit control opens an inline form: Needed or Decide and a required reason. The backend keeps
// the original proposal and the reason in the item's history. A value the reference file recorded
// that is neither Needed nor Decide is shown as it was recorded. After the baseline is approved the
// controls are off and the reason is said in words, once, above the list.
import { useEffect, useId, useRef, useState } from "react";
import { DISPOSITIONS, type Disposition, type NotSuppliedItem } from "../../api/discover";
import {
  Banner,
  Button,
  Chip,
  Cluster,
  Field,
  NOT_RECORDED,
  Select,
  Stack,
  Text,
  TextArea,
} from "../../ui";
import { plural } from "./discoverModel";
import styles from "./Discover.module.css";

interface NotSuppliedListProps {
  items: readonly NotSuppliedItem[];
  /** Why the controls are off (an approved baseline); null while they work. */
  lockedReason: string | null;
  /** Resolves when the change was kept and the screen shows it; rejects with the backend's words. */
  onEdit: (itemId: string, disposition: Disposition, reason: string) => Promise<void>;
}

export function NotSuppliedList({ items, lockedReason, onEdit }: NotSuppliedListProps) {
  const lockedId = useId();
  const proposed = items.some((item) => item.disposition_is_proposal);
  return (
    <Stack gap="2">
      <Text small>
        {proposed
          ? `${plural(items.length, "document is", "documents are")} mentioned and not supplied. Needed or Decide is proposed by the model and can be changed.`
          : `${plural(items.length, "document is", "documents are")} mentioned and not supplied. Shown as the file recorded them. Needed or Decide can be changed.`}
      </Text>
      {lockedReason ? (
        <p id={lockedId} className={styles.lockedNote}>
          {lockedReason}
        </p>
      ) : null}
      <Stack as="ul" gap="3" aria-label="Documents mentioned and not supplied">
        {items.map((item) => (
          <NotSuppliedRow
            key={item.id}
            item={item}
            lockedReason={lockedReason}
            lockedId={lockedId}
            onEdit={onEdit}
          />
        ))}
      </Stack>
    </Stack>
  );
}

interface RowProps {
  item: NotSuppliedItem;
  lockedReason: string | null;
  lockedId: string;
  onEdit: NotSuppliedListProps["onEdit"];
}

const isDisposition = (value: string | null): value is Disposition =>
  value !== null && (DISPOSITIONS as readonly string[]).includes(value);

function NotSuppliedRow({ item, lockedReason, lockedId, onEdit }: RowProps) {
  const nameId = useId();
  const [editing, setEditing] = useState(false);
  const editButton = useRef<HTMLButtonElement>(null);
  const wasEditing = useRef(false);

  // When the form closes, focus goes back to the Edit button that opened it, so it is never left
  // on a control that is gone (FND-17).
  useEffect(() => {
    if (wasEditing.current && !editing) editButton.current?.focus();
    wasEditing.current = editing;
  }, [editing]);

  return (
    <li className={styles.notSupplied}>
      <div className={styles.mentioned}>
        <span id={nameId} className={styles.mentionedName}>
          {item.name}
        </span>
        <Chip variant={item.disposition_is_proposal ? "purple" : "plain"}>
          {item.disposition ?? NOT_RECORDED}
        </Chip>
        {editing ? null : (
          <Button
            ref={editButton}
            variant="secondary"
            aria-describedby={lockedReason ? `${nameId} ${lockedId}` : nameId}
            disabled={lockedReason !== null}
            onClick={() => setEditing(true)}
          >
            Edit
          </Button>
        )}
      </div>
      <Text small tone="muted">
        {item.provenance_text}
      </Text>
      {item.original !== null ? (
        <Text small tone="muted">
          {`${item.proposed_by_model ? "The model proposed" : "As recorded"}: ${item.original}.`}
        </Text>
      ) : null}
      {item.history.map((edit) => (
        <Text small tone="muted" key={`${edit.at}-${edit.to_disposition}`}>
          {`Changed${edit.from_disposition ? ` from ${edit.from_disposition}` : ""} to ${edit.to_disposition}. Reason: ${edit.reason ?? NOT_RECORDED}.`}
        </Text>
      ))}
      {editing ? (
        <EditForm
          item={item}
          onCancel={() => setEditing(false)}
          onSave={async (disposition, reason) => {
            await onEdit(item.id, disposition, reason);
            setEditing(false);
          }}
        />
      ) : null}
    </li>
  );
}

interface EditFormProps {
  item: NotSuppliedItem;
  onSave: (disposition: Disposition, reason: string) => Promise<void>;
  onCancel: () => void;
}

function EditForm({ item, onSave, onCancel }: EditFormProps) {
  // A recorded value that is neither Needed nor Decide starts with nothing chosen.
  const [disposition, setDisposition] = useState<string>(
    isDisposition(item.disposition) ? item.disposition : "",
  );
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const chosen = isDisposition(disposition) ? disposition : null;
  const ready = chosen !== null && chosen !== item.disposition && reason.trim() !== "" && !busy;

  const save = () => {
    if (chosen === null) return;
    setBusy(true);
    setError(null);
    onSave(chosen, reason.trim()).catch((failure: unknown) => {
      setBusy(false);
      setError(failure instanceof Error ? failure.message : "Nothing was changed.");
    });
  };

  return (
    <Stack gap="3">
      <Text small>
        Your change is saved with its reason. The original proposal stays in the history.
      </Text>
      <Field label={`Needed or Decide for ${item.name}`} required>
        {(field) => (
          <Select
            {...field}
            value={disposition}
            onChange={(event) => setDisposition(event.target.value)}
            options={[
              ...(isDisposition(item.disposition)
                ? []
                : [{ value: "", label: item.disposition ?? NOT_RECORDED }]),
              ...DISPOSITIONS.map((value) => ({ value, label: value })),
            ]}
          />
        )}
      </Field>
      <Field label="Reason for the Change" required>
        {(field) => (
          <TextArea
            {...field}
            rows={2}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        )}
      </Field>
      {error ? (
        <Banner variant="error" title="Nothing was changed">
          {error}
        </Banner>
      ) : null}
      <Cluster gap="3">
        <Button disabled={!ready} onClick={save}>
          Save
        </Button>
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
      </Cluster>
    </Stack>
  );
}
