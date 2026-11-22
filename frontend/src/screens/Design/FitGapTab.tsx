// The Fit-Gap tab (spec 06 DSV-11, DSV-17, DSV-20; the prototype's `06-fitgap`): one card with a header
// row (the search box, a toggle chip for each disposition with its count and the gap type select, kept
// on one line at the width of a 14 inch screen) over a table of the lines, with "16 of 16 lines" and
// Clear Filters on a line under the table. The counts are the backend's. Not Evidenced
// is counted apart and never shown as a gap or a fit (DSV-17); on a partial search it says so
// (DSV-20). A line that a verifier turned down says what the model proposed and why it was not kept.
import { useState } from "react";
import type { DesignLine, DesignState } from "../../api/design";
import {
  Chip,
  DataTable,
  EmptyState,
  FilterBar,
  FilterChips,
  LinkButton,
  NOT_RECORDED,
  Text,
  type Column,
  type FilterChipOption,
} from "../../ui";
import {
  ALL_GAP_TYPES,
  dispositionVariant,
  filtersOn,
  GAP_TYPES,
  linesShown,
  linesSummary,
  NO_DISPOSITION,
  NO_FILTERS,
  NO_REQUIREMENTS_TEXT,
  type LineFilters,
} from "./designModel";
import styles from "./Design.module.css";

interface FitGapTabProps {
  state: DesignState;
  selectedId: string | null;
  onSelect: (reqId: string) => void;
}

function chipOptions(state: DesignState): FilterChipOption[] {
  const { counts } = state;
  const options: FilterChipOption[] = [
    { value: "Standard Fit", label: "Standard Fit", count: counts.standard_fit, variant: "green" },
    { value: "Configurable", label: "Configurable", count: counts.configurable, variant: "green" },
    {
      value: "Local Process Change",
      label: "Local Process Change",
      count: counts.local_process_change,
      variant: "amber",
    },
    { value: "Unsupported", label: "Unsupported", count: counts.unsupported, variant: "red" },
    {
      value: "Not Evidenced",
      label: "Not Evidenced",
      count: counts.not_evidenced,
      variant: "neutral",
    },
  ];
  // A sixth chip only when some lines have no recorded disposition (DSV-16).
  if (counts.not_recorded > 0) {
    options.push({
      value: NO_DISPOSITION,
      label: "Not Recorded",
      count: counts.not_recorded,
      variant: "neutral",
    });
  }
  return options;
}

const COLUMNS: Column<DesignLine>[] = [
  {
    key: "fg",
    header: "Fit-Gap",
    rowHeader: true,
    fit: true,
    render: (line) => <strong className={styles.nowrap}>{line.fg_id}</strong>,
  },
  {
    key: "req",
    header: "Requirement",
    fit: true,
    render: (line) => (
      <Text as="span" small>
        <strong className={styles.nowrap}>{line.req_id}</strong>
      </Text>
    ),
  },
  {
    key: "description",
    header: "Description",
    render: (line) => (
      <span className={styles.stack}>
        <span>
          {line.description} {line.edited ? <Chip variant="purple">Edited</Chip> : null}
        </span>
        {line.rejected_reason ? (
          <Text as="span" small>
            The model proposed {line.proposed_disposition ?? NOT_RECORDED}; it was not kept:{" "}
            {line.rejected_reason}
          </Text>
        ) : null}
      </span>
    ),
  },
  {
    key: "disposition",
    header: "Disposition",
    fit: true,
    render: (line) =>
      line.disposition === null ? (
        NOT_RECORDED
      ) : (
        <span className={styles.stack}>
          <span>
            <Chip variant={dispositionVariant(line.disposition)}>{line.disposition}</Chip>
          </span>
          {line.disposition === "Not Evidenced" && line.search_partial ? (
            <Text as="span" small>
              Partial search
            </Text>
          ) : null}
        </span>
      ),
  },
  { key: "gap", header: "Gap Type", fit: true, render: (line) => line.gap_type ?? NOT_RECORDED },
  {
    key: "source",
    header: "Target Source",
    fit: true,
    render: (line) => (
      <Text as="span" small>
        {line.target_source ?? NOT_RECORDED}
      </Text>
    ),
  },
];

export function FitGapTab({ state, selectedId, onSelect }: FitGapTabProps) {
  const [filters, setFilters] = useState<LineFilters>(NO_FILTERS);
  const shown = linesShown(state.lines, filters);
  const toggle = (value: string) =>
    setFilters((current) => ({
      ...current,
      dispositions: current.dispositions.includes(value)
        ? current.dispositions.filter((word) => word !== value)
        : [...current.dispositions, value],
    }));
  return (
    <section className={styles.frame} aria-label="Fit-gap lines">
      <FilterBar
        compact
        search={{
          label: "Search lines",
          value: filters.query,
          onChange: (query) => setFilters((current) => ({ ...current, query })),
        }}
        chips={
          <FilterChips
            label="Filter by disposition"
            options={chipOptions(state)}
            pressed={filters.dispositions}
            onToggle={toggle}
            compact
          />
        }
        selects={[
          {
            label: "Filter by gap type",
            value: filters.gapType,
            options: [
              { value: ALL_GAP_TYPES, label: "All Gap Types" },
              ...GAP_TYPES.map((word) => ({ value: word, label: word })),
            ],
            onChange: (gapType) => setFilters((current) => ({ ...current, gapType })),
          },
        ]}
      />
      <div className={styles.body}>
        <DataTable
          bare
          caption="Fit-gap lines"
          columns={COLUMNS}
          rows={shown}
          rowKey={(line) => line.req_id}
          empty={
            state.lines.length === 0 ? (
              <EmptyState description={NO_REQUIREMENTS_TEXT} />
            ) : (
              <Text>No line matches the filters.</Text>
            )
          }
          onSelectRow={(line) => onSelect(line.req_id)}
          selectedKey={selectedId}
          selectLabel={(line) => `Select ${line.fg_id}`}
        />
      </div>
      <div className={styles.lineCount}>
        <span role="status">{linesSummary(shown.length, state.lines.length)}</span>
        {filtersOn(filters) ? (
          <LinkButton onClick={() => setFilters(NO_FILTERS)}>Clear Filters</LinkButton>
        ) : null}
      </div>
    </section>
  );
}
