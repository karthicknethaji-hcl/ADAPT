// The Edit form of a step (spec 05 DIS-16; the prototype's edit form): the description, the role, the
// stage, and the control point Yes or No, with a required reason. The edit is saved as a correction
// and the original text stays in the history. Only what changed is sent. The refusal text is the
// backend's, shown in the form.
import { useState } from "react";
import type { MapLane, MapStage, StepDetails, StepEdit } from "../../../api/discoverMap";
import { Banner, Button, Cluster, Field, Select, Stack, Text, TextArea } from "../../../ui";

const NOT_STATED = "Not stated in source";

interface StepEditFormProps {
  details: StepDetails;
  lanes: readonly MapLane[];
  stages: readonly MapStage[];
  /** Resolves when the edit was kept; rejects with the backend's refusal. */
  onSave: (edit: StepEdit) => Promise<void>;
  onCancel: () => void;
}

const word = (value: boolean | null): string => (value === null ? "" : value ? "yes" : "no");

export function StepEditForm({ details, lanes, stages, onSave, onCancel }: StepEditFormProps) {
  const [label, setLabel] = useState(details.label);
  const [lane, setLane] = useState(details.lane_id ?? "");
  const [stage, setStage] = useState(details.stage_id ?? "");
  const [control, setControl] = useState(word(details.control_point.value));
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const variantLanes = lanes.filter(
    (candidate) =>
      !candidate.not_stated &&
      (candidate.variant === null ||
        details.variant === "Not named in source" ||
        candidate.variant === details.variant),
  );
  const edit: StepEdit = { reason: reason.trim() };
  if (label.trim() !== details.label.trim()) edit.label = label.trim();
  if (lane !== (details.lane_id ?? "")) edit.lane = lane === "" ? null : lane;
  if (stage !== (details.stage_id ?? "")) edit.stage = stage === "" ? null : stage;
  if (control !== word(details.control_point.value) && control !== "") {
    edit.control_point = control === "yes";
  }
  const changed = Object.keys(edit).length > 1;
  const ready = label.trim() !== "" && reason.trim() !== "" && changed && !busy;

  const save = () => {
    setBusy(true);
    setError(null);
    onSave(edit).catch((failure: unknown) => {
      setBusy(false);
      setError(failure instanceof Error ? failure.message : "Nothing was changed.");
    });
  };

  return (
    <Stack gap="3">
      <Text small>Your edit is saved as a correction. The original text stays in the history.</Text>
      <Field label="Step Description" required>
        {(field) => (
          <TextArea
            {...field}
            rows={2}
            value={label}
            onChange={(event) => setLabel(event.target.value)}
          />
        )}
      </Field>
      <Field label="Role">
        {(field) => (
          <Select
            {...field}
            value={lane}
            onChange={(event) => setLane(event.target.value)}
            options={[
              { value: "", label: NOT_STATED },
              ...variantLanes.map((entry) => ({ value: entry.id, label: entry.name })),
            ]}
          />
        )}
      </Field>
      <Field label="Stage">
        {(field) => (
          <Select
            {...field}
            value={stage}
            onChange={(event) => setStage(event.target.value)}
            options={[
              { value: "", label: NOT_STATED },
              ...stages.map((entry) => ({ value: entry.id, label: entry.name })),
            ]}
          />
        )}
      </Field>
      <Field label="Control Point">
        {(field) => (
          <Select
            {...field}
            value={control}
            onChange={(event) => setControl(event.target.value)}
            options={[
              ...(details.control_point.value === null
                ? [{ value: "", label: "Not recorded" }]
                : []),
              { value: "yes", label: "Yes" },
              { value: "no", label: "No" },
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
          Save Edit
        </Button>
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
      </Cluster>
    </Stack>
  );
}
