// What the Roles and RACI tab works out for the screen: which rows the search and the filters show,
// the order Review Next walks, the words of a cell and of a flag. Nothing here computes a count or a
// flag: those are the backend's (spec 02 4.2, "computed, not asked"). Pure, so it is tested alone.
import type { CellOut, RoleOut, RowFlag, RowOut, RuleOut } from "../../../api/discoverFindings";
import { letterWords } from "../../../ui";

export type RolesView = "matrix" | "roles" | "rules";

export const ROLES_VIEWS = [
  { value: "matrix", label: "Matrix" },
  { value: "roles", label: "Roles" },
  { value: "rules", label: "Rules and Conflicts" },
] as const satisfies readonly { value: RolesView; label: string }[];

export const ALL_TYPES = "all";
export const ALL_MUST_HAVE = "all";

const matches = (text: string, query: string): boolean =>
  query.trim() === "" || text.toLowerCase().includes(query.trim().toLowerCase());

export function rowsShown(rows: readonly RowOut[], query: string): RowOut[] {
  return rows.filter((row) =>
    matches(`${row.id} ${row.label} ${row.variant ?? ""} ${row.step_id ?? ""}`, query),
  );
}

export function rolesShown(roles: readonly RoleOut[], query: string): RoleOut[] {
  return roles.filter((role) => matches(`${role.id} ${role.name}`, query));
}

export interface RuleFilters {
  type: string;
  mustHave: string;
}

export function rulesShown(
  rules: readonly RuleOut[],
  query: string,
  filters: RuleFilters,
): RuleOut[] {
  return rules.filter(
    (rule) =>
      (filters.type === ALL_TYPES || rule.rule_type === filters.type) &&
      (filters.mustHave === ALL_MUST_HAVE ||
        (rule.must_have ?? "Not recorded") === filters.mustHave) &&
      matches(`${rule.id} ${rule.rule_type} ${rule.statement}`, query),
  );
}

/** The rows Review Next walks, in the order they are listed: those that need review. */
export function reviewOrder(rows: readonly RowOut[]): string[] {
  return rows.filter((row) => row.needs_review).map((row) => row.id);
}

/** The row after the chosen one in the review order, wrapping round; the first when none is chosen. */
export function nextRow(order: readonly string[], chosen: string | null): string | null {
  if (order.length === 0) return null;
  const at = chosen === null ? -1 : order.indexOf(chosen);
  return order[(at + 1) % order.length] ?? null;
}

export function hasMoreThanOnePermitType(rows: readonly RowOut[]): boolean {
  return new Set(rows.map((row) => row.variant ?? "")).size > 1;
}

export function findCell(rows: readonly RowOut[], rowId: string, roleId: string): CellOut | null {
  const row = rows.find((candidate) => candidate.id === rowId);
  return row?.cells.find((cell) => cell.role_id === roleId) ?? null;
}

/** The name of a matrix cell for a screen reader: "Issuer, ST-05: R, Responsible, stated". */
export function cellWords(
  roleName: string,
  rowId: string,
  cell: CellOut | null,
  statedOnly: boolean,
): string {
  const letters = (cell?.letters ?? []).filter((item) => !(statedOnly && item.kind === "inferred"));
  const said =
    letters.length === 0
      ? "no assignment"
      : letters.map((item) => letterWords(item.letter, item.kind, item.rejected)).join("; ");
  return `${roleName}, ${rowId}: ${said}`;
}

export const FLAG_WORDS: Record<RowFlag, string> = {
  "No A": "No Accountable role is stated for this step.",
  "Joint A": "Two roles are Accountable.",
  "No Role": "No role is stated for this step.",
};

export const RULE_MUST_HAVE_NOTE = "Must-Have is proposed until the client defines it.";

export const LEGEND =
  "R Responsible, A Accountable, C Consulted, I Informed. A solid letter is stated in the source, a dashed letter is inferred, and a ringed letter was added by you. “No A”: no Accountable role is stated. “Joint A”: two roles are Accountable. Select a step or a cell for its evidence.";

export const noMatch = (what: string): string => `No ${what} matches your search.`;
