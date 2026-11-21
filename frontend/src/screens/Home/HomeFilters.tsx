// Search, the phase filter, the sort and the Cards or List switch (HOM-05). Every control has a
// visible label, and the view switch announces which view is on (HOM-14).
import { Cluster, Field, SegmentedControl, Select, TextInput } from "../../ui";
import {
  PHASE_FILTER_OPTIONS,
  SORT_OPTIONS,
  type PhaseFilter,
  type Query,
  type SortKey,
  type ViewKey,
} from "./homeModel";

interface HomeFiltersProps {
  query: Query;
  view: ViewKey;
  onQuery: (query: Query) => void;
  onView: (view: ViewKey) => void;
}

export function HomeFilters({ query, view, onQuery, onView }: HomeFiltersProps) {
  return (
    <Cluster gap="3" align="end" justify="between" role="group" aria-label="Find an initiative">
      <Cluster gap="3" align="end">
        <Field label="Search initiatives">
          {(control) => (
            <TextInput
              {...control}
              type="search"
              value={query.search}
              onChange={(event) => onQuery({ ...query, search: event.target.value })}
            />
          )}
        </Field>
        <Field label="Phase">
          {(control) => (
            <Select
              {...control}
              options={PHASE_FILTER_OPTIONS}
              value={query.phase}
              onChange={(event) => onQuery({ ...query, phase: event.target.value as PhaseFilter })}
            />
          )}
        </Field>
        <Field label="Sort by">
          {(control) => (
            <Select
              {...control}
              options={SORT_OPTIONS}
              value={query.sort}
              onChange={(event) => onQuery({ ...query, sort: event.target.value as SortKey })}
            />
          )}
        </Field>
      </Cluster>
      <SegmentedControl<ViewKey>
        label="View"
        options={[
          { value: "cards", label: "Cards" },
          { value: "list", label: "List" },
        ]}
        value={view}
        onChange={onView}
      />
    </Cluster>
  );
}
