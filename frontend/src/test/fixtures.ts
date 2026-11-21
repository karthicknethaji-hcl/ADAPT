// Synthetic answers from the initiatives API, for tests. Nothing here is BASF text.
import type {
  HomeEntry,
  InitiativesResponse,
  ReferenceStatus,
  UnreadableEntry,
} from "../api/client";

export function homeEntry(overrides: Partial<HomeEntry> = {}): HomeEntry {
  return {
    id: "ini-00000002",
    name: "Synthetic discovery",
    industry: "Synthetic industry",
    badge: null,
    protected: false,
    updated_at: "2026-11-21T10:00:00.000Z",
    has_map: true,
    capabilities: 14,
    phases: ["done", "current", "todo", "todo", "todo"],
    open_items: 4,
    computed_open_items: null,
    deliverables: null,
    next: "Add documents",
    attention: null,
    load: null,
    ...overrides,
  };
}

/** The reference initiative as the API describes it: Frame supplied, Discover current. */
export function referenceEntry(overrides: Partial<HomeEntry> = {}): HomeEntry {
  return homeEntry({
    id: "ini-00000001",
    name: "SWIFT PTW",
    industry: "Manufacturing",
    badge: "reference",
    protected: true,
    capabilities: 118,
    phases: ["supplied", "current", "todo", "todo", "todo"],
    open_items: 49,
    next: "Confirm the baseline",
    attention: "Confirm the baseline",
    load: { state: "loaded", problems: [] },
    ...overrides,
  });
}

export function reference(overrides: Partial<ReferenceStatus> = {}): ReferenceStatus {
  return {
    state: "loaded",
    step: null,
    steps_done: 0,
    steps_total: 0,
    message: null,
    problems: [],
    ...overrides,
  };
}

export function response(
  initiatives: HomeEntry[],
  extra: { unreadable?: UnreadableEntry[]; reference?: Partial<ReferenceStatus> } = {},
): InitiativesResponse {
  return {
    initiatives,
    unreadable: extra.unreadable ?? [],
    reference: reference(extra.reference),
  };
}
