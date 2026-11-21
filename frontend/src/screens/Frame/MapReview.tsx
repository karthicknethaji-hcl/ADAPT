// The map review and the confirmed baseline (spec 04 FRM-14 to FRM-21): the note over the map, the
// counts per level with Expand All and Collapse All, the tree, the Details panel for the selected
// item, and the foot with Confirm as Baseline (or Continue to Discover once it is frozen). The layout
// is the prototype's: phase header, note, counts row, tree, then the dock.
import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router";
import {
  applyProposal,
  cancelRun,
  confirmBaseline,
  discardProposal,
  downloadMapPdf,
  downloadMapWorkbook,
  openNewVersion,
  startRefine,
  undoProposal,
  type ChatMessageView,
  type FrameState,
  type MapView,
} from "../../api/frame";
import { DetailsContent, useSidePanel } from "../../shell";
import { focusPageTitle } from "../../shell/focusPageTitle";
import {
  Banner,
  Button,
  CapabilityTree,
  Chip,
  Cluster,
  Dock,
  DownloadMenu,
  RefineDock,
  ScreenFrame,
  Stack,
  Text,
  useToast,
  type ChatMessage,
  type TreeNode,
} from "../../ui";
import { FramePhaseBar } from "./FramePhaseBar";
import {
  buildTree,
  countsLine,
  expandableIds,
  footHint,
  nextVersion,
  noteFor,
  phaseHeader,
  type TreeItem,
} from "./frameModel";
import { NodeDetails } from "./NodeDetails";
import { useDismissed } from "./useDismissed";

/** The line on the closed Refine bar (the prototype's words). */
const REFINE_HINT = "Ask for changes to the map in plain words.";

interface MapReviewProps {
  initiativeId: string;
  frame: FrameState;
  map: MapView;
  /** Read the Frame state again after a change. */
  onChanged: () => Promise<void>;
}

function toNodes(items: readonly TreeItem[]): TreeNode[] {
  return items.map((item) => ({
    id: item.id,
    name: item.name,
    level: item.level,
    summary: item.summary,
    chips:
      item.chips.length === 0 ? undefined : (
        <>
          {item.chips.map((chip) => (
            <Chip key={chip.label} variant={chip.variant}>
              {chip.label}
            </Chip>
          ))}
        </>
      ),
    children: item.children.length === 0 ? undefined : toNodes(item.children),
  }));
}

/** A chat message as the dock draws it. The text already holds a question the model asked. */
function toChatMessage(message: ChatMessageView): ChatMessage {
  return {
    id: message.id,
    role: message.role,
    text: message.text,
    proposals: message.proposals.map((proposal) => ({
      id: proposal.id,
      title: proposal.title,
      detail: proposal.detail,
      status: proposal.status,
      canUndo: proposal.can_undo,
    })),
  };
}

/** What stands behind the counts. A claim about the file or the loaded data holds only while the
 * map is as it was; after a change the counts are read from the map as it now is. */
function countsNote(map: MapView, reference: boolean): string {
  if (map.changes > 0 && (map.mode === "imported" || reference)) {
    return "Counts read from the map as changed.";
  }
  if (map.mode === "imported") return "Counts match the file’s declared totals.";
  if (reference) return "Counts checked when the reference data was loaded.";
  return "Counts checked by a script.";
}

export function MapReview({ initiativeId, frame, map, onChanged }: MapReviewProps) {
  const navigate = useNavigate();
  const toast = useToast();
  const side = useSidePanel();
  const items = useMemo(() => buildTree(map.nodes), [map.nodes]);
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(
    () => new Set(items[0] ? [items[0].id] : []),
  );
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [formTitle, setFormTitle] = useState<string | null>(null);
  // Refine with AI: whether the chat is open, what is typed, a refused send, and whether the scope
  // was widened to the whole map while an item is selected.
  const [dockOpen, setDockOpen] = useState(false);
  const [draft, setDraft] = useState("");
  const [sendError, setSendError] = useState<string | null>(null);
  const [wholeMap, setWholeMap] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const treeArea = useRef<HTMLDivElement>(null);
  // Set after a removal: the row that was selected is gone, so focus goes to the tree once the panel
  // has closed (the panel gives focus back to what opened it, which no longer exists).
  const focusTreeNext = useRef(false);

  const confirmed = map.state === "confirmed";
  const selected =
    selectedId === null ? null : (map.nodes.find((n) => n.id === selectedId) ?? null);
  const chat = frame.chat;
  const refineAvailable = chat !== null;
  const note = noteFor(map, refineAvailable);
  const [noteClosed, closeNote] = useDismissed(`note.${initiativeId}`, note.lead);
  const scopeNode = selected !== null && !wholeMap ? selected : null;
  const scopeIds = scopeNode === null ? [] : [scopeNode.id];
  const messages = useMemo(() => (chat?.messages ?? []).map(toChatMessage), [chat]);
  const pendingCount = messages.reduce(
    (sum, message) => sum + message.proposals.filter((p) => p.status === "pending").length,
    0,
  );

  // The panel's title follows the item while it is open, for example after a rename, and the
  // open form's name while a form replaces the body.
  const openDetails = side?.openDetails;
  const panel = side?.panel;
  useEffect(() => {
    if (selected !== null && panel === "details") {
      openDetails?.(
        formTitle === null ? { chip: selected.id, heading: selected.name } : { heading: formTitle },
      );
    }
  }, [selected, panel, openDetails, formTitle]);

  useEffect(() => {
    if (!focusTreeNext.current || panel === "details") return;
    focusTreeNext.current = false;
    treeArea.current?.querySelector<HTMLElement>("button")?.focus();
  }, [panel]);

  // An item that is gone (removed, or in a version that replaced this one) is no longer selected.
  useEffect(() => {
    if (selectedId !== null && selected === null) side?.closeDetails();
  }, [selectedId, selected, side]);

  const select = (id: string) => {
    setSelectedId(id);
    setWholeMap(false);
    const node = map.nodes.find((candidate) => candidate.id === id);
    if (node) side?.openDetails({ chip: node.id, heading: node.name });
  };

  const toggle = (id: string) => {
    setExpanded((current) => {
      const next = new Set(current);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  };

  const confirm = async () => {
    setBusy(true);
    setError(null);
    try {
      const frozen = await confirmBaseline(initiativeId);
      await onChanged();
      // The button that was pressed is now "Continue to Discover": focus leaves it, so a held
      // Enter cannot carry on to the next screen by accident.
      focusPageTitle();
      toast.show({ message: `Baseline confirmed. Version ${frozen.version ?? ""} is frozen.` });
    } catch (failure: unknown) {
      setError(failure instanceof Error ? failure.message : "The baseline was not confirmed.");
    } finally {
      setBusy(false);
    }
  };

  const newVersion = async () => {
    await openNewVersion(initiativeId);
    await onChanged();
  };

  const download = (format: "xlsx" | "pdf") => {
    (format === "pdf" ? downloadMapPdf : downloadMapWorkbook)(initiativeId).catch(
      (failure: unknown) => {
        setError(failure instanceof Error ? failure.message : "The download could not be made.");
      },
    );
  };

  // --- Refine with AI: the model proposes, the person applies (FRM-16) ---------------------------

  // The last request as it was sent, so Retry asks the same thing of the same part of the map even
  // if the selection has moved since.
  const lastSent = useRef<{ text: string; scopeIds: string[] } | null>(null);

  // One request, Apply, Discard or Undo at a time: a second press while the first is on its way
  // would only be refused by the backend and then show an error although the first one worked.
  const acting = useRef(false);

  const send = async (text: string, ids: string[] = scopeIds, fromBox = true) => {
    if (acting.current) return;
    acting.current = true;
    setSendError(null);
    lastSent.current = { text, scopeIds: ids };
    try {
      await startRefine(initiativeId, { message: text, scope_ids: ids });
      // Only what was typed in the box is cleared: Retry must not wipe a new request being typed.
      if (fromBox) setDraft("");
      await onChanged();
    } catch (failure: unknown) {
      setSendError(failure instanceof Error ? failure.message : "The request was not sent.");
    } finally {
      acting.current = false;
    }
  };

  const retry = () => {
    const last = [...messages].reverse().find((message) => message.role === "user");
    if (last === undefined) return;
    // The last request made here is the one that failed; after a reload there is none, and the
    // scope now on screen is used.
    const sent = lastSent.current;
    void send(last.text, sent !== null ? sent.scopeIds : scopeIds, false);
  };

  const cancelAsk = async () => {
    if (chat?.pending == null) return;
    try {
      await cancelRun(initiativeId, chat.pending.run_id);
    } catch {
      // The request may have ended in the instant before Cancel; the next read says how.
    }
    await onChanged();
  };

  const settle = async (
    action: (id: string, proposalId: string) => Promise<FrameState>,
    id: string,
    done: string,
  ) => {
    if (acting.current) return;
    acting.current = true;
    setError(null);
    try {
      await action(initiativeId, id);
      toast.show({ message: done });
    } catch (failure: unknown) {
      setError(failure instanceof Error ? failure.message : "Nothing was changed.");
    }
    try {
      // Held until the screen shows the new state: until then Apply is still on it.
      await onChanged();
    } finally {
      acting.current = false;
    }
  };

  const header = phaseHeader(frame);
  const dockAction = confirmed ? (
    <Button onClick={() => navigate(`/initiatives/${encodeURIComponent(initiativeId)}/discover`)}>
      Continue to Discover
    </Button>
  ) : (
    <Button disabled={busy} onClick={() => void confirm()}>
      {map.from_baseline ? `Confirm Version ${map.version ?? ""}` : "Confirm as Baseline"}
    </Button>
  );

  return (
    <>
      <ScreenFrame
        header={
          <FramePhaseBar
            model={header}
            badge={frame.badge}
            actions={
              confirmed ? (
                <DownloadMenu
                  title={`Capability Map, Version ${map.version ?? ""}`}
                  formats={[
                    { label: "Excel Workbook (.xlsx)", onSelect: () => download("xlsx") },
                    { label: "PDF (.pdf)", onSelect: () => download("pdf") },
                  ]}
                />
              ) : undefined
            }
          />
        }
        dock={
          <Dock
            chat={
              chat === null ? undefined : (
                <RefineDock
                  scopeLabel={
                    scopeNode === null ? "Whole map" : `${scopeNode.id} ${scopeNode.name}`
                  }
                  canClearScope={scopeNode !== null}
                  onClearScope={() => setWholeMap(true)}
                  open={dockOpen}
                  onOpen={() => setDockOpen(true)}
                  onMinimize={() => setDockOpen(false)}
                  hint={REFINE_HINT}
                  messages={messages}
                  suggestions={chat.suggestions}
                  draft={draft}
                  onDraft={setDraft}
                  onSend={() => void send(draft.trim())}
                  pending={chat.pending === null ? null : { stage: chat.pending.stage }}
                  onCancel={() => void cancelAsk()}
                  failed={chat.failed}
                  onRetry={retry}
                  error={sendError}
                  onApply={(id) => void settle(applyProposal, id, "Applied. The change is logged.")}
                  onDiscard={(id) =>
                    void settle(discardProposal, id, "Discarded. The map was not changed.")
                  }
                  onUndo={(id) =>
                    void settle(undoProposal, id, "Undone. The map is as it was before.")
                  }
                  pendingCount={pendingCount}
                />
              )
            }
            hint={footHint(map, refineAvailable)}
            action={dockAction}
          />
        }
      >
        <Stack gap="4">
          {error ? (
            <Banner variant="error" title="That did not work">
              {error}
            </Banner>
          ) : null}
          {noteClosed ? null : (
            <Banner variant={note.tone} lead={note.lead} onDismiss={closeNote}>
              {note.text}
              {note.framework ? (
                <>
                  <br />
                  {note.framework}
                </>
              ) : null}
            </Banner>
          )}
          {map.notes.length > 0 ? (
            <Banner
              variant="info"
              lead={map.mode === "generated" ? "Notes from the generator." : "Notes on the model."}
            >
              {map.notes.map((note, index) => (
                <Fragment key={`${index}-${note}`}>
                  {index > 0 ? <br /> : null}
                  {note}
                </Fragment>
              ))}
            </Banner>
          ) : null}
          {map.from_baseline ? (
            <Banner variant="info" lead={`Version ${map.version ?? ""} is a draft.`}>
              Version {frame.versions[frame.versions.length - 1]?.version ?? ""} stays frozen as it
              was.{" "}
              {frame.stale.length > 0
                ? `Listed as stale by this version: ${frame.stale.join("; ")}.`
                : "Nothing depends on this map yet, so nothing is listed as stale."}
            </Banner>
          ) : null}
          <Cluster justify="between" gap="3">
            <Text as="div">
              <strong>{countsLine(map.counts)}</strong>{" "}
              <Text as="span" small>
                {countsNote(map, frame.reference)}
              </Text>
            </Text>
            <Cluster gap="2">
              <Button
                variant="secondary"
                onClick={() => setExpanded(new Set(expandableIds(items)))}
              >
                Expand All
              </Button>
              <Button variant="secondary" onClick={() => setExpanded(new Set())}>
                Collapse All
              </Button>
            </Cluster>
          </Cluster>
          {confirmed ? (
            <Banner
              variant="success"
              lead={`Baseline confirmed. Version ${map.version ?? ""} is frozen.`}
            >
              A later change creates version {nextVersion(map.version)} and lists what depends on it
              as stale.
            </Banner>
          ) : null}
          <div ref={treeArea}>
            <CapabilityTree
              label="Capability map"
              nodes={toNodes(items)}
              expanded={expanded}
              onToggle={toggle}
              selectedId={selectedId}
              onSelect={select}
            />
          </div>
        </Stack>
      </ScreenFrame>
      <DetailsContent>
        {selected !== null ? (
          <NodeDetails
            key={selected.id}
            initiativeId={initiativeId}
            map={map}
            node={selected}
            stale={frame.stale}
            onTitle={setFormTitle}
            onRefine={
              refineAvailable
                ? () => {
                    setWholeMap(false);
                    setDockOpen(true);
                  }
                : undefined
            }
            onChanged={(_view, outcome) => {
              if (outcome.removed) {
                focusTreeNext.current = true;
                setSelectedId(null);
                // The effect above closes the panel for an item that is gone, but only while
                // something is still selected; clearing the selection first would leave the panel
                // open and empty under the removed item's name.
                side?.closeDetails();
              }
              toast.show({ message: outcome.message });
              void onChanged();
            }}
            onNewVersion={newVersion}
          />
        ) : null}
      </DetailsContent>
    </>
  );
}
