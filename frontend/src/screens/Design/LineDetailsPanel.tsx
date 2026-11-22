// The Details panel of a fit-gap line or a requirement (spec 06 DSV-13 to DSV-15; the prototype's
// `06-fitgap-detail` and `06-fitgap-delete-dialog`): the editable Requirement, Disposition, Gap Type and
// Must-Have, the evidence, where the requirement sits, the steps behind it, what the sources say, the
// question to ask, the history, and Save Changes and Delete. An edit needs a reason and keeps the
// original in the history. A confirmed version is read-only and says why. Document text is shown as
// text only.
import { useState } from "react";
import {
  deleteRequirement,
  editLine,
  getLineDetails,
  type DesignState,
  type LineDetails,
  type LineEdit,
} from "../../api/design";
import {
  Banner,
  Button,
  Chip,
  Cluster,
  coverageVariant,
  DetailList,
  Field,
  HistoryList,
  NOT_RECORDED,
  QuoteBox,
  SectionLabel,
  Select,
  Stack,
  Text,
  TextArea,
  TextInput,
  useToast,
  type CoverageStatusWord,
} from "../../ui";
import { whenText } from "../Discover/details/detailsModel";
import { reasonOf as backendReason, useLoaded } from "../Discover/findings/useLoaded";
import {
  actionWords,
  CITING,
  DISPOSITIONS,
  fieldWords,
  GAP_TYPES,
  mustHaveChoice,
} from "./designModel";
import styles from "./Design.module.css";

const COVERAGE: readonly string[] = ["Evidenced", "Partly Evidenced", "Not Evidenced"];

interface PanelProps {
  initiativeId: string;
  reqId: string;
  /** The sentence for a change to a confirmed version, or null while changes are allowed. */
  frozen: string | null;
  /** A change was kept: read the screen again. */
  onChanged: () => Promise<void>;
  /** The requirement was deleted: the state the backend answered with. */
  onDeleted: (state: DesignState) => void;
}

export function LineDetailsPanel({
  initiativeId,
  reqId,
  frozen,
  onChanged,
  onDeleted,
}: PanelProps) {
  const { load, apply, retry } = useLoaded(
    (signal) => getLineDetails(initiativeId, reqId, signal),
    `${initiativeId}/${reqId}`,
    "The details could not be loaded.",
  );
  if (load.status === "loading") return <Text>Loading the details.</Text>;
  if (load.status === "error") {
    return (
      <Banner
        variant="error"
        title="The details could not be loaded"
        action={<Button onClick={retry}>Retry</Button>}
      >
        {load.message}
      </Banner>
    );
  }
  return (
    <LineForm
      // A saved change reloads the form from what was kept.
      key={`${load.value.history.length}-${load.value.line.edited}`}
      initiativeId={initiativeId}
      details={load.value}
      frozen={frozen}
      onSaved={apply}
      onChanged={onChanged}
      onDeleted={onDeleted}
    />
  );
}

interface FormProps {
  initiativeId: string;
  details: LineDetails;
  frozen: string | null;
  onSaved: (details: LineDetails) => void;
  onChanged: () => Promise<void>;
  onDeleted: (state: DesignState) => void;
}

const splitWords = (text: string): string[] =>
  text
    .split(",")
    .map((word) => word.trim())
    .filter((word) => word !== "");

function LineForm({ initiativeId, details, frozen, onSaved, onChanged, onDeleted }: FormProps) {
  const toast = useToast();
  const { line } = details;
  const off = frozen !== null;
  const [description, setDescription] = useState(line.description);
  const [disposition, setDisposition] = useState(line.disposition ?? "");
  const [gapType, setGapType] = useState(line.gap_type ?? "");
  const [mustHave, setMustHave] = useState<string>(mustHaveChoice(line));
  const [citeId, setCiteId] = useState("");
  const [words, setWords] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [asking, setAsking] = useState(false);
  const [deleteReason, setDeleteReason] = useState("");

  const ids = `${line.fg_id} and ${line.req_id}`;
  const needsCite =
    CITING.includes(disposition) &&
    (disposition !== line.disposition || line.target_units.length === 0);

  const save = async () => {
    if (busy || reason.trim() === "") return;
    const body: LineEdit = { reason: reason.trim() };
    if (description.trim() !== line.description) body.description = description.trim();
    if (disposition !== (line.disposition ?? "") && disposition !== "") {
      body.disposition = disposition;
    }
    if (gapType !== (line.gap_type ?? "") && gapType !== "") body.gap_type = gapType;
    if (mustHave !== mustHaveChoice(line)) {
      body.must_have = mustHave === "yes" ? "yes" : mustHave === "no" ? "no" : "not_recorded";
    }
    if (needsCite && citeId !== "") body.cite_unit_ids = [citeId];
    if (needsCite && splitWords(words).length > 0) body.trigger_words = splitWords(words);
    setBusy(true);
    setError(null);
    try {
      const kept = await editLine(initiativeId, line.req_id, body);
      onSaved(kept);
      await onChanged();
      toast.show({ message: `${ids} saved. The change is logged and the original is kept.` });
    } catch (failure: unknown) {
      setError(backendReason(failure, "Nothing was changed."));
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const state = await deleteRequirement(initiativeId, line.req_id, deleteReason.trim());
      onDeleted(state);
      toast.show({ message: `${ids} deleted.` });
    } catch (failure: unknown) {
      setBusy(false);
      setAsking(false);
      setError(backendReason(failure, "Nothing was deleted."));
    }
  };

  const sources = line.target_units;
  return (
    <Stack gap="3">
      {frozen ? <Text small>{frozen}</Text> : null}
      <Field label="Requirement">
        {(control) => (
          <TextArea
            {...control}
            rows={3}
            value={description}
            disabled={off}
            onChange={(event) => setDescription(event.target.value)}
          />
        )}
      </Field>
      <Field label="Disposition">
        {(control) => (
          <Select
            {...control}
            value={disposition}
            disabled={off}
            options={[
              ...(line.disposition === null ? [{ value: "", label: NOT_RECORDED }] : []),
              ...DISPOSITIONS.map((word) => ({ value: word, label: word })),
            ]}
            onChange={(event) => setDisposition(event.target.value)}
          />
        )}
      </Field>
      <Field label="Gap Type">
        {(control) => (
          <Select
            {...control}
            value={gapType}
            disabled={off}
            options={[
              ...(line.gap_type === null ? [{ value: "", label: NOT_RECORDED }] : []),
              ...GAP_TYPES.map((word) => ({ value: word, label: word })),
            ]}
            onChange={(event) => setGapType(event.target.value)}
          />
        )}
      </Field>
      <Field label="Must-Have">
        {(control) => (
          <Select
            {...control}
            value={mustHave}
            disabled={off}
            options={[
              { value: "yes", label: "Yes (proposed)" },
              { value: "no", label: "No (proposed)" },
              { value: "not_recorded", label: NOT_RECORDED },
            ]}
            onChange={(event) => setMustHave(event.target.value)}
          />
        )}
      </Field>
      {needsCite ? (
        <>
          <Field
            label="Cite target unit"
            hint="The target document words that show this disposition."
          >
            {(control) => (
              <Select
                {...control}
                value={citeId}
                disabled={off}
                options={[
                  { value: "", label: "Not chosen" },
                  ...details.citable.map((unit) => ({
                    value: unit.unit_id,
                    label: `${unit.unit_id}: ${unit.source_id}, ${unit.location}`,
                  })),
                ]}
                onChange={(event) => setCiteId(event.target.value)}
              />
            )}
          </Field>
          <Field label="Words that show it" hint="Separate the words with commas.">
            {(control) => (
              <TextInput
                {...control}
                value={words}
                disabled={off}
                onChange={(event) => setWords(event.target.value)}
              />
            )}
          </Field>
        </>
      ) : null}
      <Field label="Reason" required>
        {(control) => (
          <TextArea
            {...control}
            rows={2}
            value={reason}
            disabled={off}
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
        <Button disabled={off || busy || reason.trim() === ""} onClick={() => void save()}>
          Save Changes
        </Button>
        {!asking ? (
          <Button variant="danger" disabled={off || busy} onClick={() => setAsking(true)}>
            Delete
          </Button>
        ) : null}
      </Cluster>
      {asking ? (
        <Banner
          variant="warning"
          lead={`Delete ${ids}?`}
          action={
            <Stack gap="3">
              <Field label="Reason (optional)">
                {(control) => (
                  <TextInput
                    {...control}
                    value={deleteReason}
                    onChange={(event) => setDeleteReason(event.target.value)}
                  />
                )}
              </Field>
              <Cluster gap="3">
                <Button variant="danger" disabled={busy} onClick={() => void remove()}>
                  Delete
                </Button>
                <Button variant="secondary" onClick={() => setAsking(false)}>
                  Keep
                </Button>
              </Cluster>
            </Stack>
          }
        >
          This removes the requirement and its fit-gap line.
        </Banner>
      ) : null}

      <SectionLabel>Evidence</SectionLabel>
      {sources.length === 0 ? (
        <Text>Not recorded</Text>
      ) : (
        <Stack gap="2">
          {sources.map((unit) => (
            <div key={unit.unit_id} className={styles.quote}>
              <QuoteBox quoted>{unit.quote}</QuoteBox>
              <Text small>
                {[unit.source_id, unit.location].filter((part) => part !== "").join(", ") ||
                  NOT_RECORDED}
              </Text>
            </div>
          ))}
        </Stack>
      )}
      <Text small>As-is: {details.as_is ?? NOT_RECORDED}</Text>
      {line.rejected_reason ? (
        <Text small>
          The model proposed {line.proposed_disposition ?? NOT_RECORDED}; it was not kept:{" "}
          {line.rejected_reason}
        </Text>
      ) : null}

      <SectionLabel>Where It Sits</SectionLabel>
      {details.where_it_sits.length === 0 ? (
        <Text>Not recorded</Text>
      ) : (
        <ul className={styles.list}>
          {details.where_it_sits.map((place) => (
            <li key={place.capability_id} className={styles.place}>
              <span>{place.path}</span>
              {place.status !== null && COVERAGE.includes(place.status) ? (
                <Chip variant={coverageVariant(place.status as CoverageStatusWord)}>
                  {place.status}
                </Chip>
              ) : (
                <Text as="span" small>
                  {NOT_RECORDED}
                </Text>
              )}
            </li>
          ))}
        </ul>
      )}

      <SectionLabel>Steps That Support It</SectionLabel>
      {details.steps.length === 0 ? (
        <Text>Not recorded</Text>
      ) : (
        <ul className={styles.list}>
          {details.steps.map((step) => (
            <li key={step.id}>
              <strong>{step.id}</strong> {step.label}
            </li>
          ))}
        </ul>
      )}

      <SectionLabel>What the Sources Say</SectionLabel>
      {details.sources_say.length === 0 ? (
        <Text>Not recorded</Text>
      ) : (
        <ul className={styles.list}>
          {details.sources_say.map((text, index) => (
            <li key={`${index}-${text}`}>{text}</li>
          ))}
        </ul>
      )}

      {line.question ? (
        <>
          <SectionLabel>Question to Ask</SectionLabel>
          <Text>{line.question}</Text>
        </>
      ) : null}

      {line.reading ? (
        <>
          <SectionLabel>Reading</SectionLabel>
          <Text>{line.reading}</Text>
        </>
      ) : null}

      <SectionLabel>Status and Basis</SectionLabel>
      <DetailList
        items={[
          { label: "Basis", value: line.basis ?? NOT_RECORDED },
          { label: "Confidence", value: line.confidence ?? NOT_RECORDED },
          { label: "Provenance", value: line.provenance ?? NOT_RECORDED },
          { label: "Verification", value: line.verification ?? NOT_RECORDED },
          { label: "Source", value: line.rule_id ?? NOT_RECORDED },
        ]}
      />

      <SectionLabel>History</SectionLabel>
      {details.history.length === 0 ? (
        <Text>Nothing has been done to this line yet.</Text>
      ) : (
        <HistoryList
          label={`History of ${line.fg_id}`}
          items={details.history.map((entry) => {
            const changed = entry.changes.map(fieldWords).join(", ");
            return {
              action: actionWords(entry.action),
              who: entry.actor === "local" ? "You" : entry.actor,
              when: whenText(entry.at),
              at: entry.at,
              note:
                entry.note === null
                  ? changed === ""
                    ? null
                    : changed
                  : `${entry.note}${changed === "" ? "" : ` (changed: ${changed})`}`,
              noteLabel: entry.note === null ? "Changed" : "Reason",
              changes: [],
            };
          })}
        />
      )}
    </Stack>
  );
}
