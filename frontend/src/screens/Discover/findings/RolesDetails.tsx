// The Details panel of the Roles and RACI tab (spec 05 DIS-25, DIS-26, DIS-28, DIS-29, DIS-43; the
// prototype's panel for a cell, a step, a role, a rule and a conflict). Each panel reads what the
// backend stored and sends a change through it; the tab then reads its state again. While the baseline
// is frozen every control is off and says why. Document text is shown as text only.
import { useState } from "react";
import {
  commentOnCell,
  editCell,
  getRoleDetails,
  reviewCell,
  sendRuleToRequirements,
  setItemQuestion,
  setRowReviewed,
  type CellOut,
  type ConflictOut,
  type Letter,
  type RolesState,
  type RowOut,
  type RuleOut,
} from "../../../api/discoverFindings";
import {
  Banner,
  Button,
  Checkbox,
  Chip,
  Cluster,
  DetailList,
  Field,
  LinkButton,
  NOT_RECORDED,
  QuoteBox,
  RaciLetter,
  ReviewActions,
  SectionLabel,
  Stack,
  Text,
  TextArea,
  useToast,
} from "../../../ui";
import styles from "./Findings.module.css";
import { FLAG_WORDS, findCell, RULE_MUST_HAVE_NOTE } from "./rolesModel";
import { reasonOf, useLoaded } from "./useLoaded";

export type RolesSelection =
  | { kind: "cell"; rowId: string; roleId: string }
  | { kind: "row"; rowId: string }
  | { kind: "role"; id: string }
  | { kind: "rule"; id: string }
  | { kind: "conflict"; id: string };

interface PanelProps {
  initiativeId: string;
  state: RolesState;
  /** The sentence for a change to the approved map, or undefined while changes are allowed. */
  locked: string | undefined;
  onSelect: (selection: RolesSelection) => void;
  /** A change was kept: read the tab again. */
  onChanged: () => Promise<void>;
  onShowStep: (stepId: string) => void;
}

const LETTERS: Letter[] = ["R", "A", "C", "I"];
const MEANING: Record<Letter, string> = {
  R: "Responsible",
  A: "Accountable",
  C: "Consulted",
  I: "Informed",
};

/** Where one letter comes from: its own source and location, never another role's. */
function letterFoot(item: { source_id: string; location: string }): string {
  const parts = [item.source_id, item.location].filter((part) => part.trim() !== "");
  return parts.length === 0 ? NOT_RECORDED : parts.join(", ");
}

function Comments({ items }: { items: readonly string[] }) {
  if (items.length === 0) return null;
  return (
    <ul className={styles.list}>
      {items.map((text, index) => (
        <li key={`${index}-${text}`}>
          <Text small as="span">
            <strong>You</strong>
          </Text>
          <Text>{text}</Text>
        </li>
      ))}
    </ul>
  );
}

function BasisChip({ kind, basis }: { kind: "stated" | "inferred" | "added"; basis: string }) {
  return (
    <Chip variant={kind === "added" ? "purple" : kind === "inferred" ? "amber" : "green"}>
      {basis}
    </Chip>
  );
}

// --- a cell --------------------------------------------------------------------------------------

function CellEditForm({
  cell,
  onSave,
  onCancel,
}: {
  cell: CellOut | null;
  onSave: (letters: Letter[], reason: string) => Promise<void>;
  onCancel: () => void;
}) {
  const held = new Set((cell?.letters ?? []).filter((item) => !item.rejected).map((i) => i.letter));
  const [chosen, setChosen] = useState<Set<Letter>>(new Set(held));
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const letters = LETTERS.filter((letter) => chosen.has(letter));
  const changed = letters.length !== held.size || letters.some((letter) => !held.has(letter));
  const ready = changed && reason.trim() !== "" && !busy;
  const toggle = (letter: Letter, on: boolean) => {
    const next = new Set(chosen);
    if (on) next.add(letter);
    else next.delete(letter);
    setChosen(next);
  };
  const save = () => {
    setBusy(true);
    setError(null);
    onSave(letters, reason.trim()).catch((failure: unknown) => {
      setBusy(false);
      setError(reasonOf(failure, "Nothing was changed."));
    });
  };
  return (
    <Stack gap="3">
      <Text small>
        Pick the letters. A change is saved as a correction and the original stays in the history.
      </Text>
      <div role="group" aria-label="Letters">
        {LETTERS.map((letter) => (
          <Checkbox
            key={letter}
            checked={chosen.has(letter)}
            onChange={(on) => toggle(letter, on)}
            label={
              <span className={styles.inline}>
                <RaciLetter letter={letter} kind={held.has(letter) ? "stated" : "added"} />
                {MEANING[letter]}
              </span>
            }
          />
        ))}
      </div>
      <Field label="Reason for the Change" required>
        {(field) => (
          <TextArea
            {...field}
            rows={2}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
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

export function CellPanel({
  initiativeId,
  state,
  locked,
  rowId,
  roleId,
  onChanged,
  onShowStep,
}: PanelProps & { rowId: string; roleId: string }) {
  const toast = useToast();
  const row = state.rows.find((candidate) => candidate.id === rowId);
  const role = state.roles.find((candidate) => candidate.id === roleId);
  const cell = findCell(state.rows, rowId, roleId);
  const [editing, setEditing] = useState(false);
  const [comment, setComment] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  if (!row || !role) return <Text>This cell is no longer in the matrix.</Text>;

  const kept = (cell?.letters ?? []).filter((item) => !item.rejected);
  const first = kept[0] ?? cell?.letters[0];
  const run = async (work: () => Promise<unknown>, done: string) => {
    setProblem(null);
    try {
      await work();
      await onChanged();
      toast.show({ message: done });
    } catch (failure: unknown) {
      setProblem(reasonOf(failure, "Nothing was changed."));
    }
  };
  const review = (action: "accept" | "reject" | "reset", done: string) =>
    run(() => reviewCell(initiativeId, rowId, roleId, action), done);
  const label = `${role.name}, ${row.id}`;
  const label2 = cell?.review_label ?? "Nothing Stated";

  return (
    <Stack gap="3">
      <SectionLabel first>Source Text</SectionLabel>
      <QuoteBox highlight={Boolean(first?.quote)}>
        {first?.quote ? first.quote : <Text tone="muted">Not stated in source.</Text>}
      </QuoteBox>
      <DetailList
        items={[
          { label: "Role", value: role.name },
          { label: "Tier", value: role.tier ?? NOT_RECORDED },
          { label: "Step", value: `${row.id} ${row.label}` },
          { label: "Source", value: first ? letterFoot(first) : (row.foot ?? NOT_RECORDED) },
        ]}
      />
      <SectionLabel>Assignment</SectionLabel>
      {cell === null || cell.letters.length === 0 ? (
        <Text tone="muted">No assignment is stated in the source for this role.</Text>
      ) : (
        <ul className={styles.letters}>
          {cell.letters.map((item) => (
            <li key={item.unit_id} className={styles.letterLine}>
              <RaciLetter letter={item.letter} kind={item.kind} rejected={item.rejected} />
              <span className={styles.letterText}>
                <span className={styles.inline}>
                  <strong>{item.meaning}</strong>
                  <BasisChip kind={item.kind} basis={item.basis} />
                  <Text small as="span">
                    {item.confidence} confidence
                  </Text>
                  {item.rejected ? <Chip variant="red">Rejected</Chip> : null}
                </span>
                {item.verb ? <Text small>Source verb: “{item.verb}”</Text> : null}
                {item.note ? <Text small>Note: {item.note}</Text> : null}
              </span>
            </li>
          ))}
        </ul>
      )}
      {cell?.original !== null && cell?.original !== undefined ? (
        <Text small>
          Original from the source: {cell.original}. Reason for the change:{" "}
          {cell.edit_reason ?? NOT_RECORDED}
        </Text>
      ) : null}

      <SectionLabel>Review</SectionLabel>
      {problem ? (
        <Banner variant="error" title="Nothing was changed" onDismiss={() => setProblem(null)}>
          {problem}
        </Banner>
      ) : null}
      {editing ? (
        <>
          <div>
            <Chip variant="blue">{label2}</Chip>
          </div>
          <CellEditForm
            cell={cell}
            onCancel={() => setEditing(false)}
            onSave={async (letters, reason) => {
              await editCell(initiativeId, rowId, roleId, letters, reason);
              await onChanged();
              setEditing(false);
              toast.show({ message: `Edited ${label}. The original stays in the history.` });
            }}
          />
        </>
      ) : (
        <ReviewActions
          review={cell?.review ?? "not_reviewed"}
          unitLabel={label}
          labelled={false}
          canAccept={cell?.can_accept ?? false}
          canEdit
          showComment={false}
          locked={locked}
          flags={cell?.needs_review ? <Chip variant="amber">Review</Chip> : undefined}
          onAccept={() => void review("accept", `${label} accepted.`)}
          onEdit={() => setEditing(true)}
          onReject={() => void review("reject", `${label} rejected.`)}
          onReset={() => void review("reset", `Review of ${label} reset.`)}
        />
      )}

      <SectionLabel>Comments</SectionLabel>
      <Comments items={cell?.comments ?? []} />
      <Field label="Add a Comment">
        {(field) => (
          <TextArea
            {...field}
            rows={2}
            disabled={locked !== undefined}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
          />
        )}
      </Field>
      <div>
        <Button
          variant="secondary"
          disabled={locked !== undefined || comment.trim() === "" || cell === null}
          onClick={() =>
            void run(async () => {
              await commentOnCell(initiativeId, rowId, roleId, comment.trim());
              setComment("");
            }, `Commented on ${label}.`)
          }
        >
          Add Comment
        </Button>
      </div>
      {locked ? (
        <Text small tone="muted">
          {locked}
        </Text>
      ) : null}
      {row.step_id ? (
        <div>
          <LinkButton onClick={() => onShowStep(row.step_id ?? "")}>Show on Process Map</LinkButton>
        </div>
      ) : null}
    </Stack>
  );
}

// --- a row ---------------------------------------------------------------------------------------

export function RowPanel({
  initiativeId,
  state,
  locked,
  rowId,
  onSelect,
  onChanged,
  onShowStep,
}: PanelProps & { rowId: string }) {
  const toast = useToast();
  const row: RowOut | undefined = state.rows.find((candidate) => candidate.id === rowId);
  const [problem, setProblem] = useState<string | null>(null);
  if (!row) return <Text>This row is no longer in the matrix.</Text>;
  const first = row.cells.flatMap((cell) => cell.letters).find((item) => item.quote);
  const roleName = (id: string): string => state.roles.find((r) => r.id === id)?.name ?? id;
  const mark = async (reviewed: boolean) => {
    setProblem(null);
    try {
      await setRowReviewed(initiativeId, row.id, reviewed);
      await onChanged();
      toast.show({
        message: reviewed ? `${row.id} marked as reviewed.` : `Mark on ${row.id} taken back.`,
      });
    } catch (failure: unknown) {
      setProblem(reasonOf(failure, "Nothing was changed."));
    }
  };
  return (
    <Stack gap="3">
      <SectionLabel first>Source Text</SectionLabel>
      <QuoteBox highlight={Boolean(first?.quote)}>
        {first?.quote ? first.quote : <Text tone="muted">Not stated in source.</Text>}
      </QuoteBox>
      <DetailList
        items={[
          { label: "Step", value: row.label },
          { label: "Permit Type", value: row.variant ?? NOT_RECORDED },
          { label: "Source", value: row.foot ?? NOT_RECORDED },
        ]}
      />
      <SectionLabel>Assignments</SectionLabel>
      {row.cells.length === 0 ? (
        <Text tone="muted">No role is stated for this step.</Text>
      ) : (
        <ul className={styles.list}>
          {row.cells.map((cell) => (
            <li key={cell.role_id}>
              <LinkButton
                onClick={() => onSelect({ kind: "cell", rowId: row.id, roleId: cell.role_id })}
              >
                {roleName(cell.role_id)}: {cell.letters.map((item) => item.letter).join(", ")}
              </LinkButton>
            </li>
          ))}
        </ul>
      )}
      {row.flags.length > 0 || row.needs_review ? (
        <>
          <SectionLabel>Flag</SectionLabel>
          <div className={styles.inline}>
            {row.flags.map((flag) => (
              <Chip key={flag} variant="amber">
                {flag}
              </Chip>
            ))}
            {row.needs_review && row.flags.length === 0 ? (
              <Chip variant="amber">Review</Chip>
            ) : null}
          </div>
          {row.flags.map((flag) => (
            <Text key={flag}>{FLAG_WORDS[flag]}</Text>
          ))}
          {problem ? (
            <Banner variant="error" title="Nothing was changed" onDismiss={() => setProblem(null)}>
              {problem}
            </Banner>
          ) : null}
          {row.reviewed_by_you ? (
            <Cluster gap="3">
              <Chip variant="green">Reviewed by You</Chip>
              <LinkButton disabled={locked !== undefined} onClick={() => void mark(false)}>
                Undo
              </LinkButton>
            </Cluster>
          ) : (
            <div>
              <Button
                variant="secondary"
                disabled={locked !== undefined}
                title={locked}
                onClick={() => void mark(true)}
              >
                Mark Row as Reviewed
              </Button>
            </div>
          )}
        </>
      ) : null}
      {row.step_id ? (
        <div>
          <LinkButton onClick={() => onShowStep(row.step_id ?? "")}>Show on Process Map</LinkButton>
        </div>
      ) : null}
    </Stack>
  );
}

// --- a role --------------------------------------------------------------------------------------

export function RolePanel({ initiativeId, state, id, onSelect }: PanelProps & { id: string }) {
  const { load, retry } = useLoaded(
    (signal) => getRoleDetails(initiativeId, id, signal),
    `${initiativeId}/${id}/${state.rows.length}`,
    "The role could not be loaded.",
  );
  if (load.status === "loading") return <Text>Loading the role.</Text>;
  if (load.status === "error") {
    return (
      <Banner
        variant="error"
        title="The role could not be loaded"
        action={<Button onClick={retry}>Retry</Button>}
      >
        {load.message}
      </Banner>
    );
  }
  const role = load.value;
  const c = role.counts;
  return (
    <Stack gap="3">
      <SectionLabel first>Status</SectionLabel>
      <div>
        <Chip
          variant={
            role.status_kind === "framed_found"
              ? "green"
              : role.status_kind === "documents"
                ? "blue"
                : "neutral"
          }
        >
          {role.status}
        </Chip>
      </div>
      <Text>{role.status_note}</Text>
      <DetailList
        items={[
          { label: "Tier", value: role.tier ?? NOT_RECORDED },
          { label: "RACI Letters", value: `R ${c.r}, A ${c.a}, C ${c.c}, I ${c.i}` },
        ]}
      />
      {role.involvement.length > 0 ? (
        <>
          <SectionLabel>RACI Involvement</SectionLabel>
          <ul className={styles.list}>
            {role.involvement.map((item) => (
              <li key={item.row_id}>
                <LinkButton
                  onClick={() => onSelect({ kind: "cell", rowId: item.row_id, roleId: role.id })}
                >
                  {item.row_id} {item.label} ({item.letters})
                </LinkButton>
              </li>
            ))}
          </ul>
        </>
      ) : null}
      {role.responsibilities.length > 0 ? (
        <>
          <SectionLabel>Responsibilities</SectionLabel>
          <ul className={styles.list}>
            {role.responsibilities.map((line, index) => (
              <li key={`${index}-${line.text}`}>
                <QuoteBox>{line.text}</QuoteBox>
                <span className={styles.foot}>{line.foot ?? NOT_RECORDED}</span>
              </li>
            ))}
          </ul>
        </>
      ) : null}
      {role.authority.length > 0 ? (
        <>
          <SectionLabel>Authority and Eligibility</SectionLabel>
          <ul className={styles.list}>
            {role.authority.map((line, index) => (
              <li key={`${index}-${line.text}`}>
                <QuoteBox>{line.text}</QuoteBox>
                <span className={styles.foot}>{line.foot ?? NOT_RECORDED}</span>
              </li>
            ))}
          </ul>
        </>
      ) : null}
      {role.rules.length > 0 ? (
        <>
          <SectionLabel>Rules That Name This Role</SectionLabel>
          <ul className={styles.list}>
            {role.rules.map((ruleId) => {
              const rule = state.rules.find((candidate) => candidate.id === ruleId);
              return (
                <li key={ruleId}>
                  <LinkButton onClick={() => onSelect({ kind: "rule", id: ruleId })}>
                    {ruleId} {rule?.rule_type ?? ""}
                  </LinkButton>
                </li>
              );
            })}
          </ul>
        </>
      ) : null}
      {role.question ? (
        <>
          <SectionLabel>Question to Ask</SectionLabel>
          <Text>{role.question}</Text>
        </>
      ) : null}
    </Stack>
  );
}

// --- a rule --------------------------------------------------------------------------------------

export function RulePanel({
  initiativeId,
  state,
  locked,
  rule,
  onSelect,
  onChanged,
}: PanelProps & { rule: RuleOut }) {
  const toast = useToast();
  const [problem, setProblem] = useState<string | null>(null);
  const names = rule.roles.map((id) => ({
    id,
    name: state.roles.find((r) => r.id === id)?.name ?? id,
  }));
  const send = async () => {
    setProblem(null);
    try {
      const made = await sendRuleToRequirements(initiativeId, rule.id);
      await onChanged();
      toast.show({ message: `${rule.id} sent to requirements as ${made.id}.` });
    } catch (failure: unknown) {
      setProblem(reasonOf(failure, "The rule was not sent."));
    }
  };
  return (
    <Stack gap="3">
      <SectionLabel first>Rule Text</SectionLabel>
      <QuoteBox highlight>{rule.statement}</QuoteBox>
      <DetailList
        items={[
          { label: "Type", value: rule.rule_type },
          { label: "Source", value: rule.foot ?? NOT_RECORDED },
          { label: "Basis", value: rule.basis },
          {
            label: "Must-Have",
            value: rule.must_have
              ? `${rule.must_have} (${rule.must_have_status ?? "proposed"})`
              : NOT_RECORDED,
          },
        ]}
      />
      <Text small>{RULE_MUST_HAVE_NOTE}</Text>
      {rule.criteria && rule.criteria.length > 0 ? (
        <Text>Criteria that fired: {rule.criteria.join(", ")}.</Text>
      ) : null}
      {rule.trigger_words && rule.trigger_words.length > 0 ? (
        <Text>Words that fired them: {rule.trigger_words.join(", ")}.</Text>
      ) : null}
      {rule.verify_externally ? (
        <Text>
          <Chip variant="neutral">Verify Externally</Chip> Legal and audit references are not
          checked by the product.
        </Text>
      ) : null}
      <SectionLabel>Applies To</SectionLabel>
      {names.length === 0 ? (
        <Text tone="muted">{NOT_RECORDED}</Text>
      ) : (
        <ul className={styles.list}>
          {names.map((entry) => (
            <li key={entry.id}>
              <LinkButton onClick={() => onSelect({ kind: "role", id: entry.id })}>
                {entry.name}
              </LinkButton>
            </li>
          ))}
        </ul>
      )}
      <SectionLabel>Requirement</SectionLabel>
      {rule.requirement_id ? (
        <Text>
          Sent to requirements as <strong>{rule.requirement_id}</strong>.
        </Text>
      ) : (
        <>
          {problem ? (
            <Banner
              variant="error"
              title="The rule was not sent"
              onDismiss={() => setProblem(null)}
            >
              {problem}
            </Banner>
          ) : null}
          <div>
            <Button
              variant="secondary"
              disabled={locked !== undefined}
              title={locked}
              onClick={() => void send()}
            >
              Send to Requirements
            </Button>
          </div>
        </>
      )}
    </Stack>
  );
}

// --- a conflict ----------------------------------------------------------------------------------

export function ConflictPanel({
  initiativeId,
  state,
  locked,
  conflict,
  onSelect,
  onChanged,
}: PanelProps & { conflict: ConflictOut }) {
  const toast = useToast();
  const [problem, setProblem] = useState<string | null>(null);
  const toggle = async () => {
    if (conflict.item_id === null) return;
    setProblem(null);
    try {
      await setItemQuestion(initiativeId, conflict.item_id, !conflict.in_questions);
      await onChanged();
      toast.show({
        message: conflict.in_questions
          ? `${conflict.id} taken out of the workshop questions.`
          : `${conflict.id} added to the workshop questions.`,
      });
    } catch (failure: unknown) {
      setProblem(reasonOf(failure, "Nothing was changed."));
    }
  };
  return (
    <Stack gap="3">
      <SectionLabel first>What the Sources Say</SectionLabel>
      {conflict.says.length === 0 ? (
        <Text tone="muted">{NOT_RECORDED}</Text>
      ) : (
        <ul className={styles.list}>
          {conflict.says.map((text, index) => (
            <li key={`${index}-${text}`}>
              <QuoteBox>{text}</QuoteBox>
            </li>
          ))}
        </ul>
      )}
      <SectionLabel>Proposed Interpretation (Inferred)</SectionLabel>
      <Text>{conflict.interpretation ?? NOT_RECORDED}</Text>
      <SectionLabel>Roles Involved</SectionLabel>
      <ul className={styles.list}>
        {conflict.roles.map((id) => (
          <li key={id}>
            <LinkButton onClick={() => onSelect({ kind: "role", id })}>
              {state.roles.find((role) => role.id === id)?.name ?? id}
            </LinkButton>
          </li>
        ))}
      </ul>
      {problem ? (
        <Banner variant="error" title="Nothing was changed" onDismiss={() => setProblem(null)}>
          {problem}
        </Banner>
      ) : null}
      {conflict.item_id ? (
        <div>
          <Button
            variant="secondary"
            disabled={locked !== undefined}
            title={locked}
            onClick={() => void toggle()}
          >
            {conflict.in_questions ? "Remove from Workshop Questions" : "Add to Workshop Questions"}
          </Button>
        </div>
      ) : null}
    </Stack>
  );
}
