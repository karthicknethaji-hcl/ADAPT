// Catalogue entries for the controls. Synthetic content only.
import { useRef, useState } from "react";
import {
  ActionRow,
  Button,
  Checkbox,
  Chip,
  ConfirmDialog,
  Field,
  FileButton,
  FileDrop,
  FormColumns,
  FormPage,
  KebabMenu,
  Menu,
  Panel,
  PickOrType,
  Popover,
  SegmentedControl,
  Select,
  SelectionBar,
  Stack,
  Tabs,
  TagInput,
  TextArea,
  TextInput,
  useToast,
  Text,
} from "../../../ui";
import { RaciKey } from "../../Discover/findings/RaciKey";
import type { CatalogueEntry } from "../types";

const noop = (): void => undefined;

function ViewSwitch() {
  const [view, setView] = useState<"cards" | "list">("cards");
  return (
    <SegmentedControl
      label="View"
      value={view}
      onChange={setView}
      options={[
        { value: "cards", label: "Cards", icon: "grid" },
        { value: "list", label: "List", icon: "list" },
      ]}
    />
  );
}

function ModeSwitch({ first }: { first: "generate" | "import" }) {
  const [mode, setMode] = useState<"generate" | "import">(first);
  return (
    <SegmentedControl
      variant="joined"
      label={`How to get the capability map, starting on ${first}`}
      value={mode}
      onChange={setMode}
      options={[
        { value: "generate", label: "Generate It for Me" },
        { value: "import", label: "I Already Have One" },
      ]}
    />
  );
}

const NO_FIGURES = "Names only. Leave the figures out.";

/** A working tag box: type a name and press Enter or a comma. A name with a digit is refused. */
function TagDemo({
  label,
  initial,
  hint = "Names only, no figures. Press Enter to add each one.",
  maxTags,
  disabled,
  showError,
  focusButton,
}: {
  label: string;
  initial: string[];
  hint?: string;
  maxTags?: number;
  disabled?: boolean;
  /** Start with the refusal showing, as it does after a figure is typed and Enter is pressed. */
  showError?: boolean;
  /** A button that puts the cursor in the box, to show the focused state on request. */
  focusButton?: boolean;
}) {
  const [tags, setTags] = useState(initial);
  const [error, setError] = useState<string | undefined>(showError ? NO_FIGURES : undefined);
  const wrapper = useRef<HTMLDivElement>(null);
  return (
    <Stack gap="2">
      <div ref={wrapper}>
        <Field label={label} hint={hint} error={error}>
          {(control) => (
            <TagInput
              {...control}
              value={tags}
              maxTags={maxTags}
              disabled={disabled}
              onChange={(next) => {
                setTags(next);
                setError(undefined);
              }}
              validate={(draft) => (/\d/.test(draft) ? NO_FIGURES : null)}
              onRefuse={setError}
            />
          )}
        </Field>
      </div>
      {focusButton ? (
        <div>
          <Button
            variant="secondary"
            onClick={() => wrapper.current?.querySelector("input")?.focus()}
          >
            Put the cursor in the box
          </Button>
        </div>
      ) : null}
    </Stack>
  );
}

/** A working drop zone: a chosen or dropped file is named under it. */
function FileDropDemo() {
  const [names, setNames] = useState<string[]>([]);
  return (
    <Stack gap="2">
      <FileDrop
        title="Add Your Capability Model"
        description="A spreadsheet with your levels and capabilities. It is imported as you wrote it, not generated."
        accept=".xlsx"
        onFiles={(files) => setNames(files.map((file) => file.name))}
      />
      <Text small tone="muted">
        {names.length > 0
          ? `Received: ${names.join(", ")}`
          : "Choose or drop a file to see it named here."}
      </Text>
    </Stack>
  );
}

const noFiles = () => undefined;

function CheckboxDemo({ start }: { start: boolean }) {
  const [checked, setChecked] = useState(start);
  return (
    <Checkbox
      label={`Synthetic acknowledgement, starting ${start ? "ticked" : "not ticked"}`}
      checked={checked}
      onChange={setChecked}
    />
  );
}

function DialogDemo({ canUndo }: { canUndo: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="danger" onClick={() => setOpen(true)}>
        {canUndo ? "Open a dialog that can be undone" : "Open the delete dialog"}
      </Button>
      <ConfirmDialog
        open={open}
        title="Delete this initiative?"
        removes="its capability map, documents, findings and deliverables"
        canUndo={canUndo}
        confirmLabel="Delete Initiative"
        onConfirm={() => setOpen(false)}
        onCancel={() => setOpen(false)}
      />
    </>
  );
}

function EffectDialogDemo() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="secondary" onClick={() => setOpen(true)}>
        Open a dialog about an action that deletes nothing
      </Button>
      <ConfirmDialog
        open={open}
        title="Create version 0.2?"
        effect="Nothing is removed. Version 0.1 stays frozen as it is, and version 0.2 opens as a draft you can change."
        confirmVariant="primary"
        canUndo={false}
        confirmLabel="Create Version 0.2"
        onConfirm={() => setOpen(false)}
        onCancel={() => setOpen(false)}
      />
    </>
  );
}

function ToastDemo() {
  const toast = useToast();
  return (
    <>
      <Button variant="secondary" onClick={() => toast.show({ message: "Initiative renamed." })}>
        Show a toast
      </Button>
      <Button
        variant="secondary"
        onClick={() => toast.show({ message: "Cancelled generation.", kind: "warning" })}
      >
        Show a warning
      </Button>
      <Button
        variant="secondary"
        onClick={() =>
          toast.show({
            message: "The change could not be kept. Nothing was changed.",
            kind: "error",
          })
        }
      >
        Show an error
      </Button>
      <Button
        variant="secondary"
        onClick={() =>
          toast.show({ message: "Initiative removed.", undo: { label: "Undo", onUndo: () => {} } })
        }
      >
        Show a toast with Undo
      </Button>
    </>
  );
}

const ACTIONS = [
  { id: "rename", label: "Rename", icon: "edit" as const },
  { id: "delete", label: "Delete", icon: "delete" as const, danger: true },
];

export const CONTROL_ENTRIES: CatalogueEntry[] = [
  {
    id: "field",
    title: "Field, TextInput and Select",
    covers: ["Field", "TextInput", "Select"],
    description:
      "One Field wraps every control: a visible label (never a placeholder), a hint, an error, and a required marker in words.",
    states: [
      {
        name: "Plain",
        render: () => (
          <Field label="Initiative name">{(control) => <TextInput {...control} />}</Field>
        ),
      },
      {
        name: "With a hint, required",
        render: () => (
          <Field label="Industry" hint="Pick one or type your own." required>
            {(control) => <TextInput {...control} />}
          </Field>
        ),
      },
      {
        name: "With an error",
        render: () => (
          <Field label="Initiative name" error="Enter a name.">
            {(control) => <TextInput {...control} defaultValue="" />}
          </Field>
        ),
      },
      {
        name: "Disabled",
        render: () => (
          <Field label="Initiative name">
            {(control) => <TextInput {...control} disabled defaultValue="Synthetic initiative" />}
          </Field>
        ),
      },
      {
        name: "Select, with an error",
        render: () => (
          <Field label="Sort by" error="Pick one.">
            {(control) => (
              <Select
                {...control}
                options={[
                  { value: "", label: "Choose" },
                  { value: "name", label: "Name" },
                ]}
              />
            )}
          </Field>
        ),
      },
      {
        name: "Select, disabled",
        render: () => (
          <Field label="Sort by">
            {(control) => (
              <Select {...control} disabled options={[{ value: "name", label: "Name" }]} />
            )}
          </Field>
        ),
      },
      {
        name: "Select",
        render: () => (
          <Field label="Sort by">
            {(control) => (
              <Select
                {...control}
                options={[
                  { value: "recent", label: "Recently Updated" },
                  { value: "name", label: "Name" },
                  { value: "furthest", label: "Furthest Along" },
                ]}
              />
            )}
          </Field>
        ),
      },
    ],
  },
  {
    id: "segmented",
    title: "SegmentedControl",
    covers: ["SegmentedControl"],
    description:
      "Two or three choices, one on at a time. Each is a toggle button that announces pressed. The pill variant (the default) is the Cards and List switch; the joined variant is one bordered group with the chosen option filled, as the prototype's Generate and Import switch.",
    states: [
      { name: "Cards and List", render: () => <ViewSwitch /> },
      { name: "Joined, the first chosen", render: () => <ModeSwitch first="generate" /> },
      { name: "Joined, the second chosen", render: () => <ModeSwitch first="import" /> },
    ],
  },
  {
    id: "textarea",
    title: "TextArea",
    covers: ["TextArea"],
    description:
      "A multi-line box that looks like TextInput and goes inside a Field in the same way. It can be made taller or shorter, never wider.",
    states: [
      {
        name: "Plain, four rows",
        render: () => (
          <Field label="What the Exercise Is About">
            {(control) => <TextArea {...control} rows={4} />}
          </Field>
        ),
      },
      {
        name: "With a hint, required",
        render: () => (
          <Field
            label="What the Exercise Is About"
            hint="What is being looked at, what is not working, and what decision this feeds."
            required
          >
            {(control) => <TextArea {...control} rows={4} />}
          </Field>
        ),
      },
      {
        name: "With an error",
        render: () => (
          <Field label="What the Exercise Is About" error="Describe the exercise to continue.">
            {(control) => <TextArea {...control} rows={4} />}
          </Field>
        ),
      },
      {
        name: "Two rows, with text",
        render: () => (
          <Field label="Anything Else We Should Know?">
            {(control) => (
              <TextArea {...control} rows={2} defaultValue="A synthetic note, kept as typed." />
            )}
          </Field>
        ),
      },
      {
        name: "Disabled",
        render: () => (
          <Field label="Anything Else We Should Know?">
            {(control) => <TextArea {...control} rows={2} disabled defaultValue="Synthetic text" />}
          </Field>
        ),
      },
    ],
  },
  {
    id: "pickortype",
    title: "PickOrType",
    covers: ["PickOrType"],
    description:
      "A text box with a native list of suggestions. Anything else may still be typed. Its hint is the Field's.",
    states: [
      {
        name: "Plain, with a hint",
        render: () => (
          <Field label="Industry" hint="Pick from the list or type your own." required>
            {(control) => (
              <PickOrType
                {...control}
                options={["Insurance", "Manufacturing", "Telecommunications"]}
              />
            )}
          </Field>
        ),
      },
      {
        name: "With a value from outside the list",
        render: () => (
          <Field label="Industry" hint="Pick from the list or type your own.">
            {(control) => (
              <PickOrType
                {...control}
                options={["Insurance", "Manufacturing", "Telecommunications"]}
                defaultValue="A synthetic industry"
              />
            )}
          </Field>
        ),
      },
      {
        name: "With an error",
        render: () => (
          <Field label="Industry" error="Enter an industry.">
            {(control) => <PickOrType {...control} options={["Insurance", "Manufacturing"]} />}
          </Field>
        ),
      },
      {
        name: "Disabled",
        render: () => (
          <Field label="Industry">
            {(control) => (
              <PickOrType
                {...control}
                options={["Insurance", "Manufacturing"]}
                disabled
                defaultValue="Insurance"
              />
            )}
          </Field>
        ),
      },
    ],
  },
  {
    id: "taginput",
    title: "TagInput",
    covers: ["TagInput"],
    description:
      "Tags and a text box in one bordered box. Enter or a comma adds a tag, and so does leaving the box. A tag already there is not added twice. A refused tag stays in the box and the Field shows why. Each tag has a remove button with a 44 px hit area and a name. Backspace never removes a tag. What happens is announced to a screen reader. Every demo below works: type into it.",
    states: [
      {
        name: "Empty",
        render: () => <TagDemo label="Current KPIs" initial={[]} />,
      },
      {
        name: "With tags",
        render: () => (
          <TagDemo label="Who It Is For" initial={["Requester", "Issuer", "Approver"]} />
        ),
      },
      {
        name: "Focused",
        render: () => <TagDemo label="Current KPIs" initial={["Permit turnaround"]} focusButton />,
      },
      {
        name: "Refused, with the error shown by the Field",
        render: () => (
          <TagDemo
            label="Current KPIs"
            initial={["Permit turnaround"]}
            showError
            hint="Names only, no figures. Type a figure, such as 95%, and press Enter."
          />
        ),
      },
      {
        name: "At the most",
        render: () => (
          <TagDemo
            label="Current KPIs"
            initial={["First", "Second", "Third"]}
            maxTags={3}
            hint="Three at the most here. Type another name and press Enter."
          />
        ),
      },
      {
        name: "Many tags, wrapping",
        render: () => (
          <TagDemo
            label="Who It Is For"
            initial={[
              "Requester",
              "Issuer",
              "Approver",
              "Area owner",
              "Safety officer",
              "Contractor supervisor",
              "Permit coordinator",
              "A synthetic tag with a rather long name to show it wrapping inside the box",
            ]}
          />
        ),
      },
      {
        name: "Disabled",
        render: () => <TagDemo label="Current KPIs" initial={["Permit turnaround"]} disabled />,
      },
    ],
  },
  {
    id: "filedrop",
    title: "FileDrop",
    covers: ["FileDrop"],
    description:
      "A dashed zone that takes a file by the Browse button or by dropping it. Browse is the one control; the zone is a labelled group. A busy zone shows that the file is being checked and ignores input; a disabled one ignores input too.",
    states: [
      { name: "Empty", render: () => <FileDropDemo /> },
      {
        name: "Roomy, with several paragraphs, as the evidence screen draws it",
        render: () => (
          <FileDrop
            size="roomy"
            multiple
            title="Add Your As-Is Evidence"
            description={[
              "Upload the training material, forms and procedures that show how the work is done today.",
              "Every step, role and control we find is traced back to its source page.",
            ]}
            accept=".pdf"
            browseLabel="Upload"
            dropHint="or drop files here"
            onFiles={noFiles}
          />
        ),
      },
      {
        name: "No description, as the target-document zone draws it",
        render: () => (
          <FileDrop
            title="Add the Target Documentation"
            description=""
            accept=".pdf"
            multiple
            dropHint="or drop files here"
            onFiles={noFiles}
          />
        ),
      },
      {
        name: "A file held over the zone",
        render: () => (
          <FileDrop
            title="Add Your Capability Model"
            description="A spreadsheet with your levels and capabilities. It is imported as you wrote it, not generated."
            accept=".xlsx"
            onFiles={noFiles}
            initiallyOver
          />
        ),
      },
      {
        name: "Checking the file",
        render: () => (
          <FileDrop
            title="Add Your Capability Model"
            description="A spreadsheet with your levels and capabilities. It is imported as you wrote it, not generated."
            accept=".xlsx"
            onFiles={noFiles}
            busy
          />
        ),
      },
      {
        name: "Disabled",
        render: () => (
          <FileDrop
            title="Add Your Capability Model"
            description="A spreadsheet with your levels and capabilities. It is imported as you wrote it, not generated."
            accept=".xlsx"
            onFiles={noFiles}
            disabled
          />
        ),
      },
      {
        name: "With a link under the row",
        render: () => (
          <FileDrop
            title="Add Your Capability Model"
            description="A spreadsheet with your levels and capabilities. It is imported as you wrote it, not generated."
            accept=".xlsx"
            onFiles={noFiles}
          >
            <Button variant="tertiary" icon="download">
              Download the import template
            </Button>
          </FileDrop>
        ),
      },
    ],
  },
  {
    id: "filebutton",
    title: "FileButton",
    covers: ["FileButton"],
    description:
      "A button that opens the file picker, for a place where a drop zone would take too much room, such as the heading of a list that more files can be added to. It reports the files chosen. A disabled one does nothing and says why beside it.",
    states: [
      {
        name: "In the heading of a panel",
        render: () => (
          <Panel
            title="As-Is Sources"
            aside={
              <FileButton accept=".pdf" multiple icon="plus" onFiles={noFiles}>
                Upload More Files
              </FileButton>
            }
          >
            <Text>The sources table goes here.</Text>
          </Panel>
        ),
      },
      {
        name: "Disabled",
        render: () => (
          <FileButton accept=".pdf" multiple icon="plus" disabled onFiles={noFiles}>
            Upload More Files
          </FileButton>
        ),
      },
    ],
  },
  {
    id: "actionrow",
    title: "ActionRow",
    covers: ["ActionRow"],
    description:
      "The foot of a form: a short hint, then the primary action, at the right. On a narrow screen they wrap and the action stays at the right. The disabled action uses the library's disabled style.",
    states: [
      {
        name: "Hint and a disabled action",
        render: () => (
          <ActionRow hint="Add a name and an industry to continue.">
            <Button disabled>Generate Capability Map</Button>
          </ActionRow>
        ),
      },
      {
        name: "Hint and the action ready",
        render: () => (
          <ActionRow hint="Everything needed is filled in.">
            <Button>Generate Capability Map</Button>
          </ActionRow>
        ),
      },
      {
        name: "No hint",
        render: () => (
          <ActionRow>
            <Button>Import Model</Button>
          </ActionRow>
        ),
      },
    ],
  },
  {
    id: "tabs",
    title: "Tabs",
    covers: ["Tabs", "TabList", "TabPanel"],
    description:
      "The WAI-ARIA tab pattern: one tab stop, arrow keys move, Home and End jump. The underline look is the prototype's strip on the Discover findings screen, whose list stays fixed under the header while the panel scrolls.",
    states: [
      {
        name: "Three tabs",
        render: () => (
          <Tabs
            label="Design and validate"
            tabs={[
              { id: "fit", label: "Fit-Gap", panel: <Text>The fit-gap panel.</Text> },
              { id: "req", label: "Requirements", panel: <Text>The requirements panel.</Text> },
              { id: "gaps", label: "Gaps", panel: <Text>The gaps panel.</Text> },
            ]}
          />
        ),
      },
      {
        name: "Underline look, as the Discover findings strip",
        render: () => (
          <Tabs
            look="underline"
            label="Discover findings"
            tabs={[
              { id: "process", label: "Process Map", panel: <Text>The process map panel.</Text> },
              { id: "roles", label: "Roles and RACI", panel: <Text>The roles panel.</Text> },
              { id: "cov", label: "Map vs Evidence", panel: <Text>The coverage panel.</Text> },
            ]}
          />
        ),
      },
      {
        name: "Underline look, with a status chip at the right end of the strip",
        render: () => (
          <Tabs
            look="underline"
            label="Discover findings, with a status chip"
            trailingLabel="State of the findings"
            trailing={<Chip variant="purple">Version 0.4, Draft</Chip>}
            tabs={[
              { id: "process", label: "Process Map", panel: <Text>The process map panel.</Text> },
              { id: "roles", label: "Roles and RACI", panel: <Text>The roles panel.</Text> },
              { id: "cov", label: "Map vs Evidence", panel: <Text>The coverage panel.</Text> },
            ]}
          />
        ),
      },
      {
        name: "Underline look, with an approved (green) status chip",
        render: () => (
          <Tabs
            look="underline"
            label="Fit-gap and requirements, approved"
            trailingLabel="State of the fit-gap"
            trailing={<Chip variant="green">Confirmed, Version 0.1</Chip>}
            tabs={[
              { id: "fit", label: "Fit-Gap", panel: <Text>The fit-gap panel.</Text> },
              { id: "req", label: "Requirements", panel: <Text>The requirements panel.</Text> },
            ]}
          />
        ),
      },
      {
        name: "Underline look, with the trailing slot empty",
        render: () => (
          <Tabs
            look="underline"
            label="Discover findings, no status yet"
            trailing={null}
            tabs={[
              { id: "process", label: "Process Map", panel: <Text>The process map panel.</Text> },
              { id: "roles", label: "Roles and RACI", panel: <Text>The roles panel.</Text> },
            ]}
          />
        ),
      },
      {
        name: "The second tab selected",
        render: () => (
          <Tabs
            label="Design and validate, second tab"
            initial="req"
            tabs={[
              { id: "fit", label: "Fit-Gap", panel: <Text>The fit-gap panel.</Text> },
              { id: "req", label: "Requirements", panel: <Text>The requirements panel.</Text> },
            ]}
          />
        ),
      },
    ],
  },
  {
    id: "popover",
    title: "Popover",
    covers: ["Popover"],
    description:
      "A button that opens a floating panel of read-only explanation (UIR-14: the Key to the RACI matrix). It is a disclosure, not a menu: the panel holds words and symbols and no actions. The button says whether it is open. Opening moves focus into the panel; Escape, Tab, a press outside, a second press of the button and Close each close it and return focus to the button. It is drawn on the page layer, under the button or above it when there is no room.",
    states: [
      {
        name: "Closed",
        render: () => (
          <Popover label="Key" icon="info" title="How to read this table">
            <Text>Synthetic explanation.</Text>
          </Popover>
        ),
      },
      {
        name: "Open, with the RACI key",
        tall: true,
        render: () => <RaciKey initiallyOpen />,
      },
    ],
  },
  {
    id: "checkbox",
    title: "Checkbox",
    covers: ["Checkbox"],
    description:
      "A tick box with its words beside it, the prototype's tick row. The whole line is one 44 px target and the words are the label. It is controlled: the screen decides what ticking does.",
    states: [
      { name: "Not ticked", render: () => <CheckboxDemo start={false} /> },
      { name: "Ticked", render: () => <CheckboxDemo start /> },
      {
        name: "Disabled, with the reason",
        render: () => (
          <Checkbox
            label="I understand that 2 pages can't be read and will be listed as open items."
            checked={false}
            onChange={noFiles}
            disabled
            hint="Nothing to acknowledge yet."
          />
        ),
      },
    ],
  },
  {
    id: "selectionbar",
    title: "SelectionBar",
    covers: ["SelectionBar"],
    description:
      "The line over a table whose rows can be ticked (the Roles and Rules views of Roles and RACI). It says how many rows are ticked and how many of them the filters hide, offers Select All Shown when nothing is ticked and Clear Selection when something is, and holds the actions that work on the ticked rows. The screen decides what is ticked and what the actions do.",
    states: [
      {
        name: "Nothing ticked",
        render: () => (
          <SelectionBar
            label="Roles selection"
            selectable={68}
            selected={0}
            onSelectAll={noop}
            onClear={noop}
          >
            <Button disabled>Mark as Reviewed</Button>
          </SelectionBar>
        ),
      },
      {
        name: "Some ticked",
        render: () => (
          <SelectionBar
            label="Roles selection"
            selectable={68}
            selected={3}
            onSelectAll={noop}
            onClear={noop}
          >
            <Button>Mark as Reviewed</Button>
            <Button variant="secondary">Reset Review</Button>
          </SelectionBar>
        ),
      },
      {
        name: "Some ticked rows hidden by the filters",
        render: () => (
          <SelectionBar
            label="Rules selection"
            selectable={212}
            selected={4}
            hidden={1}
            onSelectAll={noop}
            onClear={noop}
          >
            <Button variant="secondary">Send Selected to Requirements</Button>
            <Button>Mark as Reviewed</Button>
          </SelectionBar>
        ),
      },
      {
        name: "Frozen baseline, with the reason",
        render: () => (
          <SelectionBar
            label="Roles selection"
            selectable={68}
            selected={0}
            onSelectAll={noop}
            onClear={noop}
            locked="Version 0.1 is frozen. Open version 0.2 to change it."
          >
            <Button disabled title="Version 0.1 is frozen. Open version 0.2 to change it.">
              Mark as Reviewed
            </Button>
          </SelectionBar>
        ),
      },
      {
        name: "No row can be ticked",
        render: () => (
          <SelectionBar
            label="Roles selection"
            selectable={0}
            selected={0}
            onSelectAll={noop}
            onClear={noop}
          >
            <Button disabled>Mark as Reviewed</Button>
          </SelectionBar>
        ),
      },
    ],
  },
  {
    id: "menu",
    title: "Menu and KebabMenu",
    covers: ["Menu", "KebabMenu"],
    description:
      "A menu button with arrow-key navigation, Escape to close, and focus returned to the button. A disabled item explains itself in text.",
    states: [
      {
        name: "Closed",
        render: () => <KebabMenu label="Actions for a synthetic initiative" items={ACTIONS} />,
      },
      {
        name: "Open",
        tall: true,
        render: () => (
          <Menu
            triggerLabel="Open actions for a synthetic initiative"
            triggerContent={<span>Actions</span>}
            items={ACTIONS}
            align="start"
            initiallyOpen
          />
        ),
      },
      {
        name: "Open, with a disabled item",
        tall: true,
        render: () => (
          <Menu
            triggerLabel="Open actions for the reference initiative"
            triggerContent={<span>Actions</span>}
            align="start"
            initiallyOpen
            items={[
              {
                id: "rename",
                label: "Rename",
                disabled: true,
                disabledReason: "The reference initiative cannot be renamed.",
              },
              {
                id: "delete",
                label: "Delete",
                disabled: true,
                disabledReason: "The reference initiative cannot be deleted.",
              },
            ]}
          />
        ),
      },
    ],
  },
  {
    id: "dialog",
    title: "ConfirmDialog",
    covers: ["ConfirmDialog"],
    description:
      "Guards every delete. It says what is removed and whether it can be undone, traps focus, starts on Cancel, and closes on Escape. Press the button to open it.",
    states: [
      { name: "Cannot be undone", render: () => <DialogDemo canUndo={false} /> },
      { name: "Can be undone", render: () => <DialogDemo canUndo /> },
      { name: "An action that deletes nothing", render: () => <EffectDialogDemo /> },
    ],
  },
  {
    id: "formcolumns",
    title: "FormColumns",
    covers: ["FormColumns", "FormPage"],
    description:
      "The New Initiative form's column (FormPage, 1080 px at the most, centred) and its two equal columns (FormColumns). Each column stacks its fields; below 800 px the two columns stack under each other.",
    states: [
      {
        name: "Two columns of fields",
        render: () => (
          <FormPage>
            <FormColumns
              left={
                <>
                  <Field label="Initiative Name" required>
                    {(control) => <TextInput {...control} defaultValue="" />}
                  </Field>
                  <Field label="Industry" required hint="Pick from the list or type your own.">
                    {(control) => <TextInput {...control} defaultValue="" />}
                  </Field>
                </>
              }
              right={
                <Field label="What the Exercise Is About" required>
                  {(control) => <TextArea {...control} rows={4} defaultValue="" />}
                </Field>
              }
            />
          </FormPage>
        ),
      },
    ],
  },
  {
    id: "toast",
    title: "Toast",
    covers: ["ToastProvider", "useToast"],
    description:
      "A message about an action, drawn as a banner at the top of the screen, always in the same place: teal confirms, amber warns, red says it did not work. One at a time: a new message replaces the one before. Announced politely. With Undo it stays until used; without, it leaves after ten seconds.",
    states: [{ name: "Plain and with Undo", render: () => <ToastDemo /> }],
  },
];
