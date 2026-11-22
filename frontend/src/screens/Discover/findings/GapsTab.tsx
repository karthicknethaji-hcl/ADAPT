// The Gaps and Questions tab (spec 05 DIS-33 to DIS-35; the prototype's two cards): the open items on
// the left, with a filter by type, a tick box that turns each into a workshop question, and "Add All
// High Priority"; the workshop questions on the right, which can be edited, reordered, added by hand
// and (when made here) removed. Every answer is stored by the backend; a download is built in M8 and
// has no button here. Not built here: Refine on the questions.
import { useEffect, useRef, useState } from "react";
import {
  addHighPriority,
  addQuestion,
  editQuestion,
  getGaps,
  getItemDetails,
  moveQuestion,
  removeQuestion,
  setItemQuestion,
  type GapsState,
  type OpenItemDetails,
  type OpenItemType,
  type Priority,
} from "../../../api/discoverFindings";
import type { DiscoverState } from "../../../api/discover";
import { DetailsContent, useSidePanel } from "../../../shell";
import {
  Banner,
  Button,
  Chip,
  Cluster,
  Field,
  Heading,
  LinkButton,
  NOT_RECORDED,
  OpenItemRow,
  QuestionCard,
  QuoteBox,
  SectionLabel,
  Stack,
  Text,
  TextArea,
  itemTypeVariant,
  useToast,
} from "../../../ui";
import { frozenReason } from "../processMapModel";
import { markAnnounced, unannounced } from "./announcedNotes";
import styles from "./Findings.module.css";
import { reasonOf, useLoaded } from "./useLoaded";

const ALL = "all";

interface GapsTabProps {
  state: DiscoverState;
  active: boolean;
  /** An item the Role Questions list asked to open. */
  focusItemId: string | null;
  /** Changes when something outside the tab changed the questions (a Refine proposal applied). */
  refreshKey?: number;
}

export function GapsTab({ state, active, focusItemId, refreshKey = 0 }: GapsTabProps) {
  const { load, apply, reload, retry } = useLoaded(
    (signal) => getGaps(state.initiative_id, signal),
    state.initiative_id,
    "Gaps and Questions could not be loaded.",
  );
  const seen = useRef(refreshKey);
  useEffect(() => {
    if (seen.current === refreshKey) return;
    seen.current = refreshKey;
    void reload();
  }, [refreshKey, reload]);
  if (load.status === "loading") return <Text>Loading gaps and questions.</Text>;
  if (load.status === "error") {
    return (
      <Banner
        variant="error"
        title="Gaps and Questions could not be loaded"
        action={<Button onClick={retry}>Retry</Button>}
      >
        {load.message}
      </Banner>
    );
  }
  return (
    <GapsBody
      state={state}
      gaps={load.value}
      apply={apply}
      active={active}
      focusItemId={focusItemId}
    />
  );
}

function GapsBody({
  state,
  gaps,
  apply,
  active,
  focusItemId,
}: {
  state: DiscoverState;
  gaps: GapsState;
  apply: (value: GapsState) => void;
  active: boolean;
  focusItemId: string | null;
}) {
  const initiativeId = state.initiative_id;
  const toast = useToast();
  const side = useSidePanel();
  const locked = state.phase.approved ? frozenReason(state.approval.version) : undefined;
  const [filter, setFilter] = useState<OpenItemType | typeof ALL>(ALL);
  const [selectedId, setSelectedId] = useState<string | null>(focusItemId);
  const [problem, setProblem] = useState<string | null>(null);
  const [composing, setComposing] = useState(false);
  const [draft, setDraft] = useState("");

  const shown = gaps.items.filter((item) => filter === ALL || item.type === filter);
  const selected = gaps.items.find((item) => item.id === selectedId) ?? null;

  const openDetails = side?.openDetails;
  const closeDetails = side?.closeDetails;
  const panel = side?.panel;
  useEffect(() => {
    if (active && selected) openDetails?.({ chip: selected.id, heading: selected.title });
  }, [active, selected, openDetails]);
  useEffect(() => {
    if (!active) closeDetails?.();
  }, [active, closeDetails]);
  const wasOpen = useRef(false);
  useEffect(() => {
    if (!active) {
      wasOpen.current = false;
      return;
    }
    if (panel === "details") wasOpen.current = true;
    else if (panel === "closed" && wasOpen.current) {
      wasOpen.current = false;
      setSelectedId(null);
    }
  }, [active, panel]);

  // The notes that say why a kind of item is missing are a toast, said once (FND-05): it hides by
  // itself after ten seconds, can be dismissed, and is not brought back once it has been shown.
  const notes = gaps.notes;
  useEffect(() => {
    if (!active) return;
    const fresh = unannounced(initiativeId, notes);
    if (fresh.length === 0) return;
    for (const note of fresh) markAnnounced(initiativeId, note);
    toast.show({
      kind: "warning",
      message: (
        <Stack gap="2">
          {fresh.map((note) => (
            <Text key={note}>{note}</Text>
          ))}
        </Stack>
      ),
    });
  }, [active, initiativeId, notes, toast]);

  /** Do a change and say so. Resolves true when it was kept, false when it was refused. */
  const run = async <T,>(work: () => Promise<T>, done: (value: T) => string | null) => {
    setProblem(null);
    try {
      const value = await work();
      const message = done(value);
      if (message) toast.show({ message });
      return true;
    } catch (failure: unknown) {
      setProblem(reasonOf(failure, "Nothing was changed."));
      return false;
    }
  };

  const tick = (itemId: string, included: boolean) =>
    run(
      async () => {
        const next = await setItemQuestion(initiativeId, itemId, included);
        apply(next);
        return next;
      },
      () =>
        included
          ? `${itemId} added to the workshop questions.`
          : `${itemId} taken out of the workshop questions.`,
    );

  const addHigh = () =>
    run(
      async () => {
        const result = await addHighPriority(initiativeId);
        apply(await getGaps(initiativeId));
        return result;
      },
      (result) =>
        result.added === 0
          ? "No new High priority item to add."
          : `Added ${result.added} High priority ${result.added === 1 ? "item" : "items"}.${
              result.already > 0
                ? ` ${result.already} already ${result.already === 1 ? "was a question" : "were questions"}.`
                : ""
            }`,
    );

  const create = () =>
    run(
      async () => {
        apply(await addQuestion(initiativeId, draft.trim()));
        setDraft("");
        setComposing(false);
      },
      () => "Question added.",
    );

  return (
    <div className={styles.area}>
      {problem ? (
        <Banner variant="error" title="Nothing was changed" onDismiss={() => setProblem(null)}>
          {problem}
        </Banner>
      ) : null}
      <div className={styles.columns}>
        <section className={`${styles.frame} ${styles.paneA}`} aria-labelledby="gaps-items">
          <div className={styles.paneHead}>
            <Heading level={2} id="gaps-items">
              Open Items ({gaps.items.length})
            </Heading>
            <LinkButton
              disabled={locked !== undefined || gaps.high_count === 0}
              title={
                locked ?? (gaps.high_count === 0 ? "No open item is recorded as High." : undefined)
              }
              onClick={() => void addHigh()}
            >
              Add All High Priority
            </LinkButton>
          </div>
          <div className={styles.pills} role="group" aria-label="Filter open items">
            <Button variant="pill" pressed={filter === ALL} onClick={() => setFilter(ALL)}>
              All
            </Button>
            {gaps.types.map((type) => (
              <Button
                key={type}
                variant="pill"
                pressed={filter === type}
                onClick={() => setFilter(type)}
              >
                {type}
              </Button>
            ))}
          </div>
          <div className={styles.paneBody}>
            {shown.length === 0 ? (
              <Text tone="muted">No open items of this kind.</Text>
            ) : (
              <ul className={styles.list}>
                {shown.map((item) => (
                  <li key={item.id}>
                    <OpenItemRow
                      id={item.id}
                      type={item.type}
                      chip={item.chip}
                      title={item.title}
                      included={item.in_questions}
                      locked={locked}
                      selected={selectedId === item.id}
                      onSelect={() => setSelectedId(item.id)}
                      onInclude={(included) => void tick(item.id, included)}
                    />
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        <section className={`${styles.frame} ${styles.paneB}`} aria-labelledby="gaps-questions">
          <div className={styles.paneHead}>
            <Heading level={2} id="gaps-questions">
              Workshop Questions ({gaps.questions.length})
            </Heading>
            <Button
              variant="secondary"
              disabled={locked !== undefined || composing}
              title={locked}
              onClick={() => setComposing(true)}
            >
              Add a Question
            </Button>
          </div>
          <div className={styles.paneBody}>
            {composing ? (
              <div className={styles.composer}>
                <Field label="Question" required>
                  {(field) => (
                    <TextArea
                      {...field}
                      rows={2}
                      value={draft}
                      onChange={(event) => setDraft(event.target.value)}
                    />
                  )}
                </Field>
                <Cluster gap="3">
                  <Button disabled={draft.trim() === ""} onClick={() => void create()}>
                    Add Question
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() => {
                      setComposing(false);
                      setDraft("");
                    }}
                  >
                    Cancel
                  </Button>
                </Cluster>
              </div>
            ) : null}
            {gaps.questions.length === 0 && !composing ? (
              <div className={styles.empty}>
                <Text tone="muted">
                  Tick open items on the left. Each one becomes a question here that you can edit
                  and reorder.
                </Text>
              </div>
            ) : (
              <ol className={styles.questions}>
                {gaps.questions.map((question, index) => (
                  <QuestionCard
                    key={question.id}
                    number={question.number}
                    sourceLabel={question.source_label}
                    sourceKind={question.source_kind}
                    priority={question.priority}
                    text={question.text}
                    isFirst={index === 0}
                    isLast={index === gaps.questions.length - 1}
                    canRemove={question.can_remove}
                    locked={locked}
                    extra={question.edited ? <Chip variant="blue">Edited</Chip> : undefined}
                    onText={(text) =>
                      run(
                        async () => {
                          await editQuestion(initiativeId, question.id, { text });
                          apply(await getGaps(initiativeId));
                        },
                        () => `Question ${question.number} saved.`,
                      )
                    }
                    onPriority={(priority: Priority) =>
                      void run(
                        async () => {
                          await editQuestion(initiativeId, question.id, { priority });
                          apply(await getGaps(initiativeId));
                        },
                        () => `Priority of question ${question.number} set to ${priority}.`,
                      )
                    }
                    onMove={(direction) =>
                      void run(
                        async () => apply(await moveQuestion(initiativeId, question.id, direction)),
                        () => null,
                      )
                    }
                    onRemove={() =>
                      void run(
                        async () => apply(await removeQuestion(initiativeId, question.id)),
                        () => `Question ${question.number} removed.`,
                      )
                    }
                  />
                ))}
              </ol>
            )}
          </div>
        </section>
      </div>
      {active ? (
        <DetailsContent>
          {selected === null ? (
            <Text tone="muted">
              Select a step, a capability or an open item to see its source, quote and checks.
            </Text>
          ) : (
            <ItemPanel key={selected.id} initiativeId={initiativeId} itemId={selected.id} />
          )}
        </DetailsContent>
      ) : null}
    </div>
  );
}

function ItemPanel({ initiativeId, itemId }: { initiativeId: string; itemId: string }) {
  const { load, retry } = useLoaded<OpenItemDetails>(
    (signal) => getItemDetails(initiativeId, itemId, signal),
    `${initiativeId}/${itemId}`,
    "The open item could not be loaded.",
  );
  if (load.status === "loading") return <Text>Loading the open item.</Text>;
  if (load.status === "error") {
    return (
      <Banner
        variant="error"
        title="The open item could not be loaded"
        action={<Button onClick={retry}>Retry</Button>}
      >
        {load.message}
      </Banner>
    );
  }
  const item = load.value;
  return (
    <Stack gap="3">
      <div className={styles.inline}>
        <Chip variant={itemTypeVariant(item.type)}>{item.type}</Chip>
        <Chip variant="plain">{item.chip ?? NOT_RECORDED}</Chip>
      </div>
      <SectionLabel>What the Sources Say</SectionLabel>
      {item.says.length === 0 ? (
        <Text tone="muted">{NOT_RECORDED}</Text>
      ) : (
        <ul className={styles.list}>
          {item.says.map((text, index) => (
            <li key={`${index}-${text}`}>
              <QuoteBox>{text}</QuoteBox>
            </li>
          ))}
        </ul>
      )}
      <SectionLabel>Question to Ask</SectionLabel>
      <Text>{item.question ?? NOT_RECORDED}</Text>
    </Stack>
  );
}
