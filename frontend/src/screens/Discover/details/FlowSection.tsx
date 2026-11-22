// The Flow section of the step Details (spec 05 DIS-13, DIS-14; the prototype's From and To rows): the
// steps before and after, each a link that chooses that step, an "Added by You" chip where a person
// added the flow, and a remove button of 44 px. Removing a flow the sources state needs a reason
// (R8); removing one the person added needs none. Add Previous Step and Add Next Step start connect
// mode. A flow that goes back to an earlier stage says so here, because the map does not draw it (R13).
import { useEffect, useRef, useState, type Ref } from "react";
import type { FlowChip, StepDetails } from "../../../api/discoverMap";
import {
  Banner,
  Button,
  Chip,
  Cluster,
  Field,
  LinkButton,
  SectionLabel,
  Stack,
  Text,
  TextArea,
} from "../../../ui";
import styles from "./Details.module.css";

export interface FlowPair {
  from: string;
  to: string;
}

interface FlowSectionProps {
  details: StepDetails;
  /** Nothing can be changed: the baseline is approved. */
  locked: boolean;
  /** A removal asked for from the map's red x on a flow the sources state: its reason is asked here. */
  removeRequest: FlowPair | null;
  onSelect: (stepId: string) => void;
  onConnect: (direction: "prev" | "next") => void;
  /** Remove a flow. Rejects with the backend's refusal. */
  onRemove: (pair: FlowPair, reason: string | undefined) => Promise<void>;
  onRequestDone: () => void;
}

const samePair = (a: FlowPair | null, b: FlowPair): boolean =>
  a !== null && a.from === b.from && a.to === b.to;

export function FlowSection({
  details,
  locked,
  removeRequest,
  onSelect,
  onConnect,
  onRemove,
  onRequestDone,
}: FlowSectionProps) {
  const [asking, setAsking] = useState<FlowPair | null>(null);
  const addPrev = useRef<HTMLButtonElement>(null);
  const addNext = useRef<HTMLButtonElement>(null);
  // After a flow is removed its row is gone: focus goes to the Add button of the same side.
  const returnTo = useRef<"prev" | "next" | null>(null);

  // Asked for from the map, or from a row's own remove button here.
  const current = asking ?? removeRequest;

  useEffect(() => {
    const target = returnTo.current;
    if (target === null) return;
    returnTo.current = null;
    (target === "prev" ? addPrev : addNext).current?.focus({ preventScroll: true });
  }, [details]);

  const finish = () => {
    setAsking(null);
    onRequestDone();
  };

  const row = (
    side: "prev" | "next",
    label: string,
    chips: FlowChip[],
    empty: string,
    add: string,
    ref: Ref<HTMLButtonElement>,
  ) => (
    <div className={styles.flowRow}>
      <span className={styles.flowLabel}>
        <Text small tone="muted" as="span">
          {label}
        </Text>
      </span>
      <div className={styles.flowBody}>
        {chips.length === 0 ? <span className={styles.flowEnd}>{empty}</span> : null}
        {chips.map((chip) => {
          const pair: FlowPair =
            side === "prev"
              ? { from: chip.step_id, to: details.id }
              : { from: details.id, to: chip.step_id };
          return (
            <Stack gap="2" key={`${pair.from}>${pair.to}`}>
              <div className={styles.flowItem}>
                <div className={styles.flowStep}>
                  <LinkButton onClick={() => onSelect(chip.step_id)}>
                    {chip.step_id} {chip.label}
                  </LinkButton>
                  {/* Under the link, so the remove button stays beside it: in the narrow panel the
                      chip beside the link pushed the button onto a line of its own. */}
                  {chip.added_by_you ? <Chip variant="purple">Added by You</Chip> : null}
                  {chip.inferred === true ? <Chip variant="blue">Order inferred</Chip> : null}
                </div>
                <Button
                  variant="secondary"
                  iconOnly
                  icon="close"
                  disabled={locked}
                  onClick={() => {
                    if (chip.kind === "added") {
                      returnTo.current = side;
                      void onRemove(pair, undefined).catch(() => {
                        returnTo.current = null;
                        setAsking(pair);
                      });
                    } else {
                      setAsking(pair);
                    }
                  }}
                >
                  {`Remove the flow from ${pair.from} to ${pair.to}`}
                </Button>
              </div>
              {chip.backward ? (
                <Text small tone="muted">
                  This flow goes back to an earlier stage. The map does not draw it.
                </Text>
              ) : null}
              {samePair(current, pair) ? (
                <RemoveForm
                  pair={pair}
                  added={chip.kind === "added"}
                  onCancel={finish}
                  onRemove={async (reason) => {
                    returnTo.current = side;
                    try {
                      await onRemove(pair, reason);
                      finish();
                    } catch (failure: unknown) {
                      returnTo.current = null;
                      throw failure;
                    }
                  }}
                />
              ) : null}
            </Stack>
          );
        })}
        <div>
          <LinkButton ref={ref} disabled={locked} onClick={() => onConnect(side)}>
            {add}
          </LinkButton>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <SectionLabel>Flow</SectionLabel>
      <Stack gap="2">
        {row("prev", "From", details.flow_from, "Start of the flow", "Add Previous Step", addPrev)}
        {row("next", "To", details.flow_to, "End of this sequence", "Add Next Step", addNext)}
      </Stack>
    </>
  );
}

function RemoveForm({
  pair,
  added,
  onCancel,
  onRemove,
}: {
  pair: FlowPair;
  /** The person added this flow: a reason is optional. A refused direct removal opens this form. */
  added: boolean;
  onCancel: () => void;
  onRemove: (reason: string) => Promise<void>;
}) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const box = useRef<HTMLTextAreaElement>(null);
  useEffect(() => box.current?.focus({ preventScroll: true }), []);
  return (
    <div className={styles.removeForm}>
      <Text small>
        {added
          ? "You added this flow."
          : "The sources state this flow. It stays in the history with your reason."}{" "}
        Flow from {pair.from} to {pair.to}.
      </Text>
      <Field label="Reason for Removing the Flow" required={!added}>
        {(control) => (
          <TextArea
            {...control}
            ref={box}
            rows={2}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        )}
      </Field>
      {error ? (
        <Banner variant="error" title="The flow was not removed">
          {error}
        </Banner>
      ) : null}
      <Cluster gap="3">
        <Button
          variant="danger"
          disabled={!added && reason.trim() === ""}
          onClick={() => {
            setError(null);
            onRemove(reason).catch((failure: unknown) =>
              setError(failure instanceof Error ? failure.message : "The flow was not removed."),
            );
          }}
        >
          Remove Flow
        </Button>
        <Button variant="secondary" onClick={onCancel}>
          Cancel
        </Button>
      </Cluster>
    </div>
  );
}
