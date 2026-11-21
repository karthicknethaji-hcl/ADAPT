// Catalogue entries for the content components. Everything here is synthetic and labelled
// Illustrative at the top of the page. No BASF text appears anywhere.
import {
  Banner,
  Button,
  Card,
  DataTable,
  EmptyState,
  Columns,
  EvidenceBlock,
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
  RowButton,
  StatTile,
  Text,
  type BannerVariant,
  type Column,
  type PhaseStates,
  type ReviewState,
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
      "A message in the page. An error is announced at once; the others wait their turn.",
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
    ],
  },
];
