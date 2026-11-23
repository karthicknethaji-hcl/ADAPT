// The findings tabs after the Process Map (spec 05 DIS-17, DIS-20 to DIS-35; M6a): Roles and RACI, Map
// vs Evidence, and Gaps and Questions. Typed and guarded like the rest of the client. A value the
// backend did not record is null and nothing here turns it into 0 or an example. Everything these
// calls return is computed or stored by the backend; the screens work out nothing of their own.
import { ApiError, isRecord, request, understood } from "./client";
import { isRun, type RunView } from "./frame";

export type ReviewState = "not_reviewed" | "accepted" | "edited" | "rejected";
export type LetterKind = "stated" | "inferred" | "added";
export type Letter = "R" | "A" | "C" | "I";
export type RowFlag = "No A" | "Joint A" | "No Role";
export type StatusKind = "framed_found" | "framed_not_found" | "documents";
export type CoverageStatus = "Evidenced" | "Partly Evidenced" | "Not Evidenced";
export type OpenItemType =
  | "Outside the Map"
  | "Not Supplied"
  | "Not Evidenced"
  | "Role Gap"
  | "Role Conflict"
  | "Not Read"
  | "Difference";
export type Priority = "High" | "Medium" | "Low";

export interface LetterOut {
  unit_id: string;
  letter: Letter;
  meaning: string;
  kind: LetterKind;
  basis: string;
  confidence: string;
  review: ReviewState;
  quote: string | null;
  source_id: string;
  location: string;
  verb: string | null;
  note: string | null;
  rejected: boolean;
}

export interface CellOut {
  row_id: string;
  role_id: string;
  letters: LetterOut[];
  review: ReviewState;
  review_label: string;
  needs_review: boolean;
  comments: string[];
  original: string | null;
  edit_reason: string | null;
  can_accept: boolean;
  can_reject: boolean;
  can_reset: boolean;
}

export interface RowOut {
  id: string;
  step_id: string | null;
  variant: string | null;
  label: string;
  foot: string | null;
  kind: "step" | "control_path";
  flags: RowFlag[];
  needs_review: boolean;
  reviewed_by_you: boolean;
  cells: CellOut[];
}

export interface RoleCounts {
  r: number;
  a: number;
  c: number;
  i: number;
}

export interface RoleOut {
  id: string;
  name: string;
  tier: string | null;
  counts: RoleCounts;
  responsibilities: number;
  rules: number;
  status: string;
  status_kind: StatusKind;
  /** The person's review of the role: not the status above (BRV-10). */
  review: ReviewState;
  review_label: string;
  can_review: boolean;
  can_reset_review: boolean;
}

/** What a bulk review did, or with `dry_run` would do. The counts are read from the stored data
 * on the server; `unit_ids` are what Undo puts back. */
export interface BulkReviewResult {
  action: "accept" | "reset";
  dry_run: boolean;
  changed: number;
  unit_ids: string[];
  skipped_low: number;
  skipped_pending: number;
  skipped_other: number;
  already: number;
  rows_left_flagged: number | null;
}

export interface CoverageNumbers {
  total: number;
  one: number;
  joint: number;
  no_a: number;
  no_role: number;
  sentence: string;
}

export interface RuleOut {
  id: string;
  rule_type: string;
  statement: string;
  roles: string[];
  variants: string[];
  source_id: string;
  location: string;
  foot: string | null;
  verify_externally: boolean;
  must_have: string | null;
  must_have_status: string | null;
  criteria: string[] | null;
  trigger_words: string[] | null;
  basis: string;
  requirement_id: string | null;
  review: ReviewState;
  review_label: string;
  can_review: boolean;
  can_reset_review: boolean;
}

export interface ConflictOut {
  id: string;
  topic: string;
  roles: string[];
  variants: string[];
  says: string[];
  interpretation: string | null;
  source_id: string;
  location: string;
  item_id: string | null;
  in_questions: boolean;
}

export interface RoleQuestionOut {
  item_id: string;
  type: OpenItemType;
  priority: string | null;
  title: string;
  in_questions: boolean;
}

export interface RolesState {
  extracted: boolean;
  reference: boolean;
  cannot_extract_reason: string | null;
  roles: RoleOut[];
  rows: RowOut[];
  variants: string[];
  coverage: CoverageNumbers | null;
  needs_review: number | null;
  rules: RuleOut[];
  conflicts: ConflictOut[];
  conflicts_note: string | null;
  role_questions: RoleQuestionOut[];
  rule_types: string[];
}

/** Whether roles, rules and RACI can be extracted now, and the latest extraction run (M6b). */
export interface ExtractState {
  reference: boolean;
  can_extract: boolean;
  /** The exact reason Extract is not offered, in the backend's words. */
  cannot_extract_reason: string | null;
  can_retry: boolean;
  extracted: boolean;
  /** Which stages finished: "roles", "rules", "raci". */
  completed: string[];
  run: RunView | null;
}

export interface EvidenceLine {
  text: string;
  foot: string | null;
}

export interface RoleDetails {
  id: string;
  name: string;
  tier: string | null;
  status: string;
  status_kind: StatusKind;
  status_note: string;
  counts: RoleCounts;
  involvement: { row_id: string; step_id: string | null; label: string; letters: string }[];
  responsibilities: EvidenceLine[];
  authority: EvidenceLine[];
  rules: string[];
  question: string | null;
}

export interface CoverageRow {
  id: string;
  number: string;
  name: string;
  level: 2 | 3;
  /** null before the evidence units are placed on the map: Not recorded. */
  units: number | null;
  steps: number | null;
  status: CoverageStatus | null;
  group_id: string | null;
}

export interface CoverageGroup {
  id: string;
  number: string;
  name: string;
  evidenced: number | null;
  total: number;
  rows: CoverageRow[];
}

export interface OutsideStep {
  id: string;
  label: string;
}

export interface CoverageState {
  has_map: boolean;
  /** false until the evidence units are placed on the map: no status, no count. */
  computed: boolean;
  reference: boolean;
  groups: CoverageGroup[];
  outside: OutsideStep[] | null;
  note: string;
}

export interface CoverageUnit {
  id: string;
  source_id: string;
  location: string;
  quote: string;
  mode: string | null;
  awaiting_check: boolean;
}

export interface CoverageDetails {
  id: string;
  path: string;
  status: CoverageStatus | null;
  text: string;
  units: CoverageUnit[];
  placed_on_l4: string[];
  steps: OutsideStep[] | null;
}

export interface OpenItemRow {
  id: string;
  type: OpenItemType;
  chip: string | null;
  title: string;
  in_questions: boolean;
  question_id: string | null;
}

export interface OpenItemDetails {
  id: string;
  type: OpenItemType;
  chip: string | null;
  says: string[];
  question: string | null;
  cited: string[];
}

export interface QuestionRow {
  id: string;
  number: number;
  text: string;
  source_label: string;
  source_kind: "recorded" | "from_item" | "added";
  priority: string | null;
  can_remove: boolean;
  item_id: string | null;
  edited: boolean;
}

export interface GapsState {
  reference: boolean;
  items: OpenItemRow[];
  types: OpenItemType[];
  questions: QuestionRow[];
  high_count: number;
  notes: string[];
}

export interface RequirementOut {
  id: string;
  rule_id: string;
  statement: string;
  source_id: string;
  location: string;
  must_have: string;
  disposition: string;
}

// --- guards ---------------------------------------------------------------------------------

type Guard<T> = (value: unknown) => value is T;
const str: Guard<string> = (v): v is string => typeof v === "string";
const num: Guard<number> = (v): v is number => typeof v === "number" && Number.isFinite(v);
const bool: Guard<boolean> = (v): v is boolean => typeof v === "boolean";
const orNull =
  <T>(guard: Guard<T>): Guard<T | null> =>
  (v): v is T | null =>
    v === null || guard(v);
const listOf =
  <T>(guard: Guard<T>): Guard<T[]> =>
  (v): v is T[] =>
    Array.isArray(v) && v.every(guard);
const oneOf =
  <T extends string>(...words: T[]): Guard<T> =>
  (v): v is T =>
    typeof v === "string" && (words as string[]).includes(v);
const shape =
  <T>(spec: { [K in keyof T]-?: (value: unknown) => boolean }): Guard<T> =>
  (v): v is T =>
    isRecord(v) && Object.entries(spec).every(([key, check]) => (check as Guard<unknown>)(v[key]));

const review = oneOf<ReviewState>("not_reviewed", "accepted", "edited", "rejected");
const itemType = oneOf<OpenItemType>(
  "Outside the Map",
  "Not Supplied",
  "Not Evidenced",
  "Role Gap",
  "Role Conflict",
  "Not Read",
  "Difference",
);
const statusKind = oneOf<StatusKind>("framed_found", "framed_not_found", "documents");
const coverageStatus = oneOf<CoverageStatus>("Evidenced", "Partly Evidenced", "Not Evidenced");
const counts = shape<RoleCounts>({ r: num, a: num, c: num, i: num });

const isLetter = shape<LetterOut>({
  unit_id: str,
  letter: oneOf<Letter>("R", "A", "C", "I"),
  meaning: str,
  kind: oneOf<LetterKind>("stated", "inferred", "added"),
  basis: str,
  confidence: str,
  review,
  quote: orNull(str),
  source_id: str,
  location: str,
  verb: orNull(str),
  note: orNull(str),
  rejected: bool,
});
const isCell = shape<CellOut>({
  row_id: str,
  role_id: str,
  letters: listOf(isLetter),
  review,
  review_label: str,
  needs_review: bool,
  comments: listOf(str),
  original: orNull(str),
  edit_reason: orNull(str),
  can_accept: bool,
  can_reject: bool,
  can_reset: bool,
});
const isRow = shape<RowOut>({
  id: str,
  step_id: orNull(str),
  variant: orNull(str),
  label: str,
  foot: orNull(str),
  kind: oneOf("step", "control_path"),
  flags: listOf(oneOf<RowFlag>("No A", "Joint A", "No Role")),
  needs_review: bool,
  reviewed_by_you: bool,
  cells: listOf(isCell),
});
const isRole = shape<RoleOut>({
  id: str,
  name: str,
  tier: orNull(str),
  counts,
  responsibilities: num,
  rules: num,
  status: str,
  status_kind: statusKind,
  review,
  review_label: str,
  can_review: bool,
  can_reset_review: bool,
});
const isCoverageNumbers = shape<CoverageNumbers>({
  total: num,
  one: num,
  joint: num,
  no_a: num,
  no_role: num,
  sentence: str,
});
const isRule = shape<RuleOut>({
  id: str,
  rule_type: str,
  statement: str,
  roles: listOf(str),
  variants: listOf(str),
  source_id: str,
  location: str,
  foot: orNull(str),
  verify_externally: bool,
  must_have: orNull(str),
  must_have_status: orNull(str),
  criteria: orNull(listOf(str)),
  trigger_words: orNull(listOf(str)),
  basis: str,
  requirement_id: orNull(str),
  review,
  review_label: str,
  can_review: bool,
  can_reset_review: bool,
});
const isConflict = shape<ConflictOut>({
  id: str,
  topic: str,
  roles: listOf(str),
  variants: listOf(str),
  says: listOf(str),
  interpretation: orNull(str),
  source_id: str,
  location: str,
  item_id: orNull(str),
  in_questions: bool,
});
const isRoleQuestion = shape<RoleQuestionOut>({
  item_id: str,
  type: itemType,
  priority: orNull(str),
  title: str,
  in_questions: bool,
});
const isRolesState = shape<RolesState>({
  extracted: bool,
  reference: bool,
  cannot_extract_reason: orNull(str),
  roles: listOf(isRole),
  rows: listOf(isRow),
  variants: listOf(str),
  coverage: orNull(isCoverageNumbers),
  needs_review: orNull(num),
  rules: listOf(isRule),
  conflicts: listOf(isConflict),
  conflicts_note: orNull(str),
  role_questions: listOf(isRoleQuestion),
  rule_types: listOf(str),
});
const isExtractState = shape<ExtractState>({
  reference: bool,
  can_extract: bool,
  cannot_extract_reason: orNull(str),
  can_retry: bool,
  extracted: bool,
  completed: listOf(str),
  run: orNull(isRun),
});
const evidenceLine = shape<EvidenceLine>({ text: str, foot: orNull(str) });
const isRoleDetails = shape<RoleDetails>({
  id: str,
  name: str,
  tier: orNull(str),
  status: str,
  status_kind: statusKind,
  status_note: str,
  counts,
  involvement: listOf(
    shape<RoleDetails["involvement"][number]>({
      row_id: str,
      step_id: orNull(str),
      label: str,
      letters: str,
    }),
  ),
  responsibilities: listOf(evidenceLine),
  authority: listOf(evidenceLine),
  rules: listOf(str),
  question: orNull(str),
});
const outsideStep = shape<OutsideStep>({ id: str, label: str });
const isCoverageRow = shape<CoverageRow>({
  id: str,
  number: str,
  name: str,
  level: oneOf<"2" | "3">("2", "3") as unknown as Guard<2 | 3>,
  units: orNull(num),
  steps: orNull(num),
  status: orNull(coverageStatus),
  group_id: orNull(str),
});
// level arrives as a JSON number; the guard above names the two words, so it is checked here.
const isCoverageRowChecked: Guard<CoverageRow> = (v): v is CoverageRow =>
  isRecord(v) &&
  (v.level === 2 || v.level === 3) &&
  isCoverageRow({ ...v, level: String(v.level) } as unknown);
const isCoverageState = shape<CoverageState>({
  has_map: bool,
  computed: bool,
  reference: bool,
  groups: listOf(
    shape<CoverageGroup>({
      id: str,
      number: str,
      name: str,
      evidenced: orNull(num),
      total: num,
      rows: listOf(isCoverageRowChecked),
    }),
  ),
  outside: orNull(listOf(outsideStep)),
  note: str,
});
const isCoverageDetails = shape<CoverageDetails>({
  id: str,
  path: str,
  status: orNull(coverageStatus),
  text: str,
  units: listOf(
    shape<CoverageUnit>({
      id: str,
      source_id: str,
      location: str,
      quote: str,
      mode: orNull(str),
      awaiting_check: bool,
    }),
  ),
  placed_on_l4: listOf(str),
  steps: orNull(listOf(outsideStep)),
});
const isOpenItemRow = shape<OpenItemRow>({
  id: str,
  type: itemType,
  chip: orNull(str),
  title: str,
  in_questions: bool,
  question_id: orNull(str),
});
const isQuestion = shape<QuestionRow>({
  id: str,
  number: num,
  text: str,
  source_label: str,
  source_kind: oneOf("recorded", "from_item", "added"),
  priority: orNull(str),
  can_remove: bool,
  item_id: orNull(str),
  edited: bool,
});
const isGapsState = shape<GapsState>({
  reference: bool,
  items: listOf(isOpenItemRow),
  types: listOf(itemType),
  questions: listOf(isQuestion),
  high_count: num,
  notes: listOf(str),
});
const isItemDetails = shape<OpenItemDetails>({
  id: str,
  type: itemType,
  chip: orNull(str),
  says: listOf(str),
  question: orNull(str),
  cited: listOf(str),
});
const isRequirement = shape<RequirementOut>({
  id: str,
  rule_id: str,
  statement: str,
  source_id: str,
  location: str,
  must_have: str,
  disposition: str,
});
const isBulkReview = shape<BulkReviewResult>({
  action: (v): v is "accept" | "reset" => v === "accept" || v === "reset",
  dry_run: bool,
  changed: num,
  unit_ids: listOf(str),
  skipped_low: num,
  skipped_pending: num,
  skipped_other: num,
  already: num,
  rows_left_flagged: orNull(num),
});
const isBulkSend = shape<{ sent: RequirementOut[]; already: string[] }>({
  sent: listOf(isRequirement),
  already: listOf(str),
});
const isHigh = shape<{ added: number; already: number }>({ added: num, already: num });

// --- calls ----------------------------------------------------------------------------------

const base = (id: string): string => `/initiatives/${encodeURIComponent(id)}/discover`;
const part = encodeURIComponent;

export async function getExtract(id: string, signal?: AbortSignal): Promise<ExtractState> {
  return understood(await request("GET", `${base(id)}/extract`, { signal }), isExtractState);
}

/** Start the extraction of roles, rules and RACI (M6b). The panel reads the state again. */
export async function startExtract(id: string): Promise<void> {
  await request("POST", `${base(id)}/extract`);
}

/** Run again only the stages that did not finish. The panel reads the state again. */
export async function retryExtract(id: string): Promise<void> {
  await request("POST", `${base(id)}/extract/retry`);
}

export async function getRoles(id: string, signal?: AbortSignal): Promise<RolesState> {
  return understood(await request("GET", `${base(id)}/roles`, { signal }), isRolesState);
}

export async function getRoleDetails(
  id: string,
  roleId: string,
  signal?: AbortSignal,
): Promise<RoleDetails> {
  return understood(
    await request("GET", `${base(id)}/roles/${part(roleId)}`, { signal }),
    isRoleDetails,
  );
}

const cellPath = (id: string, row: string, role: string): string =>
  `${base(id)}/raci/${part(row)}/${part(role)}`;

export async function reviewCell(
  id: string,
  row: string,
  role: string,
  action: "accept" | "reject" | "reset",
  note?: string,
): Promise<CellOut> {
  return understood(
    await request("POST", `${cellPath(id, row, role)}/review`, { body: { action, note } }),
    isCell,
  );
}

export async function editCell(
  id: string,
  row: string,
  role: string,
  letters: Letter[],
  reason: string,
): Promise<CellOut> {
  return understood(
    await request("PATCH", cellPath(id, row, role), { body: { letters, reason } }),
    isCell,
  );
}

export async function commentOnCell(
  id: string,
  row: string,
  role: string,
  text: string,
): Promise<CellOut> {
  return understood(
    await request("POST", `${cellPath(id, row, role)}/comments`, { body: { text } }),
    isCell,
  );
}

export async function setRowReviewed(id: string, row: string, reviewed: boolean): Promise<void> {
  understood(
    await request("POST", `${base(id)}/raci/${part(row)}/reviewed`, { body: { reviewed } }),
    shape<{ reviewed: boolean }>({ reviewed: bool }),
  );
}

/** Accept the letters of the rows shown (BRV-01). With `dryRun` nothing is written. */
export async function acceptShown(
  id: string,
  rowIds: string[],
  statedOnly: boolean,
  dryRun: boolean,
): Promise<BulkReviewResult> {
  return understood(
    await request("POST", `${base(id)}/raci/review-shown`, {
      body: { action: "accept", row_ids: rowIds, stated_only: statedOnly, dry_run: dryRun },
    }),
    isBulkReview,
  );
}

/** Put back the letters an earlier accept made: the Undo of Accept All Shown (BRV-05). */
export async function undoAcceptShown(id: string, unitIds: string[]): Promise<BulkReviewResult> {
  return understood(
    await request("POST", `${base(id)}/raci/review-shown`, {
      body: { action: "reset", unit_ids: unitIds, dry_run: false },
    }),
    isBulkReview,
  );
}

/** Mark roles or rules reviewed, or take the mark back (BRV-12, BRV-15). */
export async function reviewMany(
  id: string,
  kind: "roles" | "rules",
  action: "accept" | "reset",
  ids: string[],
  dryRun: boolean,
): Promise<BulkReviewResult> {
  return understood(
    await request("POST", `${base(id)}/${kind}/review`, {
      body: { action, ids, dry_run: dryRun },
    }),
    isBulkReview,
  );
}

export async function sendRuleToRequirements(id: string, rule: string): Promise<RequirementOut> {
  return understood(
    await request("POST", `${base(id)}/rules/${part(rule)}/requirement`),
    isRequirement,
  );
}

/** Send many rules to Requirements in one go. A rule sent before is listed in `already` and left as
 * it was; an unknown rule refuses the whole request. */
export async function sendRulesToRequirements(
  id: string,
  rules: string[],
): Promise<{ sent: RequirementOut[]; already: string[] }> {
  return understood(
    await request("POST", `${base(id)}/rules/send-to-requirements`, { body: { rule_ids: rules } }),
    isBulkSend,
  );
}

export async function getCoverage(id: string, signal?: AbortSignal): Promise<CoverageState> {
  return understood(await request("GET", `${base(id)}/coverage`, { signal }), isCoverageState);
}

export async function getCoverageDetails(
  id: string,
  nodeId: string,
  signal?: AbortSignal,
): Promise<CoverageDetails> {
  return understood(
    await request("GET", `${base(id)}/coverage/${part(nodeId)}`, { signal }),
    isCoverageDetails,
  );
}

export async function getGaps(id: string, signal?: AbortSignal): Promise<GapsState> {
  return understood(await request("GET", `${base(id)}/gaps`, { signal }), isGapsState);
}

export async function getItemDetails(
  id: string,
  itemId: string,
  signal?: AbortSignal,
): Promise<OpenItemDetails> {
  return understood(
    await request("GET", `${base(id)}/gaps/items/${part(itemId)}`, { signal }),
    isItemDetails,
  );
}

export async function setItemQuestion(
  id: string,
  itemId: string,
  included: boolean,
): Promise<GapsState> {
  return understood(
    await request("POST", `${base(id)}/gaps/items/${part(itemId)}/question`, {
      body: { included },
    }),
    isGapsState,
  );
}

export async function addHighPriority(id: string): Promise<{ added: number; already: number }> {
  return understood(await request("POST", `${base(id)}/gaps/high-priority`), isHigh);
}

export async function addQuestion(
  id: string,
  text: string,
  priority?: Priority,
): Promise<GapsState> {
  return understood(
    await request("POST", `${base(id)}/gaps/questions`, {
      body: priority === undefined ? { text } : { text, priority },
    }),
    isGapsState,
  );
}

export async function editQuestion(
  id: string,
  questionId: string,
  change: { text?: string; priority?: Priority },
): Promise<QuestionRow> {
  return understood(
    await request("PATCH", `${base(id)}/gaps/questions/${part(questionId)}`, { body: change }),
    isQuestion,
  );
}

export async function moveQuestion(
  id: string,
  questionId: string,
  direction: "up" | "down",
): Promise<GapsState> {
  return understood(
    await request("POST", `${base(id)}/gaps/questions/${part(questionId)}/move`, {
      body: { direction },
    }),
    isGapsState,
  );
}

export async function removeQuestion(id: string, questionId: string): Promise<GapsState> {
  return understood(
    await request("DELETE", `${base(id)}/gaps/questions/${part(questionId)}`),
    isGapsState,
  );
}

export { ApiError };
