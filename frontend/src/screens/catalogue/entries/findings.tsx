// Catalogue entries for the parts of the findings tabs after the Process Map (M6a; spec 05 DIS-20 to
// DIS-35, DIS-44): RaciLetter, AccountableBar, RaciMatrix, OpenItemRow, QuestionCard, CoverageList,
// FilterBar, and the new look of RowButton. Synthetic content only: no BASF text and no recorded
// value. Each state is a small working demo; nothing is sent anywhere.
import { useState, type ReactNode } from "react";
import {
  AccountableBar,
  Chip,
  Cluster,
  CoverageList,
  FilterBar,
  FilterChips,
  OpenItemRow,
  QuestionCard,
  RaciLetter,
  RaciMatrix,
  RowButton,
  StepBadge,
  type CoverageListGroup,
  type MatrixRole,
  type MatrixRowSpec,
} from "../../../ui";
import type { CatalogueEntry } from "../types";
import styles from "./FindingsEntries.module.css";

const noop = () => undefined;

const ROLES: MatrixRole[] = [
  { id: "R-01", name: "Requester", tier: "Core" },
  { id: "R-02", name: "Issuer", tier: "Core" },
  { id: "R-03", name: "Control Room Operator", tier: "Supporting" },
  { id: "R-04", name: "Deputy Issuer", tier: null },
];

const LABELS = [
  "Describe the job and its location",
  "Identify hazards and controls",
  "Book the work slot",
  "Review the risk assessment",
  "Confirm the area is ready",
];
const FOOTS: (string | null)[] = ["S1, page 6", "S2, page 1", null, "S1, page 9", "S1, page 10"];

function rowSpecs(dimmedFrom: number): MatrixRowSpec[] {
  const badges: ReactNode[] = [
    <StepBadge key="a" badge={{ kind: "no-a" }} />,
    <StepBadge key="b" badge={{ kind: "joint-a" }} />,
    <StepBadge key="c" badge={{ kind: "no-role" }} />,
    <StepBadge key="d" badge={{ kind: "review" }} />,
    null,
  ];
  return LABELS.map((label, index) => ({
    id: `SY-0${index + 1}`,
    label,
    foot: FOOTS[index] ?? null,
    permit: index % 2 === 0 ? "CW" : "HW",
    badges: badges[index],
    dimmed: index >= dimmedFrom,
  }));
}

function Matrix({
  showPermit,
  dimmedFrom = 99,
  chosen = false,
}: {
  showPermit: boolean;
  dimmedFrom?: number;
  chosen?: boolean;
}) {
  const [cell, setCell] = useState<{ rowId: string; roleId: string } | null>(
    chosen ? { rowId: "SY-01", roleId: "R-01" } : null,
  );
  return (
    <div className={styles.matrix}>
      <RaciMatrix
        caption="Synthetic RACI matrix"
        roles={ROLES}
        rows={rowSpecs(dimmedFrom)}
        showPermit={showPermit}
        selectedRowId={cell?.rowId ?? null}
        selectedCell={cell}
        onSelectRow={(rowId) => setCell({ rowId, roleId: "" })}
        onSelectRole={noop}
        onSelectCell={(rowId, roleId) => setCell({ rowId, roleId })}
        cellContent={(rowId, roleId) =>
          rowId === "SY-01" && roleId === "R-01" ? (
            <>
              <RaciLetter letter="R" kind="stated" />
              <RaciLetter letter="A" kind="stated" />
            </>
          ) : rowId === "SY-02" && roleId === "R-02" ? (
            <RaciLetter letter="C" kind="inferred" />
          ) : rowId === "SY-04" && roleId === "R-03" ? (
            <RaciLetter letter="I" kind="added" />
          ) : null
        }
        cellLabel={(rowId, roleId) => `${roleId}, ${rowId}`}
      />
    </div>
  );
}

const GROUPS: CoverageListGroup[] = [
  {
    id: "1",
    number: "1",
    name: "Plan the work",
    evidenced: 1,
    total: 3,
    rows: [
      { id: "1.1", number: "1.1", name: "Define the job", units: 5, steps: 2, status: "Evidenced" },
      {
        id: "1.2",
        number: "1.2",
        name: "Prepare the site",
        units: 2,
        steps: 1,
        status: "Partly Evidenced",
      },
      {
        id: "1.3",
        number: "1.3",
        name: "Schedule the work",
        units: 0,
        steps: 0,
        status: "Not Evidenced",
      },
    ],
  },
  {
    id: "2",
    number: "2",
    name: "Approve and issue",
    evidenced: 0,
    total: 1,
    rows: [
      { id: "2.1", number: "2.1", name: "Assess the request", units: 3, steps: null, status: null },
    ],
  },
];

function Question({ priority, canRemove }: { priority: string | null; canRemove: boolean }) {
  const [text, setText] = useState("Who approves a change in scope before work continues?");
  return (
    <ol>
      <QuestionCard
        number={1}
        sourceLabel={canRemove ? "Added by you" : "Q-01"}
        sourceKind={canRemove ? "added" : "recorded"}
        priority={priority}
        text={text}
        isFirst
        isLast={false}
        canRemove={canRemove}
        onText={setText}
        onPriority={noop}
        onMove={noop}
        onRemove={noop}
        extra={canRemove ? undefined : <Chip variant="blue">Edited</Chip>}
      />
    </ol>
  );
}

function Filters({ on }: { on: boolean }) {
  const [type, setType] = useState(on ? "Precondition" : "all");
  return (
    <FilterBar
      selects={[
        {
          label: "Rule type",
          value: type,
          options: [
            { value: "all", label: "All Types" },
            { value: "Precondition", label: "Precondition" },
          ],
          onChange: setType,
        },
      ]}
      summary={type === "all" ? "23 of 23 rules" : "3 of 23 rules"}
      canClear={type !== "all"}
      onClear={() => setType("all")}
    />
  );
}

const LETTERS = ["R", "A", "C", "I"] as const;
const FROZEN = "Process Map baseline approved. Version 0.1 is frozen.";

export const FINDINGS_ENTRIES: CatalogueEntry[] = [
  {
    id: "raciletter",
    title: "RaciLetter",
    covers: ["RaciLetter"],
    description:
      "One RACI letter in a circle. Solid is stated in the source, dashed is inferred, ringed was added by you; the accessible name says which, so it is never colour alone. A rejected letter stays on screen, struck through.",
    states: [
      {
        name: "Stated, every letter",
        render: () => (
          <div className={styles.row}>
            {LETTERS.map((letter) => (
              <RaciLetter key={letter} letter={letter} kind="stated" />
            ))}
          </div>
        ),
      },
      {
        name: "Inferred, every letter",
        render: () => (
          <div className={styles.row}>
            {LETTERS.map((letter) => (
              <RaciLetter key={letter} letter={letter} kind="inferred" />
            ))}
          </div>
        ),
      },
      {
        name: "Added by you, every letter",
        render: () => (
          <div className={styles.row}>
            {LETTERS.map((letter) => (
              <RaciLetter key={letter} letter={letter} kind="added" />
            ))}
          </div>
        ),
      },
      {
        name: "Rejected",
        render: () => (
          <div className={styles.row}>
            <RaciLetter letter="A" kind="stated" rejected />
            <RaciLetter letter="C" kind="inferred" rejected />
          </div>
        ),
      },
    ],
  },
  {
    id: "accountablebar",
    title: "AccountableBar",
    covers: ["AccountableBar"],
    description:
      "The Accountable Role Coverage bar: rows with one Accountable role (teal), two (amber), none (grey, hatched) and rows that name no role (red, hatched). The counts are in the sentence, never a percentage.",
    states: [
      {
        name: "All four parts",
        render: () => (
          <AccountableBar
            numbers={{ one: 5, joint: 1, no_a: 9, no_role: 2 }}
            sentence="5 of 17 rows have one Accountable role, 1 has two, 9 have none, and 2 name no role."
          />
        ),
      },
      {
        name: "Every row has one Accountable role",
        render: () => (
          <AccountableBar
            numbers={{ one: 4, joint: 0, no_a: 0, no_role: 0 }}
            sentence="4 of 4 rows have one Accountable role, 0 have two, 0 have none, and 0 name no role."
          />
        ),
      },
    ],
  },
  {
    id: "racimatrix",
    title: "RaciMatrix",
    covers: ["RaciMatrix"],
    description:
      "The RACI matrix: steps as rows and roles as columns in a real grid, the header and the Step column fixed. A row, a role and a cell are each a button, and the grid has one tab stop that moves with the arrow keys (Home, End, Ctrl+Home, Ctrl+End, Page Up and Page Down too), so a keyboard user does not press Tab through every cell. An empty cell shows a plus when pointed at or focused. The permit type is a plain column, shown only when the rows have more than one.",
    states: [
      { name: "With the Permit Type column", render: () => <Matrix showPermit /> },
      { name: "Without the Permit Type column", render: () => <Matrix showPermit={false} /> },
      { name: "A cell chosen", render: () => <Matrix showPermit chosen /> },
      {
        name: "Needs Review filter on, rows that do not need it muted",
        render: () => <Matrix showPermit dimmedFrom={2} />,
      },
    ],
  },
  {
    id: "openitemrow",
    title: "OpenItemRow",
    covers: ["OpenItemRow"],
    description:
      "An open item: a tick box that turns it into a workshop question and a card with its id, a type chip and a priority chip. A priority nobody recorded reads Not recorded. Without a select handler the row only lists, with an action beside it.",
    states: [
      {
        name: "Difference, High, not ticked",
        render: () => (
          <OpenItemRow
            id="U-05"
            type="Difference"
            chip="High"
            title="Permit validity"
            included={false}
            onInclude={noop}
            onSelect={noop}
          />
        ),
      },
      {
        name: "Ticked and chosen",
        render: () => (
          <OpenItemRow
            id="U-07"
            type="Not Supplied"
            chip="Needed"
            title="Authorisation matrix"
            included
            selected
            onInclude={noop}
            onSelect={noop}
          />
        ),
      },
      {
        name: "Priority not recorded",
        render: () => (
          <OpenItemRow
            id="NE-1.3"
            type="Not Evidenced"
            chip={null}
            title="Schedule the work"
            included={false}
            onInclude={noop}
            onSelect={noop}
          />
        ),
      },
      {
        name: "Tick box off, with the reason",
        render: () => (
          <OpenItemRow
            id="U-04"
            type="Outside the Map"
            chip="Medium"
            title="Tell the control room before entry"
            included={false}
            locked={FROZEN}
            onInclude={noop}
            onSelect={noop}
          />
        ),
      },
      {
        name: "Listing only, with an action",
        render: () => (
          <OpenItemRow
            id="RG-001"
            type="Role Gap"
            chip={null}
            title="Steps with no Accountable role"
            included={false}
            onInclude={noop}
            action={<span>Open in Gaps and Questions</span>}
          />
        ),
      },
    ],
  },
  {
    id: "questioncard",
    title: "QuestionCard",
    covers: ["QuestionCard"],
    description:
      "A workshop question: its number, where it came from, a priority, move up, move down, remove, and its words in a box the person edits (saved when the box is left). A recorded question cannot be removed; the button says why. A priority the product does not offer, such as Blocking, is shown as it is.",
    states: [
      { name: "Added by you", render: () => <Question priority="Medium" canRemove /> },
      {
        name: "Recorded, Blocking, cannot be removed",
        render: () => <Question priority="Blocking" canRemove={false} />,
      },
      {
        name: "Priority not recorded",
        render: () => <Question priority={null} canRemove={false} />,
      },
      {
        name: "Every control off",
        render: () => (
          <ol>
            <QuestionCard
              number={2}
              sourceLabel="From U-05"
              sourceKind="from_item"
              priority="High"
              text="Is the permit valid for one shift or longer?"
              isFirst={false}
              isLast
              canRemove
              locked={FROZEN}
              onText={noop}
              onPriority={noop}
              onMove={noop}
              onRemove={noop}
            />
          </ol>
        ),
      },
    ],
  },
  {
    id: "coveragelist",
    title: "CoverageList",
    covers: ["CoverageList"],
    description:
      "The capability list of Map vs Evidence: each group a heading with how many of its capabilities are evidenced, each capability a button with its units and steps and a status chip made of words (solid green, amber, dashed neutral). A count nobody recorded reads Not recorded.",
    states: [
      {
        name: "Every status, a chosen row",
        render: () => <CoverageList groups={GROUPS} selectedId="1.2" onSelect={noop} />,
      },
      {
        name: "No selection",
        render: () => (
          <CoverageList groups={GROUPS.slice(0, 1)} selectedId={null} onSelect={noop} />
        ),
      },
    ],
  },
  {
    id: "filterbar",
    title: "FilterBar",
    covers: ["FilterBar"],
    description:
      "The row of filters above a long table: selects, an optional search box, Clear Filters when a filter is on, and how many rows are shown, announced when it changes.",
    states: [
      { name: "No filter on", render: () => <Filters on={false} /> },
      { name: "A filter on, with Clear Filters", render: () => <Filters on /> },
      {
        name: "With a search box",
        render: () => (
          <FilterBar
            search={{ label: "Search lines", value: "", onChange: noop }}
            selects={[]}
            summary="16 of 16 lines"
            canClear={false}
            onClear={noop}
          />
        ),
      },
      {
        name: "Embedded in a card header, on one line with the view switch and the search box (Rules and Conflicts)",
        render: () => (
          <Cluster gap="3">
            <FilterBar
              embedded
              selects={[
                {
                  label: "Rule type",
                  value: "all",
                  options: [{ value: "all", label: "All Types" }],
                  onChange: noop,
                },
                {
                  label: "Must-Have",
                  value: "all",
                  options: [{ value: "all", label: "All Must-Have values" }],
                  onChange: noop,
                },
              ]}
              canClear
              onClear={noop}
            />
          </Cluster>
        ),
      },
      {
        name: "With toggle chips, as the fit-gap draws it",
        render: () => (
          <FilterBar
            search={{ label: "Search lines", value: "", onChange: noop }}
            chips={
              <FilterChips
                label="Filter by disposition"
                options={[
                  { value: "a", label: "Standard Fit", count: 4, variant: "green" },
                  { value: "b", label: "Not Evidenced", count: 4, variant: "neutral" },
                ]}
                pressed={[]}
                onToggle={noop}
              />
            }
            selects={[]}
            summary="16 of 16 lines"
            canClear={false}
            onClear={noop}
          />
        ),
      },
    ],
  },
  {
    id: "rowbutton-lead",
    title: "RowButton with a lead",
    covers: ["RowButton"],
    description:
      "A full-width row with chips or an id above its title (the Role Conflicts list), and a chosen look.",
    states: [
      {
        name: "With a lead",
        render: () => (
          <RowButton
            title="Who signs the closure"
            description="Requester, Issuer"
            lead={
              <>
                <strong>A-01</strong>
                <Chip variant="amber">Conflict</Chip>
              </>
            }
            onClick={noop}
          />
        ),
      },
      {
        name: "Chosen",
        render: () => (
          <RowButton
            title="Who signs the closure"
            description="Requester, Issuer"
            selected
            onClick={noop}
          />
        ),
      },
    ],
  },
];
