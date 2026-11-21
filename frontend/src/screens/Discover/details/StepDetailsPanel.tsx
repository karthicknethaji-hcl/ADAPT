// What the Details panel says about the selected process step (spec 05 DIS-15 to DIS-18; the
// prototype's step panel, section by section): Source Text, the fields, Flow, Roles, Evidence, Checks,
// Review, Comments and the closing note. A text step shows its passage highlighted; an image-read
// step shows the real page image and what the model read from it; a step a person added shows the
// reason it is missing from the documents. Every change is kept by the backend and logged; the
// panel takes the answer as it comes and asks the screen to read the state again, so the counts on
// the map and in the foot are never worked out here.
import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  checkPage,
  commentOnStep,
  disconnectSteps,
  editStep,
  reviewStep,
  type PageCheckResult,
  type PageCheckState,
  type StepDetails,
  type StepEdit,
  type StepReviewAction,
} from "../../../api/discoverMap";
import { pageImageUrl } from "../../../api/discover";
import type { DiscoverFindings } from "../../../api/discover";
import {
  Banner,
  Button,
  CheckList,
  Chip,
  ConfirmDialog,
  DetailList,
  Field,
  HistoryList,
  PageImage,
  QuoteBox,
  ReviewActions,
  SectionLabel,
  Stack,
  Text,
  TextArea,
  useToast,
  NOT_RECORDED,
} from "../../../ui";
import { openItemsOf } from "../processMapModel";
import {
  authorOf,
  capabilityLines,
  CLOSING_NOTE,
  confidenceText,
  controlPointText,
  historyItems,
  pageCheckWords,
  REJECTED_NOTE,
} from "./detailsModel";
import styles from "./Details.module.css";
import { FlowSection, type FlowPair } from "./FlowSection";
import { StepEditForm } from "./StepEditForm";
import { useStepDetails } from "./useStepDetails";

const reasonOf = (error: unknown, fallback: string): string => {
  if (error instanceof ApiError) return error.detail ?? error.message;
  return error instanceof Error ? error.message : fallback;
};

interface StepDetailsPanelProps {
  initiativeId: string;
  stepId: string;
  findings: DiscoverFindings;
  /** The state the findings came in. The Details are asked for again when it changes. */
  version: unknown;
  /** The baseline is approved: nothing here changes a step. */
  locked: boolean;
  /** The sentence for a change to the approved map (the backend's), shown beside what is off. */
  frozenReason: string;
  /** A removal of a flow the sources state, asked for from the map: the reason is asked here. */
  removeRequest: FlowPair | null;
  onRequestDone: () => void;
  onSelect: (stepId: string) => void;
  onConnect: (stepId: string, direction: "prev" | "next") => void;
  /** A change was kept: read the state again. */
  onChanged: () => Promise<void>;
}

export function StepDetailsPanel(props: StepDetailsPanelProps) {
  const { initiativeId, stepId, version } = props;
  const { load, apply, reload, retry } = useStepDetails(initiativeId, stepId, version);
  if (load.status === "loading") {
    return <Text tone="muted">Loading the details of {stepId}…</Text>;
  }
  if (load.status === "error") {
    return (
      <Banner
        variant="error"
        title={`The details of ${stepId} could not be loaded`}
        action={
          <Button variant="secondary" onClick={retry}>
            Retry
          </Button>
        }
      >
        {load.message}
      </Banner>
    );
  }
  return <Loaded {...props} details={load.details} apply={apply} reload={reload} />;
}

interface LoadedProps extends StepDetailsPanelProps {
  details: StepDetails;
  apply: (details: StepDetails) => void;
  reload: () => void;
}

function Loaded({
  initiativeId,
  findings,
  locked,
  frozenReason,
  removeRequest,
  onRequestDone,
  onSelect,
  onConnect,
  onChanged,
  details,
  apply,
  reload,
}: LoadedProps) {
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [shownPage, setShownPage] = useState<string | null>(null);
  const [comment, setComment] = useState("");
  const [asking, setAsking] = useState<{ page: PageCheckState; result: PageCheckResult } | null>(
    null,
  );
  const formArea = useRef<HTMLDivElement>(null);
  const reviewArea = useRef<HTMLDivElement>(null);
  const returnFocus = useRef(false);
  // The page that was just marked as checked. Its button goes once the new Details arrive, and a
  // dialog gives focus back to a button that is about to be gone, so focus is placed on the Details
  // panel itself (the place Review Next and Add Step use) when the page shows as checked (found in
  // the M5 end-to-end check, O11).
  const checkedPage = useRef<{ source: string; page: number } | null>(null);
  const rejectedByPerson = details.review === "rejected" && !details.rejected_by_check;

  useEffect(() => {
    if (editing) {
      formArea.current?.querySelector<HTMLElement>("textarea")?.focus({ preventScroll: true });
    } else if (returnFocus.current) {
      returnFocus.current = false;
      reviewArea.current
        ?.querySelector<HTMLElement>('button[aria-label^="Edit"]')
        ?.focus({ preventScroll: true });
    }
  }, [editing]);

  useEffect(() => {
    const waiting = checkedPage.current;
    if (waiting === null) return;
    const state = details.page_checks.find(
      (entry) => entry.source_id === waiting.source && entry.page === waiting.page,
    );
    if (state !== undefined && !state.checked && state.units_to_check > 0) return;
    checkedPage.current = null;
    reviewArea.current?.closest("aside")?.focus({ preventScroll: true });
  }, [details]);

  // Keep a kept change: show its answer, read the state again, say what happened.
  const keep = async (answer: StepDetails, message: string) => {
    apply(answer);
    await onChanged();
    toast.show({ message });
  };

  const review = async (action: StepReviewAction, message: string) => {
    setError(null);
    try {
      await keep(await reviewStep(initiativeId, details.id, action), message);
    } catch (failure: unknown) {
      setError(reasonOf(failure, "Nothing was changed."));
    }
  };

  const save = async (edit: StepEdit) => {
    let answer: StepDetails;
    try {
      answer = await editStep(initiativeId, details.id, edit);
    } catch (failure: unknown) {
      throw new Error(reasonOf(failure, "Nothing was changed."), { cause: failure });
    }
    returnFocus.current = true;
    setEditing(false);
    await keep(answer, `Changed ${details.id}. The change is logged.`);
  };

  const addComment = async () => {
    setError(null);
    try {
      const answer = await commentOnStep(initiativeId, details.id, comment.trim());
      setComment("");
      await keep(answer, `Comment added to ${details.id}.`);
    } catch (failure: unknown) {
      setError(reasonOf(failure, "The comment was not added."));
    }
  };

  const startCheck = async (page: PageCheckState) => {
    setError(null);
    try {
      const result = await checkPage(initiativeId, page.source_id, page.page, false);
      if (result.units_affected === 0) {
        // Nothing waits on this page: a dialog that marks 0 units would say nothing true.
        setError(`No unit on page ${page.page} of ${page.source_id} is waiting for a check.`);
        return;
      }
      setAsking({ page, result });
    } catch (failure: unknown) {
      setError(reasonOf(failure, "The page could not be checked."));
    }
  };

  const confirmCheck = async () => {
    if (asking === null) return;
    const { page, result } = asking;
    setAsking(null);
    try {
      await checkPage(initiativeId, page.source_id, page.page, true);
      checkedPage.current = { source: page.source_id, page: page.page };
      reload();
      await onChanged();
      toast.show({
        message: `Marked ${result.units_affected} ${result.units_affected === 1 ? "unit" : "units"} on page ${page.page} of ${page.source_id} as checked.`,
      });
    } catch (failure: unknown) {
      setError(reasonOf(failure, "The page was not marked as checked."));
    }
  };

  const removeFlow = async (pair: FlowPair, reason: string | undefined) => {
    try {
      await disconnectSteps(initiativeId, pair.from, pair.to, reason);
    } catch (failure: unknown) {
      throw new Error(reasonOf(failure, "The flow was not removed."), { cause: failure });
    }
    reload();
    await onChanged();
    toast.show({ message: `Removed the flow from ${pair.from} to ${pair.to}.` });
  };

  const first = details.evidence[0];
  const openItems = openItemsOf(findings, details.id);
  const frozenNote = frozenReason;
  const lockedReason = locked ? frozenNote : undefined;
  const words =
    asking === null
      ? null
      : pageCheckWords(
          asking.page.source_id,
          asking.page.page,
          asking.result.units_affected,
          asking.result.units_rejected_on_page,
        );

  return (
    <Stack gap="3">
      <SectionLabel first>Source Text</SectionLabel>
      {details.added_by_person ? (
        <QuoteBox>
          <Stack gap="1">
            <Text tone="muted">Not stated in source. Added by you.</Text>
            <Text>Reason: {details.added_reason ?? NOT_RECORDED}</Text>
          </Stack>
        </QuoteBox>
      ) : first !== undefined && first.mode === "vision" && first.page !== null ? (
        <Stack gap="2">
          <PageImage
            src={pageImageUrl(initiativeId, first.source_id, first.page)}
            alt={`Page ${first.page} of ${first.source_id}`}
          />
          <Text>The model read: &ldquo;{first.quote}&rdquo;</Text>
        </Stack>
      ) : first !== undefined ? (
        <QuoteBox highlight>{first.quote}</QuoteBox>
      ) : (
        <Text>{NOT_RECORDED}</Text>
      )}

      <DetailList
        items={[
          { label: "Variant", value: details.variant },
          { label: "Role", value: details.lane },
          { label: "Stage", value: details.stage },
          { label: "Basis", value: details.basis },
          { label: "Confidence", value: confidenceText(details) },
          { label: "Provenance", value: details.provenance_text },
          {
            label: "Capability",
            value: (
              <div className={styles.lines}>
                {capabilityLines(details).map((line) => (
                  <span key={line}>{line}</span>
                ))}
              </div>
            ),
          },
          { label: "Control point", value: controlPointText(details.control_point) },
        ]}
      />

      <FlowSection
        details={details}
        locked={locked}
        removeRequest={removeRequest}
        onRequestDone={onRequestDone}
        onSelect={onSelect}
        onConnect={(direction) => onConnect(details.id, direction)}
        onRemove={removeFlow}
      />

      <SectionLabel>Roles</SectionLabel>
      <Text>{NOT_RECORDED}</Text>

      {openItems.length > 0 ? (
        <>
          <SectionLabel>Open Items</SectionLabel>
          <ul className={styles.rows}>
            {openItems.map((item) => (
              <li key={item.id}>
                <Text>
                  <strong>{item.id}</strong> {item.kind}. {item.reason}
                </Text>
              </li>
            ))}
          </ul>
        </>
      ) : null}

      <SectionLabel>Evidence</SectionLabel>
      {details.evidence.length === 0 ? (
        <Text>{details.added_by_person ? "Not stated in source." : NOT_RECORDED}</Text>
      ) : (
        details.evidence.map((item, index) => {
          const key = `${item.unit_id ?? "step"}-${index}`;
          const shown = shownPage === key;
          return (
            <Stack gap="2" key={key}>
              <QuoteBox>
                <Stack gap="1">
                  <strong>
                    {item.source_file ?? item.source_id},{" "}
                    {item.page === null ? `page ${NOT_RECORDED}` : `page ${item.page}`}
                  </strong>
                  {item.line_index !== null ? (
                    <Text small tone="muted">
                      Line {item.line_index + 1} of the page text
                    </Text>
                  ) : null}
                  {item.relation_from_arrow ? (
                    <Text small tone="muted">
                      relation read from a drawn arrow
                    </Text>
                  ) : null}
                  {item.mode === "vision" ? (
                    <Text small tone="muted">
                      Read from the page image by the model. The quote check shows the words are in
                      that reading, not that they are on the page. A person checks the page.
                    </Text>
                  ) : null}
                  <Text>&ldquo;{item.quote}&rdquo;</Text>
                </Stack>
              </QuoteBox>
              {item.page !== null ? (
                <div>
                  <Button
                    variant="secondary"
                    // The source is in the name: two evidence items can show the same page number of
                    // different sources, and a screen reader would hear two identical buttons.
                    aria-label={`${shown ? "Hide" : "Show"} Page ${item.page} of ${item.source_id}`}
                    onClick={() => setShownPage(shown ? null : key)}
                  >
                    {shown ? `Hide Page ${item.page}` : `Show Page ${item.page}`}
                  </Button>
                </div>
              ) : null}
              {shown && item.page !== null ? (
                <PageImage
                  src={pageImageUrl(initiativeId, item.source_id, item.page)}
                  alt={`Page ${item.page} of ${item.source_id}`}
                />
              ) : null}
            </Stack>
          );
        })
      )}

      <SectionLabel>Checks</SectionLabel>
      {details.checks_recorded ? (
        <CheckList label={`Checks on ${details.id}`} items={details.checks} />
      ) : (
        <Text>No check was recorded for this step.</Text>
      )}
      {details.page_checks.map((page) =>
        page.checked ? (
          <Text key={`${page.source_id}-${page.page}`} small tone="muted">
            Page {page.page} of {page.source_id} was checked by you.
          </Text>
        ) : page.units_to_check > 0 ? (
          <div key={`${page.source_id}-${page.page}`}>
            <Button disabled={locked} onClick={() => void startCheck(page)}>
              {details.page_checks.filter((entry) => !entry.checked).length > 1
                ? `Mark Page ${page.page} of ${page.source_id} as Checked`
                : "Mark This Page as Checked"}
            </Button>
          </div>
        ) : null,
      )}

      <SectionLabel>Review</SectionLabel>
      {error ? (
        <Banner variant="error" title="Nothing was changed">
          {error}
        </Banner>
      ) : null}
      <div ref={reviewArea}>
        <Stack gap="2">
          {editing ? (
            <>
              <StateChips flags={details.flags} state={details} />
              <div ref={formArea}>
                <StepEditForm
                  details={details}
                  lanes={findings.lanes}
                  stages={findings.stages}
                  onSave={save}
                  onCancel={() => {
                    returnFocus.current = true;
                    setEditing(false);
                  }}
                />
              </div>
            </>
          ) : (
            <>
              <ReviewActions
                review={details.review}
                unitLabel={details.id}
                labelled={false}
                failedVerifier={details.rejected_by_check}
                canAccept={details.can_accept}
                canEdit={details.can_edit}
                canRestore={details.can_restore}
                showComment={false}
                locked={lockedReason}
                flags={details.flags.map((flag) => (
                  <Chip key={flag} variant="amber">
                    {flag}
                  </Chip>
                ))}
                onAccept={() => void review("accept", `${details.id} accepted.`)}
                onEdit={() => {
                  setError(null);
                  setEditing(true);
                }}
                onReject={() => void review("reject", `${details.id} rejected.`)}
                onRestore={() => void review("restore", `${details.id} restored.`)}
                onReset={() => void review("reset", `Review of ${details.id} reset.`)}
              />
              {details.original_label !== null && details.review === "edited" ? (
                <Text small>
                  Original: &ldquo;{details.original_label}&rdquo;. Reason:{" "}
                  {details.edit_reason ?? NOT_RECORDED}
                </Text>
              ) : null}
              {rejectedByPerson ? <Text small>{REJECTED_NOTE}</Text> : null}
            </>
          )}
        </Stack>
      </div>

      <SectionLabel>Comments</SectionLabel>
      {details.comments.length > 0 ? (
        <ul className={styles.rows}>
          {details.comments.map((entry, index) => (
            <li key={`${entry.at}-${index}`} className={styles.comment}>
              <Text small as="span">
                <strong>{authorOf(entry.actor)}</strong>
              </Text>
              <Text>{entry.text}</Text>
            </li>
          ))}
        </ul>
      ) : null}
      <Field label="Add a Comment">
        {(control) => (
          <TextArea
            {...control}
            rows={2}
            disabled={locked}
            value={comment}
            onChange={(event) => setComment(event.target.value)}
          />
        )}
      </Field>
      <div>
        <Button
          variant="secondary"
          disabled={locked || comment.trim() === ""}
          onClick={() => void addComment()}
        >
          Add Comment
        </Button>
      </div>
      {locked ? (
        <Text small tone="muted">
          {frozenNote}
        </Text>
      ) : null}

      <SectionLabel>History</SectionLabel>
      {details.history.length > 0 ? (
        <HistoryList label={`History of ${details.id}`} items={historyItems(details.history)} />
      ) : (
        <Text>Nothing has been done to this step yet.</Text>
      )}

      <Text small>{CLOSING_NOTE}</Text>

      <ConfirmDialog
        open={asking !== null}
        title={words?.title ?? ""}
        effect={words?.effect ?? ""}
        confirmVariant="primary"
        canUndo
        confirmLabel="Mark as Checked"
        onCancel={() => setAsking(null)}
        onConfirm={() => void confirmCheck()}
      />
    </Stack>
  );
}

/** The reasons a step needs review, as chips, while the Edit form replaces the review buttons. */
function StateChips({ flags, state }: { flags: readonly string[]; state: StepDetails }) {
  return (
    <div className={styles.flowItem}>
      <Chip variant="blue">{state.review_label}</Chip>
      {flags.map((flag) => (
        <Chip key={flag} variant="amber">
          {flag}
        </Chip>
      ))}
    </div>
  );
}
