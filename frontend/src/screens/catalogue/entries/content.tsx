// Catalogue entries for the content components. Everything here is synthetic and labelled
// Illustrative at the top of the page. No BASF text appears anywhere.
import { useState } from "react";
import {
  Banner,
  Button,
  Card,
  DataTable,
  EmptyState,
  Columns,
  CoverageBar,
  EvidenceBlock,
  Field,
  InitiativeCard,
  KebabMenu,
  NameButton,
  Page,
  PageHeader,
  Badge,
  Panel,
  PhaseBar,
  ProgressBar,
  ProgressStrip,
  ReviewActions,
  RunCard,
  RowButton,
  Select,
  StageList,
  StatTile,
  Text,
  type BannerVariant,
  type Column,
  type PhaseStates,
  type ReviewState,
  type StageItem,
  type StageStatus,
  type StepState,
} from "../../../ui";
import type { CatalogueEntry } from "../types";

const BANNERS: Record<BannerVariant, { title: string; body: string }> = {
  info: { title: "Information", body: "This is background the reader may want." },
  warning: { title: "Needs review", body: "Three synthetic units are waiting for a decision." },
  error: {
    title: "Could not read the folder",
    body: "The data folder could not be read. Retry once it is fixed.",
  },
  success: { title: "Saved", body: "The synthetic change was saved." },
  upcoming: {
    title: "Upcoming in a Future Release",
    body: "Preview of a screen that is not built in this version. Nothing here is saved.",
  },
};

const REVIEW_STATES: Record<ReviewState, true> = {
  not_reviewed: true,
  accepted: true,
  edited: true,
  rejected: true,
};

const STEP_STATES: Record<StepState, string> = {
  done: "Done",
  current: "Current",
  supplied: "Supplied (imported), not confirmed",
  todo: "Not started",
};

interface SyntheticSource {
  id: string;
  name: string;
  pages: number | null;
}
const SOURCE_COLUMNS: Column<SyntheticSource>[] = [
  { key: "name", header: "Name", rowHeader: true, render: (row) => row.name },
  { key: "pages", header: "Pages", align: "end", render: (row) => row.pages ?? "Not recorded" },
];
const SOURCES: SyntheticSource[] = [
  { id: "S1", name: "Synthetic source one", pages: 12 },
  { id: "S2", name: "Synthetic source two", pages: null },
];

const PHASES: PhaseStates = ["done", "current", "todo", "todo", "todo"];

const EVIDENCE = {
  sourceId: "S1",
  location: "p. 6",
  excerpt: "A synthetic quoted sentence from a synthetic source.",
  basis: "Stated",
  confidence: "High",
  provenance: "Automated",
  verification: "verified",
} as const;

const card = (overrides: Partial<Parameters<typeof InitiativeCard>[0]> = {}) => (
  <InitiativeCard
    name="Synthetic initiative"
    industry="Synthetic industry"
    badge={null}
    phases={PHASES}
    updated="Updated 2 days ago"
    capabilities={14}
    openItems={4}
    deliverables={null}
    next="Confirm the baseline"
    onOpen={() => undefined}
    {...overrides}
  />
);

// The prototype's own stage names (synthetic), for the run entries.
const GENERATION_STAGES = [
  "Reading what you wrote",
  "Choosing a way to structure the industry",
  "Building the value chain",
  "Adding capabilities and sub-capabilities",
  "Checking the structure",
];

function stagesAt(current: number, last: StageStatus = "in_progress"): StageItem[] {
  return GENERATION_STAGES.map((name, index) => {
    if (index < current) return { name, status: "done" as const };
    if (index === current) return { name, status: last };
    return { name, status: last === "in_progress" ? ("waiting" as const) : ("not_run" as const) };
  });
}

const RUN_DETAIL = "The map is built in stages, then checked.";
const RUN_TITLE = "Generating Your Capability Map";
const PROPOSED = "proposed, not approved";

/** Two synthetic rows whose first cell is the button that chooses the row. */
function ChoosableRows() {
  const [chosen, setChosen] = useState<string | null>("SY-02");
  const rows = [
    { id: "SY-01", label: "Check the papers", role: "Clerk" },
    { id: "SY-02", label: "Approve the file", role: "Manager" },
  ];
  return (
    <DataTable
      caption="Synthetic steps, choosable"
      columns={[
        { key: "id", header: "Step", render: (row) => row.id },
        { key: "label", header: "Control", render: (row) => row.label },
        { key: "role", header: "Role", render: (row) => row.role },
      ]}
      rows={rows}
      rowKey={(row) => row.id}
      selectedKey={chosen}
      selectLabel={(row) => `Select ${row.id}`}
      onSelectRow={(row) => setChosen(row.id)}
    />
  );
}

/** Rows with a tick box in front, for sending many at once: one sent row that cannot be ticked, a
 * header box that shows "some" when only part of the rest is ticked. */
function TickableRows({ initial }: { initial: string[] }) {
  const [ticked, setTicked] = useState<ReadonlySet<string>>(new Set(initial));
  const rows = [
    { id: "SY-01", label: "Check the papers", sent: null },
    { id: "SY-02", label: "Approve the file", sent: null },
    { id: "SY-03", label: "File the record", sent: "REQ-001" },
  ];
  const open = rows.filter((row) => row.sent === null);
  const count = open.filter((row) => ticked.has(row.id)).length;
  return (
    <DataTable
      caption="Synthetic rules, tickable"
      selection={{
        isChecked: (row) => ticked.has(row.id),
        isDisabled: (row) => row.sent !== null,
        onToggle: (row, checked) =>
          setTicked((current) => {
            const next = new Set(current);
            if (checked) next.add(row.id);
            else next.delete(row.id);
            return next;
          }),
        state: count === 0 ? "none" : count === open.length ? "all" : "some",
        onToggleAll: (checked) =>
          setTicked(checked ? new Set(open.map((row) => row.id)) : new Set()),
        rowLabel: (row) => (row.sent ? `${row.id} was sent as ${row.sent}` : `Select ${row.id}`),
        allLabel: `Select all ${open.length} rows not yet sent`,
      }}
      columns={[
        { key: "id", header: "Rule", rowHeader: true, render: (row) => row.id },
        { key: "label", header: "Statement", render: (row) => row.label },
        { key: "sent", header: "Requirement", fit: true, render: (row) => row.sent ?? "Not sent" },
      ]}
      rows={rows}
      rowKey={(row) => row.id}
    />
  );
}

export const CONTENT_ENTRIES: CatalogueEntry[] = [
  {
    id: "wherebar",
    title: "PhaseBar (Where They Are)",
    covers: ["PhaseBar"],
    description:
      "One stacked bar, a segment for each phase sized by how many initiatives are in it, and a legend that says each count in words. The colours are decoration; the legend carries the meaning. The five colours are proposed and wait for the Designer.",
    states: [
      {
        name: "Four initiatives across three phases",
        render: () => (
          <PhaseBar
            title="Where They Are"
            summary="4 in progress"
            segments={[
              { label: "Frame", count: 1 },
              { label: "Discover", count: 1 },
              { label: "Design and Validate", count: 2 },
              { label: "Decide", count: 0 },
              { label: "Deliver", count: 0 },
            ]}
          />
        ),
      },
      {
        name: "Every phase has one",
        render: () => (
          <PhaseBar
            title="Where They Are"
            summary="5 in progress"
            segments={[
              { label: "Frame", count: 1 },
              { label: "Discover", count: 1 },
              { label: "Design and Validate", count: 1 },
              { label: "Decide", count: 1 },
              { label: "Deliver", count: 1 },
            ]}
          />
        ),
      },
      {
        name: "Nothing in any phase, with a note",
        render: () => (
          <PhaseBar
            title="Where They Are"
            summary="0 in progress"
            segments={[
              { label: "Frame", count: 0 },
              { label: "Discover", count: 0 },
              { label: "Design and Validate", count: 0 },
              { label: "Decide", count: 0 },
              { label: "Deliver", count: 0 },
            ]}
            note={<Text small>2 with no current phase recorded</Text>}
          />
        ),
      },
    ],
  },
  {
    id: "rowbutton",
    title: "RowButton and NameButton",
    covers: ["RowButton", "NameButton"],
    description:
      "RowButton is a full-width button with a bold line and a small line, one entry of a list to open (Needs Your Attention). NameButton is a name in a table row that opens the thing: bold, no box.",
    states: [
      {
        name: "A row",
        render: () => (
          <RowButton
            title="Synthetic initiative"
            description="Confirm the baseline"
            onClick={() => undefined}
          />
        ),
      },
      {
        name: "A name in a row",
        render: () => <NameButton onClick={() => undefined}>Synthetic initiative</NameButton>,
      },
    ],
  },
  {
    id: "columns",
    title: "Columns",
    covers: ["Columns"],
    description:
      "Two columns, the main one about 1.6 times as wide as the side one and as tall as it. Below 800 px they stack.",
    states: [
      {
        name: "A main column and a side column",
        render: () => (
          <Columns
            main={
              <Panel title="Main">
                <Text>The wide column.</Text>
              </Panel>
            }
            side={
              <Panel title="Side">
                <Text>The narrow column.</Text>
              </Panel>
            }
          />
        ),
      },
    ],
  },
  {
    id: "page",
    title: "Page, PageHeader and Panel",
    covers: ["Page", "PageHeader", "Panel"],
    description:
      "The content column of a screen, its one level-one heading, and the bordered panel that groups related content.",
    states: [
      {
        name: "A page with a header and a panel",
        render: () => (
          <Page>
            <PageHeader
              title="Synthetic page"
              description="One sentence on what this screen is for."
              badges={<Badge kind="illustrative" />}
              actions={<Button>Primary action</Button>}
            />
            <Panel title="A panel">
              <Text>Related content sits together.</Text>
            </Panel>
          </Page>
        ),
      },
      {
        name: "A panel on the surface tone",
        render: () => (
          <Panel title="Surface panel" tone="surface">
            <Text>Content.</Text>
          </Panel>
        ),
      },
      {
        name: "A roomy panel with a badge beside its heading",
        render: () => (
          <Panel title="Roomy panel" size="roomy" aside={<Badge kind="live" />}>
            <Text>The staged-progress card uses this padding, as the prototype does.</Text>
          </Panel>
        ),
      },
    ],
  },
  {
    id: "empty",
    title: "EmptyState",
    covers: ["EmptyState"],
    description: "Says what belongs here, why, and offers the one action that starts it.",
    states: [
      {
        name: "With an action",
        render: () => (
          <EmptyState
            icon="plus"
            title="Nothing here yet"
            description="This holds the synthetic items you add."
            action={<Button>Add the first one</Button>}
          />
        ),
      },
      {
        name: "Without an action",
        render: () => (
          <EmptyState
            title="No match"
            description="Clear the search or the filter."
            titleLevel={3}
          />
        ),
      },
    ],
  },
  {
    id: "banner",
    title: "Banner",
    covers: ["Banner"],
    description:
      "A message in the page. An error is announced at once; the others wait their turn. With a lead it is the prototype's run-in note: bold first words and the message in one paragraph, no icon unless it asks for one (default, none, or a teal check).",
    states: [
      ...(Object.keys(BANNERS) as BannerVariant[]).map((variant) => ({
        name: variant,
        render: () => (
          <Banner variant={variant} title={BANNERS[variant].title}>
            {BANNERS[variant].body}
          </Banner>
        ),
      })),
      {
        name: "Run-in note, amber, no icon",
        render: () => (
          <Banner variant="warning" lead="This synthetic map is a hypothesis.">
            It comes from general knowledge, not from evidence. Review it, then confirm it as the
            baseline.
          </Banner>
        ),
      },
      {
        name: "Run-in note, amber, with a close button",
        render: () => (
          <Banner
            variant="warning"
            lead="Supplied model, imported as given."
            onDismiss={() => undefined}
          >
            Review it, then confirm it as the baseline. Discover tests it against your documents.
          </Banner>
        ),
      },
      {
        name: "Run-in note, teal, with a check",
        render: () => (
          <Banner variant="success" lead="Model added." icon="check">
            1 top level, 5 groups, 15 capabilities, 33 sub-capabilities. The counts match the totals
            declared in the file.
          </Banner>
        ),
      },
      {
        name: "Run-in note, teal, no icon",
        render: () => (
          <Banner variant="success" lead="Baseline confirmed. Version 0.1 is frozen.">
            A later change creates version 0.2 and marks what depends on it as stale.
          </Banner>
        ),
      },
      {
        name: "Run-in note, error, with an action",
        render: () => (
          <Banner
            variant="error"
            lead="Could not read the file."
            icon="default"
            action={<Button variant="secondary">Choose a different file</Button>}
          >
            Nothing was kept.
          </Banner>
        ),
      },
      {
        name: "Error with Retry",
        render: () => (
          <Banner
            variant="error"
            title="Could not read the folder"
            action={<Button variant="secondary">Retry</Button>}
          >
            Nothing was changed. Retry once the folder can be read.
          </Banner>
        ),
      },
    ],
  },
  {
    id: "stat",
    title: "StatTile and ProgressBar",
    covers: ["StatTile", "ProgressBar"],
    description:
      "A count and a bar. No recorded value reads Not recorded, never 0 and never an empty bar. A recorded zero is real.",
    states: [
      { name: "A count", render: () => <StatTile label="Initiatives" value={3} /> },
      { name: "A recorded zero", render: () => <StatTile label="Open Items" value={0} /> },
      {
        name: "Not recorded",
        render: () => <StatTile label="Deliverables Generated" value={null} />,
      },
      {
        name: "A count with a line under it for a count kept apart",
        render: () => <StatTile label="Open Items" value={49} note="plus 3 computed" />,
      },
      { name: "A bar", render: () => <ProgressBar label="Pages read" value={40} /> },
      { name: "A bar at zero", render: () => <ProgressBar label="Pages read" value={0} /> },
      {
        name: "A bar, not recorded",
        render: () => <ProgressBar label="Pages read" value={null} />,
      },
    ],
  },
  {
    id: "strip",
    title: "ProgressStrip",
    covers: ["ProgressStrip"],
    description:
      "One segment per step. Done is solid teal, current is solid purple, supplied (imported, not confirmed) is hollow with a solid teal edge, not started is hollow with a dashed edge, and each carries its state as text. The supplied look is proposed and waits for the Designer.",
    states: [
      {
        name: "Every state",
        render: () => (
          <ProgressStrip
            label="Progress by phase"
            steps={(Object.keys(STEP_STATES) as StepState[]).map((state) => ({
              label: STEP_STATES[state],
              state,
            }))}
          />
        ),
      },
      {
        name: "The reference initiative: Frame supplied, Discover current",
        render: () => (
          <ProgressStrip
            label="Progress by phase, the reference initiative"
            steps={[
              { label: "Frame", state: "supplied" },
              { label: "Discover", state: "current" },
              { label: "Design and Validate", state: "todo" },
              { label: "Decide", state: "todo" },
              { label: "Deliver", state: "todo" },
            ]}
          />
        ),
      },
      {
        name: "Five phases",
        render: () => (
          <ProgressStrip
            label="Progress by phase, five phases"
            steps={[
              { label: "Frame", state: "done" },
              { label: "Discover", state: "done" },
              { label: "Design and Validate", state: "current" },
              { label: "Decide", state: "todo" },
              { label: "Deliver", state: "todo" },
            ]}
          />
        ),
      },
    ],
  },
  {
    id: "card",
    title: "Card and InitiativeCard",
    covers: ["Card", "InitiativeCard"],
    description:
      "The card base and the Home card. A count with no record reads Not recorded. A reference initiative carries the Reference run badge and its menu items say why they are disabled.",
    states: [
      {
        name: "Card",
        render: () => (
          <Card>
            <Text>A plain card.</Text>
          </Card>
        ),
      },
      {
        name: "Card being edited (a purple edge)",
        render: () => (
          <Card tone="editing" size="roomy">
            <Text>A form takes the place of the card's content.</Text>
          </Card>
        ),
      },
      { name: "Initiative card", render: () => card() },
      { name: "Initiative card, reference", render: () => card({ badge: "reference" }) },
      { name: "Initiative card, live", render: () => card({ badge: "live" }) },
      { name: "Initiative card, synthetic", render: () => card({ badge: "synthetic" }) },
      {
        name: "Initiative card, supplied map with a notice",
        render: () =>
          card({
            badge: "reference",
            phases: ["supplied", "current", "todo", "todo", "todo"],
            notice: (
              <Banner variant="warning" title="Could not be fully loaded">
                A synthetic difference is listed here.
              </Banner>
            ),
          }),
      },
      {
        name: "Initiative card, all phases complete",
        render: () => card({ phases: ["done", "done", "done", "done", "done"] }),
      },
      {
        name: "Initiative card, no phase recorded",
        render: () => card({ phases: ["todo", "todo", "todo", "todo", "todo"] }),
      },
      {
        name: "Initiative card, nothing recorded",
        render: () =>
          card({
            industry: null,
            updated: null,
            capabilities: null,
            openItems: null,
            deliverables: null,
            next: null,
          }),
      },
      {
        name: "Initiative card, open items recorded and computed",
        render: () => card({ openItems: 49, computedOpenItems: "3 computed" }),
      },
      {
        name: "Initiative card, computed zero and a computed count not recorded yet",
        render: () => (
          <>
            {card({ openItems: 49, computedOpenItems: "computed: None" })}
            {card({ openItems: null, computedOpenItems: "computed: Not recorded" })}
          </>
        ),
      },
      {
        name: "Initiative card, with a menu",
        render: () =>
          card({
            menu: (
              <KebabMenu
                label="Actions for Synthetic initiative"
                items={[
                  { id: "rename", label: "Rename" },
                  { id: "delete", label: "Delete", danger: true },
                ]}
              />
            ),
          }),
      },
    ],
  },
  {
    id: "table",
    title: "DataTable",
    covers: ["DataTable"],
    description:
      "A real table: a caption, column headers with scope, and a row header, so a screen reader announces each cell with its row and column.",
    states: [
      {
        name: "With rows",
        render: () => (
          <DataTable
            caption="Synthetic sources"
            columns={SOURCE_COLUMNS}
            rows={SOURCES}
            rowKey={(row) => row.id}
          />
        ),
      },
      {
        name: "With a row menu open (drawn on the page, never clipped by the table)",
        tall: true,
        render: () => (
          <DataTable
            caption="Synthetic sources with actions"
            columns={[
              ...SOURCE_COLUMNS,
              {
                key: "actions",
                header: "Actions",
                headerHidden: true,
                render: (row: SyntheticSource) => (
                  <KebabMenu
                    label={`Actions for ${row.name}`}
                    initiallyOpen
                    items={[
                      { id: "rename", label: "Rename" },
                      { id: "delete", label: "Delete", danger: true },
                    ]}
                  />
                ),
              },
            ]}
            rows={SOURCES.slice(0, 1)}
            rowKey={(row) => row.id}
          />
        ),
      },
      {
        name: "Compact, with a control and a bar in a row, the narrow columns fitted to their content",
        render: () => (
          <DataTable
            caption="Synthetic sources, compact"
            compact
            columns={[
              { key: "id", header: "Source", rowHeader: true, fit: true, render: (row) => row.id },
              { key: "name", header: "File", render: (row) => row.name },
              {
                key: "role",
                header: "Role",
                fit: true,
                render: (row) => (
                  <Field label={`Role of ${row.id}`} labelHidden>
                    {(control) => (
                      <Select
                        {...control}
                        defaultValue="As-Is"
                        options={[
                          { value: "As-Is", label: "As-Is" },
                          { value: "Reference", label: "Reference" },
                        ]}
                      />
                    )}
                  </Field>
                ),
              },
              {
                key: "coverage",
                header: "Coverage",
                fit: true,
                render: (row) => (
                  <CoverageBar
                    label={`Coverage of ${row.id}`}
                    coverage={
                      row.pages === null
                        ? null
                        : { read_as_text: row.pages, read_from_images: 0, cannot_be_read: 0 }
                    }
                  />
                ),
              },
            ]}
            rows={SOURCES}
            rowKey={(row) => row.id}
          />
        ),
      },
      {
        name: "Choosable rows, the second chosen (the Process Map's Control Points and Handovers)",
        render: () => <ChoosableRows />,
      },
      {
        name: "Tick boxes, none ticked (a row already sent cannot be ticked)",
        render: () => <TickableRows initial={[]} />,
      },
      {
        name: "Tick boxes, one of two ticked (the header box shows a dash)",
        render: () => <TickableRows initial={["SY-01"]} />,
      },
      {
        name: "Tick boxes, every row that can be ticked is ticked",
        render: () => <TickableRows initial={["SY-01", "SY-02"]} />,
      },
      {
        name: "Empty",
        render: () => (
          <DataTable
            caption="Synthetic sources, none yet"
            columns={SOURCE_COLUMNS}
            rows={[]}
            rowKey={(row: SyntheticSource) => row.id}
            empty="No sources yet."
          />
        ),
      },
    ],
  },
  {
    id: "evidence",
    title: "EvidenceBlock (display only)",
    covers: ["EvidenceBlock"],
    description:
      "Source, location, basis, confidence, provenance and verification, always in the same place and words. Display only in M1. The units are synthetic.",
    states: [
      { name: "Stated, high confidence, verified", render: () => <EvidenceBlock {...EVIDENCE} /> },
      {
        name: "Inferred, low confidence, spot-check pending",
        render: () => (
          <EvidenceBlock
            {...EVIDENCE}
            basis="Inferred"
            confidence="Low"
            verification="vision_spot_check_pending"
          />
        ),
      },
      {
        name: "Not stated in source, added by a person",
        render: () => (
          <EvidenceBlock
            {...EVIDENCE}
            excerpt=""
            provenance="Manual"
            verification="proposed"
            addedReason="Raised in a synthetic workshop."
          />
        ),
      },
      {
        name: "Medium confidence, edited, verified by a person",
        render: () => (
          <EvidenceBlock
            {...EVIDENCE}
            confidence="Medium"
            provenance="Edited"
            verification="verified_by_human"
          />
        ),
      },
      {
        name: "Imported, the file states nothing (stored word Not recorded)",
        render: () => (
          <EvidenceBlock
            {...EVIDENCE}
            sourceId=""
            location=""
            excerpt=""
            basis="Not recorded"
            confidence="Not recorded"
            provenance="Not recorded"
            verification="proposed"
          />
        ),
      },
      {
        name: "Values not recorded",
        render: () => (
          <EvidenceBlock
            {...EVIDENCE}
            basis={null}
            confidence={null}
            provenance={null}
            verification={null}
          />
        ),
      },
      {
        name: "Rejected by a verifier",
        render: () => <EvidenceBlock {...EVIDENCE} verification="rejected" />,
      },
      {
        name: "Verify externally",
        render: () => <EvidenceBlock {...EVIDENCE} verifyExternally />,
      },
    ],
  },
  {
    id: "review",
    title: "ReviewActions (display only)",
    covers: ["ReviewActions"],
    description:
      "Accept, Edit, Reject, Reset Review and Comment, mirroring the rules in the review service. Display only in M1.",
    states: [
      ...(Object.keys(REVIEW_STATES) as ReviewState[]).map((review) => ({
        name: review,
        render: () => <ReviewActions review={review} />,
      })),
      {
        name: "A verifier rejected the unit",
        render: () => <ReviewActions review="not_reviewed" failedVerifier />,
      },
      {
        name: "Rejected by a person: Restore takes the place of Reject, no Comment button",
        render: () => <ReviewActions review="rejected" canRestore showComment={false} />,
      },
      {
        name: "Locked, with the reason (an approved baseline)",
        render: () => (
          <ReviewActions
            review="accepted"
            locked="Version 0.1 is frozen. Open version 0.2 to change it."
            showComment={false}
          />
        ),
      },
    ],
  },
  {
    id: "stages",
    title: "StageList",
    covers: ["StageList"],
    description:
      "The named steps of a run, each with a marker and one word at the right. Waiting, In progress and Done are drawn by the prototype. Failed, Stopped and Not run are not in the prototype: they are proposed, not approved, and wait for the Designer. The state is always a word, never only a colour.",
    states: [
      {
        name: "Mid-run, as the prototype draws it",
        render: () => <StageList label="Progress of this run" stages={stagesAt(3)} />,
      },
      {
        name: "Every state",
        render: () => (
          <StageList
            label="Every state of a stage"
            stages={(
              ["waiting", "in_progress", "done", "failed", "stopped", "not_run"] as const
            ).map((status) => ({ name: `A stage that is ${status.replace("_", " ")}`, status }))}
          />
        ),
      },
      {
        name: `A failed run (${PROPOSED})`,
        render: () => <StageList label="Progress of a failed run" stages={stagesAt(3, "failed")} />,
      },
    ],
  },
  {
    id: "run",
    title: "RunCard",
    covers: ["RunCard"],
    description:
      "The staged-progress card, as the prototype draws it for a map being generated and an as-is assessment: a title, one line, the named stages and Cancel, in a card at most 720 px wide. Added to the prototype, each for a rule: the Live or Reference run badge (FND-07), a line that speaks of a replay only when it is one (AIS-14), and the counts (AIS-11). The states the prototype does not draw (cancelling, failed, partial, cancelled, completed with a warning) are proposed, not approved, and wait for the Designer.",
    states: [
      {
        name: "Running, live",
        render: () => (
          <RunCard
            title={RUN_TITLE}
            detail={RUN_DETAIL}
            mode="live"
            status="running"
            stages={stagesAt(3)}
            onCancel={() => {}}
          />
        ),
      },
      {
        name: "Running, a reference run, worded as the prototype words it",
        render: () => (
          <RunCard
            title={RUN_TITLE}
            detail={RUN_DETAIL}
            mode="reference"
            status="running"
            stages={stagesAt(3)}
            onCancel={() => {}}
          />
        ),
      },
      {
        name: "With counts, some not recorded",
        render: () => (
          <RunCard
            title="Running the As-Is Assessment"
            detail="Each step is checked against its source page."
            mode="live"
            status="running"
            stages={stagesAt(1)}
            counts={{ proposed: 12, verified: null, rejected: null }}
            onCancel={() => {}}
          />
        ),
      },
      {
        name: `Cancelling (${PROPOSED})`,
        render: () => (
          <RunCard
            title={RUN_TITLE}
            detail={RUN_DETAIL}
            mode="live"
            status="cancelling"
            stages={stagesAt(3)}
          />
        ),
      },
      {
        name: `Failed, with Retry and Open reference data (${PROPOSED})`,
        render: () => (
          <RunCard
            title={RUN_TITLE}
            detail={RUN_DETAIL}
            mode="live"
            status="failed"
            stages={stagesAt(3, "failed")}
            error={{
              message: "No reply within the configured time.",
              kept: "No unit was kept.",
              retryable: true,
            }}
            onRetry={() => {}}
            onOpenReference={() => {}}
          />
        ),
      },
      {
        name: `Failed, a repeat may fail the same way (${PROPOSED})`,
        render: () => (
          <RunCard
            title={RUN_TITLE}
            detail={RUN_DETAIL}
            mode="live"
            status="failed"
            stages={stagesAt(1, "failed")}
            error={{
              message: "The API rejected the credentials.",
              kept: "No unit was kept.",
              retryable: false,
            }}
            onRetry={() => {}}
            onOpenReference={() => {}}
          />
        ),
      },
      {
        name: `Partial after Cancel (${PROPOSED})`,
        render: () => (
          <RunCard
            title="Running the As-Is Assessment"
            detail="Each step is checked against its source page."
            mode="live"
            status="partial"
            stages={[
              { name: "Reading the documents", status: "done" },
              { name: "Extracting steps and roles", status: "stopped" },
              { name: "Building the process map", status: "not_run" },
            ]}
            counts={{ proposed: 14, verified: 12, rejected: 2 }}
            keptText="12 verified unit(s) were kept."
          />
        ),
      },
      {
        name: `Cancelled, nothing kept (${PROPOSED})`,
        render: () => (
          <RunCard
            title={RUN_TITLE}
            detail={RUN_DETAIL}
            mode="live"
            status="cancelled"
            stages={stagesAt(1, "stopped")}
          />
        ),
      },
      {
        name: `Completed with a warning (${PROPOSED})`,
        render: () => (
          <RunCard
            title="Running the As-Is Assessment"
            detail="Each step is checked against its source page."
            mode="live"
            status="completed"
            stages={GENERATION_STAGES.slice(0, 3).map((name) => ({
              name,
              status: "done" as const,
            }))}
            counts={{ proposed: 3, verified: 0, rejected: 3 }}
            warnings={["Every unit was rejected, so none was kept."]}
          />
        ),
      },
    ],
  },
  {
    id: "coveragebar",
    title: "CoverageBar",
    covers: ["CoverageBar"],
    description:
      "How the pages of a source will be read (DIS-04): teal for text, amber for pages read from images, red and hatched for pages that cannot be read. The hatch is the cue that is not colour; the legend and the accessible name carry the numbers. A source with no recorded coverage says Not recorded and draws no bar.",
    states: [
      {
        name: "All read as text",
        render: () => (
          <CoverageBar
            label="Coverage of S1"
            coverage={{ read_as_text: 40, read_from_images: 0, cannot_be_read: 0 }}
          />
        ),
      },
      {
        name: "Mixed, as a table row",
        render: () => (
          <CoverageBar
            label="Coverage of S1"
            coverage={{ read_as_text: 35, read_from_images: 5, cannot_be_read: 0 }}
          />
        ),
      },
      {
        name: "With pages that cannot be read",
        render: () => (
          <CoverageBar
            label="Coverage of S2"
            coverage={{ read_as_text: 30, read_from_images: 4, cannot_be_read: 6 }}
          />
        ),
      },
      {
        name: "Total, with the legend",
        render: () => (
          <CoverageBar
            size="total"
            legend
            label="Reading coverage across all sources"
            coverage={{ read_as_text: 72, read_from_images: 5, cannot_be_read: 1 }}
          />
        ),
      },
      {
        name: "Total, with the legend, nothing from images",
        render: () => (
          <CoverageBar
            size="total"
            legend
            label="Reading coverage across all sources"
            coverage={{ read_as_text: 10, read_from_images: 0, cannot_be_read: 0 }}
          />
        ),
      },
      {
        name: "Zero pages",
        render: () => (
          <CoverageBar
            label="Coverage of S3"
            coverage={{ read_as_text: 0, read_from_images: 0, cannot_be_read: 0 }}
          />
        ),
      },
      {
        name: "Not recorded",
        render: () => <CoverageBar label="Coverage of S4" coverage={null} />,
      },
    ],
  },
];
