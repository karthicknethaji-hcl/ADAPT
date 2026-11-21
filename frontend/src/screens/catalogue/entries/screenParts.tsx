// Catalogue entries for the parts a screen is built from in M4 (the phase header's steps, the Download
// control, the side panel's detail parts, the screen frame and its dock, and the capability tree).
// Synthetic content only: no BASF text and no recorded value.
import { useState, type ReactNode } from "react";
import { PhaseBar } from "../../../shell";
import {
  Button,
  CapabilityTree,
  Chip,
  DetailList,
  Dock,
  DownloadMenu,
  IdChip,
  Panel,
  ScreenFrame,
  SectionLabel,
  Stack,
  StepNav,
  Text,
  type DownloadFormat,
  type StepNavStep,
  type TreeNode,
} from "../../../ui";
import type { CatalogueEntry } from "../types";
import styles from "./ScreenParts.module.css";

const noop = () => undefined;

const STEP_LABELS = ["Describe", "Generate", "Review and Confirm"];

/** The three steps of Frame with the step at `current` (0 to 2) current; 3 means all are done. A
 * done step has somewhere to go, as on the screen. */
function steps(current: number, disabledDone = false): StepNavStep[] {
  return STEP_LABELS.map((label, index) => ({
    label,
    state: index < current ? "done" : index === current ? "current" : "upcoming",
    onSelect: index < current ? noop : undefined,
    disabled: index < current ? disabledDone : undefined,
  }));
}

const EXCEL: DownloadFormat = { label: "Excel Workbook (.xlsx)", onSelect: noop };
const PDF: DownloadFormat = { label: "PDF (.pdf)", onSelect: noop };

function PreviewStage({ children }: { children: ReactNode }) {
  return <div className={styles.stage}>{children}</div>;
}

const FILLER = Array.from({ length: 16 }, (_, index) => `Synthetic line ${index + 1} of the body.`);

/** A synthetic map of two groups, one with two capabilities that hold sub-capabilities. */
function buildTree(withChips: boolean): TreeNode[] {
  const chips = (refined: boolean): ReactNode =>
    withChips ? (
      <>
        <Chip variant="blue">Hypothesis</Chip>
        {refined ? <Chip variant="purple">Refined</Chip> : null}
      </>
    ) : undefined;
  return [
    {
      id: "1",
      name: "Synthetic group one",
      level: 2,
      summary: "2 capabilities",
      chips: chips(false),
      children: [
        {
          id: "1.1",
          name: "Synthetic capability one",
          level: 3,
          chips: chips(true),
          children: [
            { id: "1.1.1", name: "Synthetic sub-capability one", level: 4, chips: chips(false) },
            { id: "1.1.2", name: "Synthetic sub-capability two", level: 4, chips: chips(true) },
          ],
        },
        {
          id: "1.2",
          name: "Synthetic capability two",
          level: 3,
          chips: chips(false),
          children: [
            { id: "1.2.1", name: "Synthetic sub-capability three", level: 4, chips: chips(false) },
          ],
        },
      ],
    },
    {
      id: "2",
      name: "Synthetic group two",
      level: 2,
      summary: "1 capability",
      chips: chips(false),
      children: [
        {
          id: "2.1",
          name: "Synthetic capability three",
          level: 3,
          chips: chips(false),
          children: [{ id: "2.1.1", name: "Synthetic sub-capability four", level: 4 }],
        },
      ],
    },
  ];
}

const ALL_IDS = ["1", "1.1", "1.2", "2", "2.1"];

/** The tree with state of its own, so the catalogue's toggles and rows can be tried. */
function TreeDemo({
  nodes,
  expanded: initiallyExpanded,
  selected: initiallySelected = null,
}: {
  nodes: TreeNode[];
  expanded: string[];
  selected?: string | null;
}) {
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(new Set(initiallyExpanded));
  const [selected, setSelected] = useState<string | null>(initiallySelected);
  return (
    <CapabilityTree
      label="Synthetic capability map"
      nodes={nodes}
      expanded={expanded}
      onToggle={(id) =>
        setExpanded((current) => {
          const next = new Set(current);
          if (!next.delete(id)) next.add(id);
          return next;
        })
      }
      selectedId={selected}
      onSelect={setSelected}
    />
  );
}

export const SCREEN_PART_ENTRIES: CatalogueEntry[] = [
  {
    id: "stepnav",
    title: "StepNav",
    covers: ["StepNav"],
    description:
      "The steps of one phase in a row, as the prototype's phase header draws them: a teal ring with a check when done, a solid purple disc and a bar under the label for the current step, a grey ring when not reached yet. Each step also says its state in words for a screen reader. A done step with somewhere to go is a button.",
    states: [
      {
        name: "First step current",
        render: () => <StepNav label="Steps, first current" steps={steps(0)} />,
      },
      {
        name: "Second step current, the done step is a button",
        render: () => <StepNav label="Steps, second current" steps={steps(1)} />,
      },
      {
        name: "Third step current",
        render: () => <StepNav label="Steps, third current" steps={steps(2)} />,
      },
      { name: "All done", render: () => <StepNav label="Steps, all done" steps={steps(3)} /> },
      {
        name: "Done steps that cannot be opened for now",
        render: () => <StepNav label="Steps, done and disabled" steps={steps(2, true)} />,
      },
    ],
  },
  {
    id: "downloadmenu",
    title: "DownloadMenu",
    covers: ["DownloadMenu"],
    description:
      "The Download control of a phase header: a secondary button with no icon that opens a title line (what is being downloaded) and one item per format. It is a menu, so it opens with the arrow keys, closes with Escape and gives focus back to the button.",
    states: [
      {
        name: "Closed",
        render: () => <DownloadMenu title="Synthetic map, Version 0.1" formats={[EXCEL]} />,
      },
      {
        name: "Open, one format",
        tall: true,
        render: () => (
          <DownloadMenu title="Synthetic map, Version 0.1" formats={[EXCEL]} initiallyOpen />
        ),
      },
      {
        name: "Open, two formats",
        tall: true,
        render: () => (
          <DownloadMenu title="Synthetic map, Version 0.1" formats={[EXCEL, PDF]} initiallyOpen />
        ),
      },
      {
        name: "Open, a format that is not available",
        tall: true,
        render: () => (
          <DownloadMenu
            title="Synthetic map, Version 0.1"
            initiallyOpen
            formats={[
              EXCEL,
              {
                ...PDF,
                disabled: true,
                disabledReason: "The PDF is not available in this version.",
              },
            ]}
          />
        ),
      },
    ],
  },
  {
    id: "idchip",
    title: "IdChip",
    covers: ["IdChip"],
    description:
      "The short id of the item a panel is about: white on navy, 12 px bold. It is a label, not a status.",
    states: [
      { name: "A group number", render: () => <IdChip>1</IdChip> },
      { name: "A sub-capability number", render: () => <IdChip>1.1.2</IdChip> },
    ],
  },
  {
    id: "detaillist",
    title: "DetailList",
    covers: ["DetailList"],
    description:
      "Labels and values in a two-column grid, as a real description list. The label column is 100 px; a value can be any content, and a value that is not recorded says Not recorded.",
    states: [
      {
        name: "Status, basis and why",
        render: () => (
          <DetailList
            items={[
              { label: "Status", value: <Chip variant="blue">Hypothesis</Chip> },
              {
                label: "Basis",
                value: "Inferred from industry knowledge. Not from your documents.",
              },
              {
                label: "Why It Is Here",
                value:
                  "A synthetic reason that is long enough to wrap onto a second line of the panel.",
              },
            ]}
          />
        ),
      },
      {
        name: "A value not recorded",
        render: () => (
          <DetailList
            items={[
              { label: "Status", value: <Chip variant="neutral">Not recorded</Chip> },
              { label: "Why It Is Here", value: "Not recorded" },
            ]}
          />
        ),
      },
    ],
  },
  {
    id: "sectionlabel",
    title: "SectionLabel",
    covers: ["SectionLabel"],
    description:
      "The heading of one section of the right-hand panel: 12 px bold navy under a rule. The first one has no rule above it.",
    states: [
      {
        name: "The first label and a later one",
        render: () => (
          <Stack gap="1">
            <SectionLabel first>Where It Sits</SectionLabel>
            <Text>Level 3, capability. Synthetic group one / Synthetic capability one</Text>
            <SectionLabel>Status and Basis</SectionLabel>
            <Text>Synthetic content under the second label.</Text>
          </Stack>
        ),
      },
    ],
  },
  {
    id: "screenframe",
    title: "ScreenFrame",
    covers: ["ScreenFrame"],
    description:
      "A screen that fills the height of the content area in three parts: a header that stays at the top, a body that is the only part that scrolls (16 px above and below, 24 px at the sides, no wider than a page), and a dock that stays at the bottom. Home and the other pages do not use it.",
    states: [
      {
        name: "Header, scrolling body and dock",
        render: () => (
          <PreviewStage>
            <ScreenFrame
              header={
                <PhaseBar
                  title="Frame"
                  status="Map to Confirm"
                  statusVariant="purple"
                  steps={steps(2)}
                  stepsLabel="Steps in the framed preview"
                />
              }
              dock={
                <Dock
                  hint="Review the map, then confirm it as the baseline."
                  action={<Button>Confirm as Baseline</Button>}
                />
              }
            >
              {FILLER.map((line) => (
                <Text key={line}>{line}</Text>
              ))}
            </ScreenFrame>
          </PreviewStage>
        ),
      },
      {
        name: "Centred body",
        render: () => (
          <PreviewStage>
            <ScreenFrame
              centerBody
              header={
                <PhaseBar
                  title="Frame"
                  status="In Progress"
                  statusVariant="purple"
                  badge="live"
                  steps={steps(1)}
                  stepsLabel="Steps in the centred preview"
                />
              }
            >
              <Panel title="A card in the middle">
                <Text>The body's content sits in the middle of the area, both ways.</Text>
              </Panel>
            </ScreenFrame>
          </PreviewStage>
        ),
      },
      {
        name: "No dock",
        render: () => (
          <PreviewStage>
            <ScreenFrame
              header={
                <PhaseBar
                  title="Frame"
                  status="In Progress"
                  statusVariant="purple"
                  steps={steps(0)}
                  stepsLabel="Steps in the preview with no dock"
                />
              }
            >
              <Text>A screen with a header and a body only.</Text>
            </ScreenFrame>
          </PreviewStage>
        ),
      },
    ],
  },
  {
    id: "dock",
    title: "Dock",
    covers: ["Dock"],
    description:
      "The bottom region of a screen: white with a rule above it. A foot holds a 12 px hint at the left and the screen's one primary action at the right; a chat panel (Refine with AI, M4b) goes above the foot.",
    states: [
      {
        name: "Hint and action",
        render: () => (
          <Dock
            hint="Review the map, refine it if needed, then confirm it as the baseline."
            action={<Button>Confirm as Baseline</Button>}
          />
        ),
      },
      {
        name: "Hint only",
        render: () => <Dock hint="Baseline version 0.1 is frozen." />,
      },
      {
        name: "With a chat slot",
        render: () => (
          <Dock
            chat={
              <Panel title="Refine with AI, in its slot" titleLevel={3}>
                <Text tone="muted">The Refine with AI panel is drawn here from M4b.</Text>
              </Panel>
            }
            hint="Review the map, refine it if needed, then confirm it as the baseline."
            action={<Button>Confirm as Baseline</Button>}
          />
        ),
      },
    ],
  },
  {
    id: "capabilitytree",
    title: "CapabilityTree",
    covers: ["CapabilityTree"],
    description:
      "The capability map as an indented list: groups on a tinted bar, capabilities under them, sub-capabilities under those. A group and a capability open and close with a plus or minus button; the whole row is a button that selects the node. Children are in the page only while open. Press the buttons to try it.",
    states: [
      { name: "Collapsed", render: () => <TreeDemo nodes={buildTree(false)} expanded={[]} /> },
      {
        name: "One group expanded",
        render: () => <TreeDemo nodes={buildTree(false)} expanded={["1"]} />,
      },
      {
        name: "Fully expanded",
        render: () => <TreeDemo nodes={buildTree(false)} expanded={ALL_IDS} />,
      },
      {
        name: "A row selected",
        render: () => <TreeDemo nodes={buildTree(false)} expanded={["1", "1.1"]} selected="1.1" />,
      },
      {
        name: "A group selected",
        render: () => <TreeDemo nodes={buildTree(false)} expanded={["1"]} selected="1" />,
      },
      {
        name: "With chips",
        render: () => <TreeDemo nodes={buildTree(true)} expanded={["1", "1.1"]} />,
      },
      {
        name: "A long name wraps",
        render: () => (
          <TreeDemo
            expanded={["1"]}
            nodes={[
              {
                id: "1",
                name: "A synthetic group whose name is long enough that it has to wrap onto a second line when the row is narrow",
                level: 2,
                summary: "1 capability",
                chips: <Chip variant="blue">Hypothesis</Chip>,
                children: [
                  {
                    id: "1.1",
                    name: "A synthetic capability whose name is also long enough that it has to wrap onto a second line when the row is narrow",
                    level: 3,
                    chips: <Chip variant="blue">Hypothesis</Chip>,
                  },
                ],
              },
            ]}
          />
        ),
      },
    ],
  },
];
