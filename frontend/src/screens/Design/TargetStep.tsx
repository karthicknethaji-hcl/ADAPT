// Step 1 of Design and Validate, "Which Target Solution?" (spec 06 DSV-01 to DSV-04; the prototype's
// `06-target-choice`, `06-describe-product` and `06-target-choice-suggest`): the title and its line, two
// choice cards side by side, then under them either the Describe the Product panel or the suggested
// solutions, and the foot with Continue. "Suggested solutions" are example names from general
// knowledge: they are not ranked, never described as meeting the target state, and every one carries
// "Basis: General Knowledge" and "Verify Externally" (DSV-03).
import { useState, type ReactNode } from "react";
import {
  pickSuggestion,
  saveTarget,
  suggestOptions,
  type DesignState,
  type SuggestedCategory,
  type SuggestedProduct,
  type TargetForm,
} from "../../api/design";
import { cancelRun } from "../../api/frame";
import {
  Banner,
  Button,
  Chip,
  Dock,
  Field,
  FormColumns,
  Heading,
  Panel,
  RadioCardGroup,
  ScreenFrame,
  Select,
  Stack,
  Text,
  TextInput,
  type RadioCardOption,
} from "../../ui";
import { DesignRunCard } from "./DesignRunCard";
import {
  choiceOf,
  DEPLOYMENTS,
  NOT_NAMED_NOTE,
  pickedOf,
  productAside,
  reasonOf,
  STANDS,
  typedLabel,
  type TargetChoice,
} from "./designModel";
import styles from "./Design.module.css";

const CHOICES: RadioCardOption[] = [
  {
    value: "have",
    title: "Yes, I Have One",
    description: "Describe the product so we can find the right documents.",
  },
  {
    value: "suggest",
    title: "No, Suggest Options",
    description: "See products that fit, based on your findings.",
  },
];

const SUGGEST_LINE =
  "Illustrative names from general knowledge. Verify externally. Choose the one to run the fit-gap against. The model’s knowledge may be out of date.";
export const HAVE_NOTE =
  "Many vendors sell several products under one name. These details tell them apart.";
export const CHOOSE_HINT = "Describe or choose a target solution to continue.";

interface FormValues {
  vendor: string;
  product: string;
  edition: string;
  version: string;
  deployment: string;
  stands: string;
}

const formOf = (state: DesignState): FormValues => ({
  vendor: state.target?.vendor ?? "",
  product: state.target?.product ?? "",
  edition: state.target?.edition ?? "",
  version: state.target?.version ?? "",
  deployment: state.target?.deployment ?? "Not Decided",
  stands: state.target?.stands ?? "Selected",
});

const orNull = (text: string): string | null => (text.trim() === "" ? null : text.trim());

const toBody = (form: FormValues): TargetForm => ({
  vendor: form.vendor.trim(),
  product: form.product.trim(),
  edition: orNull(form.edition),
  version: orNull(form.version),
  deployment: form.deployment,
  stands: form.stands,
});

/** Whether what is typed is what is saved already, so Continue need not save it again. */
const sameAsSaved = (state: DesignState, form: FormValues): boolean => {
  const saved = state.target;
  if (saved === null || saved.chosen_from === "suggestion") return false;
  const was = formOf(state);
  return (Object.keys(was) as (keyof FormValues)[]).every(
    (key) => was[key].trim() === form[key].trim(),
  );
};

interface TargetStepProps {
  state: DesignState;
  header: ReactNode;
  apply: (state: DesignState) => void;
  refresh: () => Promise<DesignState | null>;
  onContinue: () => void;
}

export function TargetStep({ state, header, apply, refresh, onContinue }: TargetStepProps) {
  const [choice, setChoice] = useState<TargetChoice | null>(
    () =>
      choiceOf(state.target) ??
      (state.run_kind === "suggest" || state.suggestions !== null ? "suggest" : null),
  );
  const [form, setForm] = useState<FormValues>(() => formOf(state));
  const [picked, setPicked] = useState<string | null>(() => pickedOf(state));
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<{ title: string; text: string } | null>(null);
  const frozen = state.phase.frozen;

  const change = (update: Partial<FormValues>) => setForm((current) => ({ ...current, ...update }));

  const typed = typedLabel(form.vendor, form.product);
  const ready = choice === "have" ? typed !== null : choice === "suggest" && picked !== null;
  const label =
    choice === "have"
      ? typed
      : choice === "suggest" && picked !== null
        ? state.target?.label
        : null;

  const pick = async (pickId: string) => {
    const before = picked;
    setPicked(pickId);
    setProblem(null);
    try {
      apply(await pickSuggestion(state.initiative_id, pickId));
    } catch (error: unknown) {
      setPicked(before);
      setProblem({
        title: "The target was not chosen",
        text: reasonOf(error, "The choice was not saved."),
      });
    }
  };

  const suggest = async () => {
    if (busy) return;
    setBusy(true);
    setProblem(null);
    try {
      apply(await suggestOptions(state.initiative_id));
    } catch (error: unknown) {
      setProblem({
        title: "Options were not suggested",
        text: reasonOf(error, "The suggestion could not be started."),
      });
    } finally {
      setBusy(false);
    }
  };

  const cancel = async () => {
    try {
      if (state.run) await cancelRun(state.initiative_id, state.run.run_id);
    } catch {
      // The run may have ended in the instant before Cancel; the next read says how it ended.
    }
    await refresh();
  };

  const proceed = async () => {
    if (!ready || busy) return;
    if (choice === "suggest" || frozen || sameAsSaved(state, form)) {
      onContinue();
      return;
    }
    setBusy(true);
    setProblem(null);
    try {
      apply(await saveTarget(state.initiative_id, toBody(form)));
      onContinue();
    } catch (error: unknown) {
      setProblem({
        title: "The target was not saved",
        text: reasonOf(error, "The target could not be saved."),
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScreenFrame
      header={header}
      dock={
        <Dock
          hint={label ? `Target: ${label}` : CHOOSE_HINT}
          action={
            <Button disabled={!ready || busy} onClick={() => void proceed()}>
              Continue
            </Button>
          }
        />
      }
    >
      <div className={styles.choice}>
        <Stack gap="4">
          {frozen && state.phase.frozen_sentence ? (
            <Banner variant="info">{state.phase.frozen_sentence}</Banner>
          ) : null}
          {problem ? (
            <Banner variant="error" title={problem.title} onDismiss={() => setProblem(null)}>
              {problem.text}
            </Banner>
          ) : null}
          <div>
            <Heading level={2} title>
              Which Target Solution?
            </Heading>
            <Text tone="muted">
              The fit-gap compares today&rsquo;s process with one target at a time.
            </Text>
          </div>
          <RadioCardGroup
            label="Target solution"
            layout="columns"
            options={CHOICES}
            value={choice}
            disabled={frozen}
            onChange={(value) => setChoice(value === "have" ? "have" : "suggest")}
          />
          {choice === "have" ? (
            <div className={styles.narrow}>
              <Panel title="Describe the Product">
                <Text small>{HAVE_NOTE}</Text>
                <FormColumns
                  left={
                    <>
                      <Field label="Vendor" required>
                        {(control) => (
                          <TextInput
                            {...control}
                            value={form.vendor}
                            disabled={frozen}
                            onChange={(event) => change({ vendor: event.target.value })}
                          />
                        )}
                      </Field>
                      <Field label="Module or Edition">
                        {(control) => (
                          <TextInput
                            {...control}
                            value={form.edition}
                            disabled={frozen}
                            onChange={(event) => change({ edition: event.target.value })}
                          />
                        )}
                      </Field>
                      <Field label="Deployment">
                        {(control) => (
                          <Select
                            {...control}
                            value={form.deployment}
                            disabled={frozen}
                            options={DEPLOYMENTS.map((word) => ({ value: word, label: word }))}
                            onChange={(event) => change({ deployment: event.target.value })}
                          />
                        )}
                      </Field>
                    </>
                  }
                  right={
                    <>
                      <Field label="Product" required>
                        {(control) => (
                          <TextInput
                            {...control}
                            value={form.product}
                            disabled={frozen}
                            onChange={(event) => change({ product: event.target.value })}
                          />
                        )}
                      </Field>
                      <Field label="Version or Release">
                        {(control) => (
                          <TextInput
                            {...control}
                            value={form.version}
                            disabled={frozen}
                            onChange={(event) => change({ version: event.target.value })}
                          />
                        )}
                      </Field>
                      <Field label="Where It Stands">
                        {(control) => (
                          <Select
                            {...control}
                            value={form.stands}
                            disabled={frozen}
                            options={STANDS.map((word) => ({ value: word, label: word }))}
                            onChange={(event) => change({ stands: event.target.value })}
                          />
                        )}
                      </Field>
                    </>
                  }
                />
              </Panel>
            </div>
          ) : null}
          {choice === "suggest" ? (
            <Panel title="Suggested solutions">
              <Text small>{SUGGEST_LINE}</Text>
              <Suggestions
                state={state}
                picked={picked}
                frozen={frozen}
                busy={busy}
                onSuggest={() => void suggest()}
                onPick={(pickId) => void pick(pickId)}
                onCancel={() => void cancel()}
              />
            </Panel>
          ) : null}
        </Stack>
      </div>
    </ScreenFrame>
  );
}

interface SuggestionsProps {
  state: DesignState;
  picked: string | null;
  frozen: boolean;
  busy: boolean;
  onSuggest: () => void;
  onPick: (pickId: string) => void;
  onCancel: () => void;
}

/** What the "No, Suggest Options" panel holds: the button, the run, or the suggestions. */
function Suggestions({
  state,
  picked,
  frozen,
  busy,
  onSuggest,
  onPick,
  onCancel,
}: SuggestionsProps) {
  const run = state.run_kind === "suggest" ? state.run : null;
  const going = run !== null && (run.status === "running" || run.status === "cancelling");
  if (run !== null && going) {
    return (
      <DesignRunCard
        kind="suggest"
        run={run}
        timings={state.timings}
        canRetry={false}
        onCancel={onCancel}
        onRetry={onSuggest}
      />
    );
  }
  const ended = run !== null && run.status !== "completed";
  if (state.suggestions === null || ended) {
    return (
      <Stack gap="3">
        {run !== null && ended ? (
          <DesignRunCard
            kind="suggest"
            run={run}
            timings={state.timings}
            canRetry={state.cannot_suggest_reason === null}
            busy={busy}
            onCancel={onCancel}
            onRetry={onSuggest}
          />
        ) : null}
        {state.suggestions === null ? (
          <div className={styles.ask}>
            <Button
              disabled={state.cannot_suggest_reason !== null || busy || frozen}
              onClick={onSuggest}
            >
              Suggest Options
            </Button>
            {state.cannot_suggest_reason !== null ? (
              <Text as="span" small>
                {state.cannot_suggest_reason}
              </Text>
            ) : null}
          </div>
        ) : null}
        {state.suggestions !== null ? (
          <SuggestionList state={state} picked={picked} frozen={frozen} onPick={onPick} />
        ) : null}
      </Stack>
    );
  }
  return <SuggestionList state={state} picked={picked} frozen={frozen} onPick={onPick} />;
}

const isNamed = (product: SuggestedProduct): boolean =>
  product.vendor !== null && product.product !== null;

function cardOf(product: SuggestedProduct): RadioCardOption {
  const considered = product.commonly_considered_for;
  return {
    value: product.pick_id,
    title: product.product ?? "",
    aside: productAside(product),
    description: product.fit_line,
    notes: [
      `Watch out for: ${product.watch_out}`,
      ...(considered.length > 0 ? [`Commonly considered for: ${considered.join(", ")}`] : []),
    ],
    extra: (
      <>
        <Chip variant="purple">Basis: General Knowledge</Chip>
        <Chip variant="amber">Verify Externally</Chip>
      </>
    ),
  };
}

function CategoryBlock({
  category,
  picked,
  frozen,
  onPick,
}: {
  category: SuggestedCategory;
  picked: string | null;
  frozen: boolean;
  onPick: (pickId: string) => void;
}) {
  const named = category.products.filter(isNamed);
  const kinds = category.products.filter((product) => !isNamed(product));
  return (
    <Stack gap="2">
      <Heading level={3} small>
        {category.category}
      </Heading>
      <Text small>{category.why_relevant}</Text>
      {named.length > 0 ? (
        <RadioCardGroup
          label={category.category}
          options={named.map(cardOf)}
          value={picked}
          disabled={frozen}
          onChange={onPick}
        />
      ) : null}
      {kinds.map((product) => (
        <div key={product.pick_id} className={styles.kind}>
          <Stack gap="1">
            <span className={styles.kindHead}>
              <strong>{product.solution_kind}</strong>
              <Text as="span" small>
                {product.deployment}
              </Text>
            </span>
            <Text>{product.fit_line}</Text>
            <Text small>Watch out for: {product.watch_out}</Text>
            <Text small>{NOT_NAMED_NOTE}</Text>
            <div className={styles.chips}>
              <Chip variant="purple">Basis: General Knowledge</Chip>
              <Chip variant="amber">Verify Externally</Chip>
            </div>
          </Stack>
        </div>
      ))}
    </Stack>
  );
}

function SuggestionList({
  state,
  picked,
  frozen,
  onPick,
}: {
  state: DesignState;
  picked: string | null;
  frozen: boolean;
  onPick: (pickId: string) => void;
}) {
  const suggestions = state.suggestions;
  if (suggestions === null) return null;
  return (
    <Stack gap="4">
      {suggestions.categories.map((category) => (
        <CategoryBlock
          key={category.category}
          category={category}
          picked={picked}
          frozen={frozen}
          onPick={onPick}
        />
      ))}
      {suggestions.notes.map((note) => (
        <Text key={note} small>
          {note}
        </Text>
      ))}
    </Stack>
  );
}
