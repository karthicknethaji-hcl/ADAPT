// The New Initiative form (spec 04 FRM-01 to FRM-08), in both modes. It is used on /initiatives/new
// (nothing exists yet) and on an initiative that has no map (what was entered is shown again, HOM-09).
// The layout is the prototype's: the title and the mode switch above, one two-column panel, and the
// action row under it. Required fields are marked, the button stays off until the form is valid and a
// line beside it says what is missing (FRM-05).
import { useRef, useState } from "react";
import {
  ApiError,
  checkImport,
  downloadImportTemplate,
  type FormMode,
  type FrameForm,
  type FrameInputs,
  type ImportCheck,
} from "../../api/frame";
import {
  ActionRow,
  Banner,
  Button,
  Field,
  FileDrop,
  FormColumns,
  FormPage,
  PageHeader,
  Panel,
  PickOrType,
  SegmentedControl,
  Stack,
  TagInput,
  Text,
  TextArea,
  TextInput,
} from "../../ui";
import { INDUSTRIES } from "./industries";
import { KPI_MESSAGE, kpiRefusal } from "./kpi";

export interface DescribeFormInitial {
  mode: FormMode;
  name: string;
  industry: string;
  inputs: FrameInputs;
}

interface DescribeFormProps {
  initial?: DescribeFormInitial;
  /** Said above the form when something the person asked for was refused before it began, for
   * example "Live AI is switched off" after the initiative was made. */
  notice?: string | null;
  onGenerate: (form: FrameForm) => Promise<void>;
  onImport: (file: File, name: string, industry: string) => Promise<void>;
}

type FieldName = "name" | "industry" | "exercise_about" | "who_for" | "kpis" | "extra_context";
type Errors = Partial<Record<FieldName | "form", string>>;

const FIELDS: readonly string[] = [
  "name",
  "industry",
  "exercise_about",
  "who_for",
  "kpis",
  "extra_context",
];

const emptyInputs: FrameInputs = { exercise_about: "", who_for: [], kpis: [], extra_context: "" };

export function DescribeForm({ initial, notice, onGenerate, onImport }: DescribeFormProps) {
  const [mode, setMode] = useState<FormMode>(initial?.mode ?? "generate");
  const [name, setName] = useState(initial?.name ?? "");
  const [industry, setIndustry] = useState(initial?.industry ?? "");
  const [inputs, setInputs] = useState<FrameInputs>(initial?.inputs ?? emptyInputs);
  const [file, setFile] = useState<File | null>(null);
  const [check, setCheck] = useState<ImportCheck | null>(null);
  const [checking, setChecking] = useState(false);
  const [errors, setErrors] = useState<Errors>({});
  const [submitting, setSubmitting] = useState(false);
  // The latest file check; an answer for an earlier file is dropped.
  const checkNumber = useRef(0);

  const change = (update: Partial<FrameInputs>) => {
    setInputs((current) => ({ ...current, ...update }));
  };
  const clear = (field: FieldName | "form") => {
    setErrors((current) =>
      current[field] === undefined ? current : { ...current, [field]: undefined },
    );
  };

  const addFile = (files: File[]) => {
    const [first] = files;
    if (first === undefined) return;
    if (files.length > 1) {
      setErrors((current) => ({ ...current, form: "Add one workbook at a time." }));
      return;
    }
    const number = ++checkNumber.current;
    setFile(first);
    setCheck(null);
    setChecking(true);
    clear("form");
    checkImport(first).then(
      (answer) => {
        if (checkNumber.current !== number) return;
        setCheck(answer);
        setChecking(false);
      },
      (error: unknown) => {
        if (checkNumber.current !== number) return;
        setChecking(false);
        setFile(null);
        setErrors((current) => ({
          ...current,
          form: error instanceof Error ? error.message : "The file could not be checked.",
        }));
      },
    );
  };

  const chooseAnother = () => {
    checkNumber.current += 1;
    setFile(null);
    setCheck(null);
    setChecking(false);
  };

  const importReady = file !== null && check !== null && check.ok;
  const missing =
    name.trim() === "" || industry.trim() === ""
      ? "Add a name and an industry to continue."
      : mode === "generate"
        ? inputs.exercise_about.trim() === ""
          ? "Describe the exercise to continue."
          : null
        : importReady
          ? null
          : "Add the model to continue.";

  const submit = async () => {
    if (missing !== null || submitting) return;
    setSubmitting(true);
    setErrors({});
    try {
      if (mode === "generate") {
        await onGenerate({ ...inputs, mode, name, industry });
      } else if (file !== null) {
        await onImport(file, name, industry);
      }
    } catch (error: unknown) {
      const message = error instanceof Error ? error.message : "Nothing was saved.";
      const field = error instanceof ApiError ? error.field : null;
      setErrors(
        field !== null && FIELDS.includes(field)
          ? { [field]: message.replace(/^The backend refused the request \(HTTP \d+\)\. /, "") }
          : { form: message },
      );
    } finally {
      setSubmitting(false);
    }
  };

  const left = (
    <>
      <Field label="Initiative Name" required error={errors.name}>
        {(control) => (
          <TextInput
            {...control}
            value={name}
            onChange={(event) => {
              setName(event.target.value);
              clear("name");
            }}
          />
        )}
      </Field>
      <Field
        label="Industry"
        required
        hint="Pick from the list or type your own."
        error={errors.industry}
      >
        {(control) => (
          <PickOrType
            {...control}
            options={INDUSTRIES}
            value={industry}
            onChange={(event) => {
              setIndustry(event.target.value);
              clear("industry");
            }}
          />
        )}
      </Field>
      {mode === "generate" ? (
        <Field
          label="Who It Is For"
          optional
          hint="Roles or functions, if you know them. They are given to the map generator as context. Press Enter to add each one."
          error={errors.who_for}
        >
          {(control) => (
            <TagInput
              {...control}
              value={inputs.who_for}
              onChange={(next) => {
                change({ who_for: next });
                clear("who_for");
              }}
              removeLabel={(tag) => `Remove ${tag}`}
            />
          )}
        </Field>
      ) : null}
    </>
  );

  const right =
    mode === "generate" ? (
      <>
        <Field
          label="What the Exercise Is About"
          required
          hint="What is being looked at, what is not working, and what decision this feeds."
          error={errors.exercise_about}
        >
          {(control) => (
            <TextArea
              {...control}
              rows={4}
              value={inputs.exercise_about}
              onChange={(event) => {
                change({ exercise_about: event.target.value });
                clear("exercise_about");
              }}
            />
          )}
        </Field>
        <Field
          label="Current KPIs"
          optional
          hint="Names only, no figures. Press Enter to add each one."
          error={errors.kpis}
        >
          {(control) => (
            <TagInput
              {...control}
              value={inputs.kpis}
              onChange={(next) => {
                change({ kpis: next });
                clear("kpis");
              }}
              validate={kpiRefusal}
              onRefuse={(message) => setErrors((current) => ({ ...current, kpis: message }))}
              removeLabel={(tag) => `Remove ${tag}`}
            />
          )}
        </Field>
        <Field label="Anything Else We Should Know?" optional error={errors.extra_context}>
          {(control) => (
            <TextArea
              {...control}
              rows={2}
              value={inputs.extra_context}
              onChange={(event) => {
                change({ extra_context: event.target.value });
                clear("extra_context");
              }}
            />
          )}
        </Field>
      </>
    ) : (
      <ImportPanel
        file={file}
        check={check}
        checking={checking}
        onFiles={addFile}
        onChooseAnother={chooseAnother}
        onTemplateError={(message) => setErrors((current) => ({ ...current, form: message }))}
      />
    );

  return (
    <FormPage>
      <Stack gap="4">
        <PageHeader
          large
          title="New Initiative"
          description="Tell us about the exercise. The capability map starts from what you write."
          actions={
            <SegmentedControl
              variant="joined"
              label="How to get the capability map"
              value={mode}
              onChange={(next) => {
                setMode(next);
                setErrors({});
              }}
              options={[
                { value: "generate", label: "Generate It for Me" },
                { value: "import", label: "I Already Have One" },
              ]}
            />
          }
        />
        {notice ? (
          <Banner variant="error" title="The map was not started">
            {notice}
          </Banner>
        ) : null}
        {errors.form ? (
          <Banner variant="error" title="Nothing was saved">
            {errors.form}
          </Banner>
        ) : null}
        <Panel size="form">
          <FormColumns left={left} right={right} />
        </Panel>
        <ActionRow hint={missing ?? undefined}>
          <Button disabled={missing !== null || submitting} onClick={() => void submit()}>
            {mode === "generate" ? "Generate Capability Map" : "Import Model"}
          </Button>
        </ActionRow>
      </Stack>
    </FormPage>
  );
}

interface ImportPanelProps {
  file: File | null;
  check: ImportCheck | null;
  checking: boolean;
  onFiles: (files: File[]) => void;
  onChooseAnother: () => void;
  onTemplateError: (message: string) => void;
}

/** The right column in Import mode: the drop zone, then what the file holds (FRM-06, FRM-07). */
function ImportPanel({
  file,
  check,
  checking,
  onFiles,
  onChooseAnother,
  onTemplateError,
}: ImportPanelProps) {
  if (file !== null && check !== null) {
    return (
      <Stack gap="3">
        {check.ok ? (
          <Banner variant="success" icon="check" lead="Model added.">
            {check.summary ?? ""}. The counts match the totals declared in the file.
          </Banner>
        ) : (
          <Banner variant="error" lead="Model not added.">
            {check.problems.join(" ")} Nothing was kept.
          </Banner>
        )}
        <Text small>File: {file.name}</Text>
        {check.not_imported.length > 0 ? (
          <Text small>Not imported: {check.not_imported.join("; ")}.</Text>
        ) : null}
        {check.warnings.map((warning) => (
          <Text key={warning} small>
            {warning}
          </Text>
        ))}
        <div>
          <Button variant="tertiary" onClick={onChooseAnother}>
            Choose a different file
          </Button>
        </div>
      </Stack>
    );
  }
  return (
    <FileDrop
      title="Add Your Capability Model"
      description="A spreadsheet with your levels and capabilities. It is imported as you wrote it, not generated."
      accept=".xlsx"
      busy={checking}
      onFiles={onFiles}
    >
      <Button
        variant="tertiary"
        onClick={() => {
          downloadImportTemplate().catch((error: unknown) => {
            onTemplateError(
              error instanceof Error ? error.message : "The template could not be downloaded.",
            );
          });
        }}
      >
        Download the import template
      </Button>
    </FileDrop>
  );
}

export { KPI_MESSAGE };
