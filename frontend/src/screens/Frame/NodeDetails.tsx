// What the Details panel says about the selected item (spec 04 FRM-15, FRM-17): where it sits, its
// status and basis, why it is here, what supports it, and the ways to change it. The forms are not
// drawn by the prototype; they follow its Add a Step form: the form takes the place of the panel's
// body and gives the header its title, with an intro sentence, fields, a required reason, a primary
// action and Cancel. Every change needs a reason, is logged, and keeps the original. A frozen map is
// changed only through the next version (FRM-19). Focus goes into a form when it opens and back to
// "Change This Item" when it closes, so a keyboard user is never left on a control that is gone.
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import {
  addNode,
  editNode,
  moveNode,
  removeNode,
  type MapNode,
  type MapView,
} from "../../api/frame";
import {
  Banner,
  Button,
  Chip,
  Cluster,
  ConfirmDialog,
  DetailList,
  Field,
  Menu,
  SectionLabel,
  Select,
  Stack,
  Text,
  TextArea,
  TextInput,
  type MenuItem,
} from "../../ui";
import { basisText, levelWord, nextVersion, pathText, statusChip, whyText } from "./frameModel";

type Mode = "view" | "edit" | "add" | "addGroup" | "move" | "remove";

/** The panel's header while a form is open (the prototype's "Add a Step" form retitles it). */
const FORM_TITLES: Record<Exclude<Mode, "view">, string> = {
  edit: "Edit This Item",
  add: "Add Below",
  addGroup: "Add a Group",
  move: "Move This Item",
  remove: "Remove This Item",
};

/** What a kept change says, and whether the item is gone. */
export interface ChangeOutcome {
  removed: boolean;
  message: string;
}

interface NodeDetailsProps {
  initiativeId: string;
  map: MapView;
  node: MapNode;
  /** A change was kept: the map as it now stands. A removal also clears the selection. */
  onChanged: (map: MapView, outcome: ChangeOutcome) => void;
  /** Open the next version of a frozen map so it can be changed (FRM-19). */
  onNewVersion: () => Promise<void>;
  /** What depends on the map and is listed as stale by a new version. */
  stale: readonly string[];
  /** The title the panel's header takes while a form is open; null gives it back to the item. */
  onTitle?: (title: string | null) => void;
  /** Ask AI to refine this item: sets the scope of Refine with AI to it and opens the chat. Not
   * given when Refine is not available (a frozen map, or no conversation). */
  onRefine?: () => void;
}

export function NodeDetails({
  initiativeId,
  map,
  node,
  onChanged,
  onNewVersion,
  stale,
  onTitle,
  onRefine,
}: NodeDetailsProps) {
  const [mode, setMode] = useState<Mode>("view");
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const frozen = map.state === "confirmed";
  const status = statusChip(node);
  const root = map.nodes.find((candidate) => candidate.level === 1) ?? null;
  const formArea = useRef<HTMLDivElement>(null);
  const changeArea = useRef<HTMLDivElement>(null);
  // Set when a form closes or a new version opens, so focus goes back to "Change This Item".
  const returnFocus = useRef(false);

  useEffect(() => {
    onTitle?.(mode === "view" ? null : FORM_TITLES[mode]);
    return () => onTitle?.(null);
  }, [mode, onTitle]);

  useEffect(() => {
    if (mode !== "view") {
      formArea.current
        ?.querySelector<HTMLElement>("input, textarea, select")
        ?.focus({ preventScroll: true });
    } else if (returnFocus.current) {
      returnFocus.current = false;
      changeArea.current?.querySelector<HTMLElement>("button")?.focus({ preventScroll: true });
    }
  }, [mode, frozen]);

  const back = () => {
    returnFocus.current = true;
    setMode("view");
    setError(null);
  };

  const run = async (action: () => Promise<MapView>, message: string, removed = false) => {
    setError(null);
    try {
      const changed = await action();
      returnFocus.current = true;
      setMode("view");
      onChanged(changed, { removed, message });
    } catch (failure: unknown) {
      setError(failure instanceof Error ? failure.message : "Nothing was changed.");
    }
  };

  const items: MenuItem[] = [
    { id: "edit", label: "Edit", onSelect: () => setMode("edit") },
    ...(node.level < 4 ? [{ id: "add", label: "Add Below", onSelect: () => setMode("add") }] : []),
    // The top level has no row in the tree (as in the prototype), so a new group is added from any
    // group: it goes under the top level, beside this one.
    ...(node.level === 2 && root !== null
      ? [{ id: "addGroup", label: "Add Group", onSelect: () => setMode("addGroup") }]
      : []),
    ...(node.level > 1 ? [{ id: "move", label: "Move", onSelect: () => setMode("move") }] : []),
    ...(node.level > 1
      ? [{ id: "remove", label: "Remove", danger: true, onSelect: () => setMode("remove") }]
      : []),
  ];

  // Escape in an open form gives the form up first, with nothing typed kept; only then does it
  // close the panel (the panel ignores an Escape that something already used).
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    // A dialog drawn from here (the remove confirmation) lives in a portal, but its key events
    // still bubble to this wrapper: its own Escape closes the dialog and nothing more.
    const fromDialog =
      event.target instanceof Element && event.target.closest('[role="alertdialog"]') !== null;
    if (event.key === "Escape" && mode !== "view" && !asking && !fromDialog) {
      event.preventDefault();
      back();
    }
  };

  const addParent = mode === "addGroup" && root !== null ? root : node;

  return (
    <div onKeyDown={onKeyDown}>
      <Stack gap="3">
        {mode === "view" ? (
          <>
            <SectionLabel first>Where It Sits</SectionLabel>
            <Text>{pathText(map.nodes, node.id)}</Text>
            <SectionLabel>Status and Basis</SectionLabel>
            <DetailList
              items={[
                { label: "Status", value: <Chip variant={status.variant}>{status.label}</Chip> },
                { label: "Basis", value: basisText(node) },
                { label: "Why It Is Here", value: whyText(node) },
              ]}
            />
            <SectionLabel>What Supports It</SectionLabel>
            <Text>None yet. Discover links steps to the map.</Text>
          </>
        ) : null}
        {error ? (
          <Banner variant="error" title="Nothing was changed">
            {error}
          </Banner>
        ) : null}
        {mode === "view" ? (
          <Cluster gap="3">
            {onRefine && !frozen ? (
              <Button variant="secondary" onClick={onRefine}>
                Ask AI to Refine This
              </Button>
            ) : null}
            <div ref={changeArea}>
              {frozen ? (
                <Button variant="secondary" onClick={() => setAsking(true)}>
                  Change This Item
                </Button>
              ) : (
                <Menu
                  triggerLabel="Change This Item"
                  items={items}
                  renderTrigger={(trigger) => (
                    <Button variant="secondary" {...trigger}>
                      Change This Item
                    </Button>
                  )}
                />
              )}
            </div>
          </Cluster>
        ) : (
          <div ref={formArea}>
            {mode === "edit" ? (
              <EditForm
                node={node}
                onCancel={back}
                onSave={(name, why, reason) =>
                  run(
                    () =>
                      editNode(initiativeId, node.id, {
                        ...(name !== node.name ? { name } : {}),
                        ...(why !== (node.why ?? "") ? { why } : {}),
                        reason,
                      }),
                    `Changed ${node.id}. The change is logged.`,
                  )
                }
              />
            ) : null}
            {mode === "add" || mode === "addGroup" ? (
              <AddForm
                parent={addParent}
                onCancel={back}
                onSave={(name, why) =>
                  run(
                    () => addNode(initiativeId, { parent_id: addParent.id, name, why }),
                    mode === "addGroup"
                      ? "Added a group. The change is logged."
                      : `Added under ${node.id}. The change is logged.`,
                  )
                }
              />
            ) : null}
            {mode === "move" ? (
              <MoveForm
                map={map}
                node={node}
                onCancel={back}
                onSave={(parentId, reason) =>
                  run(
                    () => moveNode(initiativeId, node.id, { parent_id: parentId, reason }),
                    `Moved ${node.id}. The change is logged.`,
                  )
                }
              />
            ) : null}
            {mode === "remove" ? (
              <RemoveForm
                map={map}
                node={node}
                onCancel={back}
                onRemove={(reason) =>
                  run(
                    () => removeNode(initiativeId, node.id, { reason }),
                    `Removed ${node.id}. The change history keeps it.`,
                    true,
                  )
                }
              />
            ) : null}
          </div>
        )}
        <ConfirmDialog
          open={asking}
          title={`Create version ${nextVersionLabel(map)}?`}
          effect={`This creates version ${nextVersionLabel(map)} and lists what depends on this map as stale${
            stale.length > 0 ? `: ${stale.join("; ")}` : ". Nothing depends on this map yet"
          }. Nothing is removed. Version ${map.version ?? ""} stays frozen as it is, and the next version opens as a draft you can change.`}
          confirmVariant="primary"
          canUndo={false}
          confirmLabel={`Create Version ${nextVersionLabel(map)}`}
          onCancel={() => setAsking(false)}
          onConfirm={() => {
            setAsking(false);
            returnFocus.current = true;
            onNewVersion().catch((failure: unknown) => {
              returnFocus.current = false;
              setError(failure instanceof Error ? failure.message : "No new version was made.");
            });
          }}
        />
      </Stack>
    </div>
  );
}

const nextVersionLabel = (map: MapView): string => nextVersion(map.version);

interface FormProps {
  onCancel: () => void;
}

function EditForm({
  node,
  onCancel,
  onSave,
}: FormProps & { node: MapNode; onSave: (name: string, why: string, reason: string) => void }) {
  const [name, setName] = useState(node.name);
  const [why, setWhy] = useState(node.why ?? "");
  const [reason, setReason] = useState("");
  const ready = name.trim() !== "" && reason.trim() !== "";
  return (
    <Stack gap="3">
      <Text tone="muted">
        Change the name, or why the item is here. Your reason is logged and the original is kept.
      </Text>
      <Field label="Name" required>
        {(control) => (
          <TextInput {...control} value={name} onChange={(event) => setName(event.target.value)} />
        )}
      </Field>
      <Field label="Why It Is Here" optional>
        {(control) => (
          <TextArea
            {...control}
            rows={3}
            value={why}
            onChange={(event) => setWhy(event.target.value)}
          />
        )}
      </Field>
      <Field label="Reason for the Change" required>
        {(control) => (
          <TextArea
            {...control}
            rows={2}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        )}
      </Field>
      <Actions
        primary="Save Changes"
        disabled={!ready}
        onPrimary={() => onSave(name, why, reason)}
        onCancel={onCancel}
      />
    </Stack>
  );
}

function AddForm({
  parent,
  onCancel,
  onSave,
}: FormProps & { parent: MapNode; onSave: (name: string, why: string) => void }) {
  const [name, setName] = useState("");
  const [why, setWhy] = useState("");
  const ready = name.trim() !== "" && why.trim() !== "";
  return (
    <Stack gap="3">
      <Text tone="muted">
        Add a {levelWord(parent.level + 1)} under{" "}
        {parent.level === 1 ? parent.name : `${parent.id} ${parent.name}`}. It is marked as yours,
        not from your documents. Why it belongs is the reason that is logged.
      </Text>
      <Field label="Name" required>
        {(control) => (
          <TextInput {...control} value={name} onChange={(event) => setName(event.target.value)} />
        )}
      </Field>
      <Field label="Why It Belongs on the Map" required>
        {(control) => (
          <TextArea
            {...control}
            rows={3}
            value={why}
            onChange={(event) => setWhy(event.target.value)}
          />
        )}
      </Field>
      <Actions
        primary="Add Item"
        disabled={!ready}
        onPrimary={() => onSave(name, why)}
        onCancel={onCancel}
      />
    </Stack>
  );
}

function MoveForm({
  map,
  node,
  onCancel,
  onSave,
}: FormProps & {
  map: MapView;
  node: MapNode;
  onSave: (parentId: string, reason: string) => void;
}) {
  const parents = map.nodes.filter(
    (candidate) => candidate.level === node.level - 1 && candidate.id !== node.parent_id,
  );
  const [parentId, setParentId] = useState(parents[0]?.id ?? "");
  const [reason, setReason] = useState("");
  const ready = parentId !== "" && reason.trim() !== "";
  return (
    <Stack gap="3">
      <Text tone="muted">
        Move this item, and everything below it, under another {levelWord(node.level - 1)}. It keeps
        its id.
      </Text>
      {parents.length === 0 ? (
        <Text>There is no other {levelWord(node.level - 1)} to move it under.</Text>
      ) : (
        <Field label="New Parent" required>
          {(control) => (
            <Select
              {...control}
              value={parentId}
              onChange={(event) => setParentId(event.target.value)}
              options={parents.map((parent) => ({
                value: parent.id,
                label: `${parent.id} ${parent.name}`,
              }))}
            />
          )}
        </Field>
      )}
      <Field label="Reason for the Move" required>
        {(control) => (
          <TextArea
            {...control}
            rows={2}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        )}
      </Field>
      <Actions
        primary="Move Item"
        disabled={!ready}
        onPrimary={() => onSave(parentId, reason)}
        onCancel={onCancel}
      />
    </Stack>
  );
}

function RemoveForm({
  map,
  node,
  onCancel,
  onRemove,
}: FormProps & { map: MapView; node: MapNode; onRemove: (reason: string) => void }) {
  const [reason, setReason] = useState("");
  const [asking, setAsking] = useState(false);
  const below = countBelow(map, node.id);
  return (
    <Stack gap="3">
      <Text tone="muted">
        Remove this item
        {below > 0 ? ` and the ${below} item${below === 1 ? "" : "s"} below it` : ""}. The change
        history keeps them.
      </Text>
      <Field label="Reason for Removing It" required>
        {(control) => (
          <TextArea
            {...control}
            rows={2}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        )}
      </Field>
      <Actions
        primary="Remove Item"
        danger
        disabled={reason.trim() === ""}
        onPrimary={() => setAsking(true)}
        onCancel={onCancel}
      />
      <ConfirmDialog
        open={asking}
        title={`Remove ${node.id} ${node.name}?`}
        removes={`${below + 1} item${below === 0 ? "" : "s"} from the map: ${node.name}${
          below > 0 ? ` and everything below it` : ""
        }. They stay in the change history`}
        canUndo={false}
        confirmLabel="Remove"
        onCancel={() => setAsking(false)}
        onConfirm={() => {
          setAsking(false);
          onRemove(reason);
        }}
      />
    </Stack>
  );
}

function countBelow(map: MapView, id: string): number {
  const children = new Map<string, string[]>();
  for (const candidate of map.nodes) {
    if (candidate.parent_id !== null) {
      children.set(candidate.parent_id, [
        ...(children.get(candidate.parent_id) ?? []),
        candidate.id,
      ]);
    }
  }
  const walk = (current: string): number =>
    (children.get(current) ?? []).reduce((sum, child) => sum + 1 + walk(child), 0);
  return walk(id);
}

function Actions({
  primary,
  danger,
  disabled,
  onPrimary,
  onCancel,
}: {
  primary: string;
  danger?: boolean;
  disabled: boolean;
  onPrimary: () => void;
  onCancel: () => void;
}) {
  return (
    <Cluster gap="3">
      <Button variant={danger ? "danger" : "primary"} disabled={disabled} onClick={onPrimary}>
        {primary}
      </Button>
      <Button variant="secondary" onClick={onCancel}>
        Cancel
      </Button>
    </Cluster>
  );
}
