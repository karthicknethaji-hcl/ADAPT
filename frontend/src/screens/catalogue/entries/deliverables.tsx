// Catalogue entries for the parts the Overview, Deliverables, Decide and Deliver screens add (M8; spec
// 07): NextActionCard, Pipeline, ActivityList, TemplateList, RoadmapColumn and GroupedTable. Synthetic
// content only: no BASF text and no recorded value; a blank is "Not recorded".
import {
  ActivityList,
  BulletList,
  Button,
  Chip,
  DecisionList,
  EmptyState,
  GroupedTable,
  NextActionCard,
  Pipeline,
  RoadmapColumn,
  TemplateList,
  type Column,
  type PipelineStepSpec,
  type PipelineStepState,
} from "../../../ui";
import type { CatalogueEntry } from "../types";

const STEP_STATES: Record<PipelineStepState, PipelineStepSpec> = {
  done: {
    number: 1,
    name: "Frame",
    line: "Capability Map Creation",
    status: "Baseline Version 0.1",
    state: "done",
  },
  current: {
    number: 2,
    name: "Discover",
    line: "As-Is Assessment",
    status: "Findings to Review",
    state: "current",
  },
  todo: {
    number: 3,
    name: "Design and Validate",
    line: "Future-State Assessment",
    status: "Waits for Discover",
    state: "todo",
  },
  upcoming: {
    number: 4,
    name: "Decide",
    line: "Business Case Establishment",
    status: "Upcoming",
    state: "upcoming",
  },
};

const ACTIVITY = [
  {
    text: "Approved the Process Map baseline, version 0.1",
    when: "22 Nov 2026, 14:05 UTC",
    at: "2026-11-22T14:05:00.000Z",
  },
  {
    text: "Edited step ST-05",
    when: "22 Nov 2026, 13:40 UTC",
    at: "2026-11-22T13:40:00.000Z",
  },
];

interface SampleRow {
  id: string;
  name: string;
  status: string;
}

const COLUMNS: Column<SampleRow>[] = [
  { key: "name", header: "Name", render: (row) => row.name, rowHeader: true },
  { key: "status", header: "Status", render: (row) => <Chip variant="plain">{row.status}</Chip> },
];

export const DELIVERABLES_ENTRIES: CatalogueEntry[] = [
  {
    id: "bullet-list",
    title: "BulletList",
    covers: ["BulletList"],
    description:
      "A plain bulleted list of short sentences: what Decide says a person will be able to do later. Text only.",
    states: [
      {
        name: "Three lines",
        render: () => (
          <BulletList
            label="What you will be able to do"
            items={[
              "Compare options on cost, risk and fit.",
              "Record assumptions next to every number.",
              "Export the business case for approval.",
            ]}
          />
        ),
      },
    ],
  },
  {
    id: "next-action-card",
    title: "NextActionCard",
    covers: ["NextActionCard"],
    description:
      "The Overview's next-action card: a title and one line at the left, the one primary button at the right, in a purple-edged panel. It wraps on a narrow screen with the button under the text.",
    states: [
      {
        name: "Default",
        render: () => (
          <NextActionCard
            title="Confirm the baseline"
            body="Every item is a hypothesis. Refine what is off, then confirm."
            action={<Button>Open the Map</Button>}
          />
        ),
      },
      {
        name: "Everything recorded",
        render: () => (
          <NextActionCard
            title="Open your deliverables"
            body="Everything recorded so far is listed with its status."
            action={<Button>Open Deliverables</Button>}
          />
        ),
      },
    ],
  },
  {
    id: "decision-list",
    title: "DecisionList",
    covers: ["DecisionList"],
    description:
      "The Overview's Needs Your Decision: a full-width button for each decision waiting, each going to where it is made. With none waiting the same box says so and does nothing. A check that did not run is said apart in words.",
    states: [
      {
        name: "Two decisions",
        render: () => (
          <DecisionList
            label="Decisions waiting"
            empty="Nothing needs you right now"
            items={[
              { text: "Confirm the baseline", onOpen: () => undefined },
              { text: "2 Must-Have requirements have no disposition", onOpen: () => undefined },
            ]}
          />
        ),
      },
      {
        name: "Nothing waiting",
        render: () => (
          <DecisionList label="Decisions waiting" empty="Nothing needs you right now" items={[]} />
        ),
      },
      {
        name: "A check did not run",
        render: () => (
          <DecisionList
            label="Decisions waiting"
            empty="Nothing needs you right now"
            items={[]}
            notEvaluated={["Role conflicts are not evaluated for this initiative."]}
          />
        ),
      },
    ],
  },
  {
    id: "pipeline",
    title: "Pipeline",
    covers: ["Pipeline"],
    description:
      "The five phases as tiles that share the row and wrap: a numbered marker (a teal tick when done), the name, what the phase is, and its state in words. A tile opens its phase. The current tile is tinted; Decide and Deliver read Upcoming.",
    states: [
      ...(Object.keys(STEP_STATES) as PipelineStepState[]).map((state) => ({
        name: state,
        render: () => (
          <Pipeline label="Pipeline" steps={[STEP_STATES[state]]} onOpen={() => undefined} />
        ),
      })),
      {
        name: "All five phases",
        render: () => (
          <Pipeline
            label="Pipeline of an initiative"
            steps={[
              STEP_STATES.done,
              STEP_STATES.current,
              STEP_STATES.todo,
              STEP_STATES.upcoming,
              { ...STEP_STATES.upcoming, number: 5, name: "Deliver", line: "Roadmap and Features" },
            ]}
            onOpen={() => undefined}
          />
        ),
      },
    ],
  },
  {
    id: "activity-list",
    title: "ActivityList",
    covers: ["ActivityList"],
    description:
      "Recent Activity: the latest changes, newest first, each with what changed and when. With nothing yet it says so.",
    states: [
      {
        name: "With changes",
        render: () => (
          <ActivityList items={ACTIVITY} empty="No activity yet" label="Recent activity" />
        ),
      },
      {
        name: "No activity yet",
        render: () => <ActivityList items={[]} empty="No activity yet" label="Recent activity" />,
      },
    ],
  },
  {
    id: "template-list",
    title: "TemplateList",
    covers: ["TemplateList"],
    description:
      "The Decide page's Business Case Template: numbered rows, each with a title, one line and a status chip at the right. Nothing in it saves.",
    states: [
      {
        name: "All four chip meanings",
        render: () => (
          <TemplateList
            label="Business case template"
            items={[
              {
                number: 1,
                title: "Problem and Objectives",
                text: "Taken from the exercise and the findings.",
                chip: <Chip variant="green">From Earlier Phases</Chip>,
              },
              {
                number: 2,
                title: "Costs and Effort",
                text: "No figures are invented.",
                chip: <Chip variant="amber">Input Needed</Chip>,
              },
              {
                number: 3,
                title: "Recommendation",
                text: "A recommended option with the reasoning shown.",
                chip: <Chip variant="neutral">Pending Your Decision</Chip>,
              },
              {
                number: 4,
                title: "Approvals",
                text: "Named approvers and the date of each approval.",
                chip: <Chip variant="neutral">Not Started</Chip>,
              },
            ]}
          />
        ),
      },
    ],
  },
  {
    id: "roadmap-column",
    title: "RoadmapColumn",
    covers: ["RoadmapColumn"],
    description:
      "One column of the Deliver board: its title, what it means, and dashed cards that carry only what is recorded, each with an Illustrative chip. A column with no card says so.",
    states: [
      {
        name: "With cards",
        render: () => (
          <RoadmapColumn
            title="Now"
            sub="Fits the target as it is"
            cardChip="Illustrative"
            empty="Nothing here yet."
            cards={[
              {
                id: "REQ-001",
                title: "Synthetic requirement one (REQ-001)",
                text: "Standard Fit.",
              },
              {
                id: "REQ-002",
                title: "Synthetic requirement two (REQ-002)",
                text: "Standard Fit. Who decides?",
              },
            ]}
          />
        ),
      },
      {
        name: "Empty",
        render: () => (
          <RoadmapColumn
            title="No disposition recorded"
            sub="Not placed until a disposition is recorded"
            cardChip="Illustrative"
            empty="No requirement is waiting for a disposition."
            cards={[]}
          />
        ),
      },
    ],
  },
  {
    id: "grouped-table",
    title: "GroupedTable",
    covers: ["GroupedTable"],
    description:
      "A real table whose rows come in groups, each group with a band that names it (the Deliverables list, a band for each phase). A group with no row is left out; with no row at all the empty content shows.",
    states: [
      {
        name: "Two groups",
        render: () => (
          <GroupedTable
            caption="Synthetic groups"
            columns={COLUMNS}
            rowKey={(row) => row.id}
            empty={
              <EmptyState description="Nothing matches. Clear the search or the phase filter." />
            }
            groups={[
              {
                key: "a",
                title: "Frame",
                line: "Capability Map Creation",
                rows: [{ id: "1", name: "Synthetic map", status: "Baseline v0.1" }],
              },
              {
                key: "b",
                title: "Discover",
                line: "As-Is Assessment",
                rows: [
                  { id: "2", name: "Synthetic sources", status: "Recorded" },
                  { id: "3", name: "Synthetic steps", status: "Draft" },
                ],
              },
            ]}
          />
        ),
      },
      {
        name: "No row",
        render: () => (
          <GroupedTable
            caption="Synthetic groups"
            columns={COLUMNS}
            rowKey={(row) => row.id}
            empty={
              <EmptyState description="Nothing matches. Clear the search or the phase filter." />
            }
            groups={[{ key: "a", title: "Frame", rows: [] }]}
          />
        ),
      },
    ],
  },
];
