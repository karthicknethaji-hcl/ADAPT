// Search, the phase filter, the sort and the Cards or List switch (HOM-05), as one row, like the
// prototype's. The search box says what it is as its placeholder and the selects show their value;
// each still has a real label for a screen reader (FND-17), kept out of sight. The view switch
// announces which view is on (HOM-14).
import type { Ref } from "react";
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
  /** So the screen can put the cursor in the search box, for example after Clear. */
  searchRef?: Ref<HTMLInputElement>;
}

export function HomeFilters({ query, view, onQuery, onView, searchRef }: HomeFiltersProps) {
  return (
    <Cluster gap="3" align="center" justify="between" role="group" aria-label="Find an initiative">
      <Cluster gap="3" align="center">
        <Field label="Search initiatives" labelHidden>
          {(control) => (
            <TextInput
              {...control}
              ref={searchRef}
              type="search"
              width="search"
              placeholder="Search initiatives"
              value={query.search}
              onChange={(event) => onQuery({ ...query, search: event.target.value })}
            />
          )}
        </Field>
        <Field label="Phase" labelHidden>
          {(control) => (
            <Select
              {...control}
              options={PHASE_FILTER_OPTIONS}
              value={query.phase}
              onChange={(event) => onQuery({ ...query, phase: event.target.value as PhaseFilter })}
            />
          )}
        </Field>
        <Field label="Sort by" labelHidden>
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
