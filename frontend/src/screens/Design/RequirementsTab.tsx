// The Requirements tab (spec 06 DSV-12, DSV-16, DSV-21; the prototype's `06-requirements`): one card
// with a header row (the search box, the Must-Have select, Clear Filters and the two counts, apart)
// over a table of the requirements: Today is the rule's exact words, Needed is the same obligation in
// neutral words, both "Not recorded" when the backend has none. Must-have is proposed until the client
// defines it, and the line under the table says so.
import { useState } from "react";
import type { DesignLine, DesignState } from "../../api/design";
import { Chip, DataTable, EmptyState, FilterBar, NOT_RECORDED, Text, type Column } from "../../ui";
import {
  ALL_REQUIREMENTS,
  MUST_HAVE_NOTE,
  NO_REQUIREMENT_FILTERS,
  NO_REQUIREMENTS_TEXT,
  requirementFiltersOn,
  requirementsShown,
  requirementsSummary,
  type RequirementFilters,
} from "./designModel";
import styles from "./Design.module.css";

interface RequirementsTabProps {
  state: DesignState;
  selectedId: string | null;
  onSelect: (reqId: string) => void;
}

const COLUMNS: Column<DesignLine>[] = [
  {
    key: "req",
    header: "Requirement",
    rowHeader: true,
    fit: true,
    render: (line) => <strong className={styles.nowrap}>{line.req_id}</strong>,
  },
  {
    key: "description",
    header: "Description",
    render: (line) => (
      <span>
        {line.description} {line.edited ? <Chip variant="purple">Edited</Chip> : null}
      </span>
    ),
  },
  {
    key: "today",
    header: "Today (As-Is)",
    render: (line) => (
      <Text as="span" small>
        {line.today ?? NOT_RECORDED}
      </Text>
    ),
  },
  {
    key: "needed",
    header: "Needed (Target)",
    render: (line) => (
      <Text as="span" small>
        {line.needed ?? NOT_RECORDED}
      </Text>
    ),
  },
  {
    key: "must",
    header: "Must-Have",
    fit: true,
    render: (line) => <span className={styles.nowrap}>{line.must_have_word}</span>,
  },
  {
    key: "fg",
    header: "Fit-Gap",
    fit: true,
    render: (line) => (
      <Text as="span" small>
        {line.fg_id}
      </Text>
    ),
  },
];

export function RequirementsTab({ state, selectedId, onSelect }: RequirementsTabProps) {
  const [filters, setFilters] = useState<RequirementFilters>(NO_REQUIREMENT_FILTERS);
  const shown = requirementsShown(state.lines, filters);
  return (
    <section className={styles.frame} aria-label="Requirements">
      <FilterBar
        search={{
          label: "Search requirements",
          value: filters.query,
          onChange: (query) => setFilters((current) => ({ ...current, query })),
        }}
        selects={[
          {
            label: "Filter by Must-Have",
            value: filters.mustHave,
            options: [
              { value: ALL_REQUIREMENTS, label: "All Requirements" },
              { value: "yes", label: "Must-Have" },
              { value: "no", label: "Not Must-Have" },
            ],
            onChange: (mustHave) => setFilters((current) => ({ ...current, mustHave })),
          },
        ]}
        summary={requirementsSummary(
          shown.length,
          state.counts.requirements,
          state.counts.with_disposition,
        )}
        canClear={requirementFiltersOn(filters)}
        onClear={() => setFilters(NO_REQUIREMENT_FILTERS)}
      />
      <div className={styles.body}>
        <DataTable
          bare
          caption="Requirements"
          columns={COLUMNS}
          rows={shown}
          rowKey={(line) => line.req_id}
          empty={
            state.lines.length === 0 ? (
              <EmptyState description={NO_REQUIREMENTS_TEXT} />
            ) : (
              <Text>No requirement matches the filters.</Text>
            )
          }
          onSelectRow={(line) => onSelect(line.req_id)}
          selectedKey={selectedId}
          selectLabel={(line) => `Select ${line.req_id}`}
        />
        <div className={styles.note}>
          <Text small>{MUST_HAVE_NOTE}</Text>
        </div>
      </div>
    </section>
  );
}
