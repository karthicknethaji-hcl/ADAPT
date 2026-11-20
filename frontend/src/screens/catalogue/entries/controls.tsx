// Catalogue entries for the controls. Synthetic content only.
import { useState } from "react";
import {
  Button,
  ConfirmDialog,
  Field,
  KebabMenu,
  Menu,
  SegmentedControl,
  Select,
  Tabs,
  TextInput,
  useToast,
  Text,
} from "../../../ui";
import type { CatalogueEntry } from "../types";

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

function ToastDemo() {
  const toast = useToast();
  return (
    <>
      <Button variant="secondary" onClick={() => toast.show({ message: "Initiative renamed." })}>
        Show a toast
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
      "Two or three choices, one on at a time. Each is a toggle button that announces pressed.",
    states: [{ name: "Cards and List", render: () => <ViewSwitch /> }],
  },
  {
    id: "tabs",
    title: "Tabs",
    covers: ["Tabs"],
    description: "The WAI-ARIA tab pattern: one tab stop, arrow keys move, Home and End jump.",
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
    ],
  },
  {
    id: "toast",
    title: "Toast",
    covers: ["ToastProvider", "useToast"],
    description:
      "Confirms an action, announced politely. With Undo it stays until used; without, it leaves after a few seconds.",
    states: [{ name: "Plain and with Undo", render: () => <ToastDemo /> }],
  },
];
