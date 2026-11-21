// The Add Step form (spec 05 DIS-13; the prototype's "Add a Step" form): a step the documents do not
// show. It is labelled "Not stated in source" and the person gives the reason. Role and Stage are
// chosen from the data's own lists; Comes After and Flows Into take a step id from the list or typed.
// Nothing is added unless the whole step and its connections are accepted: the refusal text is the
// backend's (a connection that runs right to left, a rejected step, two variants). The panel's
// header names the form, as the prototype's does; focus goes to the first field.
import { useEffect, useRef, useState } from "react";
import { ApiError, addStep, type MapLane, type StepDetails } from "../../../api/discoverMap";
import type { DiscoverFindings } from "../../../api/discover";
import {
  Banner,
  Button,
  Cluster,
  Field,
  PickOrType,
  Select,
  Stack,
  Text,
  TextArea,
} from "../../../ui";

interface AddStepFormProps {
  initiativeId: string;
  findings: DiscoverFindings;
  /** The variant being shown, to suggest a role of it first. undefined: all variants. */
  variant: string | null | undefined;
  /** The step was added; its Details come back. */
  onAdded: (details: StepDetails) => void;
  onCancel: () => void;
}

const roleLabel = (lane: MapLane, several: boolean): string =>
  several && lane.variant !== null ? `${lane.name} (${lane.variant})` : lane.name;

export function AddStepForm({
  initiativeId,
  findings,
  variant,
  onAdded,
  onCancel,
}: AddStepFormProps) {
  const lanes = findings.lanes.filter((lane) => !lane.not_stated);
  const several = findings.variants.length > 1;
  const suggested =
    lanes.find((lane) => variant !== undefined && lane.variant === variant) ?? lanes[0];
  const [label, setLabel] = useState("");
  const [lane, setLane] = useState(suggested?.id ?? "");
  const [stage, setStage] = useState(findings.stages[0]?.id ?? "");
  const [after, setAfter] = useState("");
  const [into, setInto] = useState("");
  const [named, setNamed] = useState(findings.variants[0] ?? "");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const first = useRef<HTMLTextAreaElement>(null);
  useEffect(() => first.current?.focus({ preventScroll: true }), []);

  const chosen = lanes.find((candidate) => candidate.id === lane);
  // A lane that belongs to no variant, on a map that names some, needs the variant said (the
  // reference initiative places a step by variant).
  const askVariant =
    chosen !== undefined && chosen.variant === null && findings.variants.length > 0;
  const ready = label.trim() !== "" && reason.trim() !== "" && lane !== "" && stage !== "" && !busy;
  const options = findings.steps
    .filter((step) => !step.rejected)
    .map((step) => ({ value: step.id, label: `${step.id} ${step.label}` }));

  const save = () => {
    setBusy(true);
    setError(null);
    const placeVariant = chosen?.variant ?? (askVariant ? named : null);
    addStep(initiativeId, {
      label: label.trim(),
      lane,
      stage,
      ...(after.trim() !== "" ? { comes_after: after.trim() } : {}),
      ...(into.trim() !== "" ? { flows_into: into.trim() } : {}),
      reason: reason.trim(),
      ...(placeVariant !== null && placeVariant !== "" ? { variant: placeVariant } : {}),
    }).then(onAdded, (failure: unknown) => {
      setBusy(false);
      setError(
        failure instanceof ApiError
          ? (failure.detail ?? failure.message)
          : failure instanceof Error
            ? failure.message
            : "The step was not added.",
      );
    });
  };

  return (
    <Stack gap="3">
      <Text tone="muted">
        Add a step the documents don&rsquo;t show. It is labelled &ldquo;Not Stated in Source&rdquo;
        and you give the reason.
      </Text>
      <Field label="Step Description" required>
        {(control) => (
          <TextArea
            {...control}
            ref={first}
            rows={2}
            value={label}
            onChange={(event) => setLabel(event.target.value)}
          />
        )}
      </Field>
      {lanes.length === 0 ? (
        <Banner variant="warning">
          This map has no roles to place a step in yet, so a step cannot be added.
        </Banner>
      ) : (
        <>
          <Field label="Role">
            {(control) => (
              <Select
                {...control}
                value={lane}
                onChange={(event) => setLane(event.target.value)}
                options={lanes.map((entry) => ({
                  value: entry.id,
                  label: roleLabel(entry, several),
                }))}
              />
            )}
          </Field>
          <Field label="Stage">
            {(control) => (
              <Select
                {...control}
                value={stage}
                onChange={(event) => setStage(event.target.value)}
                options={findings.stages.map((entry) => ({ value: entry.id, label: entry.name }))}
              />
            )}
          </Field>
          {askVariant ? (
            <Field label="Variant">
              {(control) => (
                <Select
                  {...control}
                  value={named}
                  onChange={(event) => setNamed(event.target.value)}
                  options={findings.variants.map((entry) => ({ value: entry, label: entry }))}
                />
              )}
            </Field>
          ) : null}
        </>
      )}
      <Field label="Comes After" optional hint="A step ID. Pick from the list or type it.">
        {(control) => (
          <PickOrType
            {...control}
            options={options}
            value={after}
            onChange={(event) => setAfter(event.target.value)}
          />
        )}
      </Field>
      <Field label="Flows Into" optional hint="A step ID. Pick from the list or type it.">
        {(control) => (
          <PickOrType
            {...control}
            options={options}
            value={into}
            onChange={(event) => setInto(event.target.value)}
          />
        )}
      </Field>
      {error ? (
        <Banner variant="error" title="The step was not added">
          {error}
        </Banner>
      ) : null}
      <Text small>You can also connect the step on the lane after adding it.</Text>
      <Field label="Why Is It Missing from the Documents?" required>
        {(control) => (
          <TextArea
            {...control}
            rows={2}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        )}
      </Field>
      <Cluster gap="3">
        <Button disabled={!ready} onClick={save}>
          Add Step
        </Button>
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
      </Cluster>
    </Stack>
  );
}
