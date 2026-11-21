// The map review and the confirmed baseline (spec 04 FRM-14 to FRM-21): the note over the map, the
// counts per level with Expand All and Collapse All, the tree, the Details panel for the selected
// item, and the foot with Confirm as Baseline (or Continue to Discover once it is frozen). The layout
// is the prototype's: phase header, note, counts row, tree, then the dock.
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router";
import {
  confirmBaseline,
  downloadMapWorkbook,
  openNewVersion,
  type FrameState,
  type MapView,
} from "../../api/frame";
import { DetailsContent, useSidePanel } from "../../shell";
import {
  Banner,
  Button,
  CapabilityTree,
  Chip,
  Cluster,
  Dock,
  DownloadMenu,
  ScreenFrame,
  Stack,
  Text,
  useToast,
  type TreeNode,
} from "../../ui";
import { REFERENCE_HANDLING_NOTE } from "../Home/EntryNotice";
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

/** Refine with AI arrives with M4b. Until then the note never promises it. */
const REFINE_AVAILABLE = false;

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

function countsNote(map: MapView, reference: boolean): string {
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
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const confirmed = map.state === "confirmed";
  const selected =
    selectedId === null ? null : (map.nodes.find((n) => n.id === selectedId) ?? null);
  const note = noteFor(map, REFINE_AVAILABLE);

  // The panel's title follows the item while it is open, for example after a rename.
  const openDetails = side?.openDetails;
  const panel = side?.panel;
  useEffect(() => {
    if (selected !== null && panel === "details") {
      openDetails?.({ chip: selected.id, heading: selected.name });
    }
  }, [selected, panel, openDetails]);

  // An item that is gone (removed, or in a version that replaced this one) is no longer selected.
  useEffect(() => {
    if (selectedId !== null && selected === null) side?.closeDetails();
  }, [selectedId, selected, side]);

  const select = (id: string) => {
    setSelectedId(id);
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

  const download = () => {
    downloadMapWorkbook(initiativeId).catch((failure: unknown) => {
      setError(failure instanceof Error ? failure.message : "The download could not be made.");
    });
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
                  formats={[{ label: "Excel Workbook (.xlsx)", onSelect: download }]}
                />
              ) : undefined
            }
          />
        }
        dock={<Dock hint={footHint(map, REFINE_AVAILABLE)} action={dockAction} />}
      >
        <Stack gap="4">
          {frame.reference ? <Banner variant="info">{REFERENCE_HANDLING_NOTE}</Banner> : null}
          {error ? (
            <Banner variant="error" title="That did not work">
              {error}
            </Banner>
          ) : null}
          <Banner variant={note.tone} lead={note.lead}>
            {note.text}
            {note.framework ? (
              <>
                <br />
                {note.framework}
              </>
            ) : null}
          </Banner>
          {map.from_baseline ? (
            <Banner variant="info" lead={`Version ${map.version ?? ""} is a draft.`}>
              Version {frame.versions[frame.versions.length - 1]?.version ?? ""} stays frozen as it
              was.{" "}
              {frame.stale.length > 0
                ? `Marked stale by this version: ${frame.stale.join("; ")}.`
                : "Nothing depends on this map yet, so nothing is marked stale."}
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
              A later change creates version {nextVersion(map.version)} and marks what depends on it
              as stale.
            </Banner>
          ) : null}
          <CapabilityTree
            label="Capability map"
            nodes={toNodes(items)}
            expanded={expanded}
            onToggle={toggle}
            selectedId={selectedId}
            onSelect={select}
          />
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
            onChanged={(_view, removed) => {
              if (removed) {
                setSelectedId(null);
                // The effect above closes the panel for an item that is gone, but only while
                // something is still selected; clearing the selection first would leave the panel
                // open and empty under the removed item's name.
                side?.closeDetails();
              }
              void onChanged();
            }}
            onNewVersion={newVersion}
          />
        ) : null}
      </DetailsContent>
    </>
  );
}
