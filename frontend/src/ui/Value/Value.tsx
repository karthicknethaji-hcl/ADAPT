// "Not recorded" (spec 01 FND-06). A field with no recorded value says so. It is never 0, 0%, a dash
// or an example. A recorded zero is a value and is shown as 0.
import styles from "./Value.module.css";

export const NOT_RECORDED = "Not recorded";

export function isRecorded(value: unknown): boolean {
  if (value === null || value === undefined) return false;
  if (typeof value === "string") return value.trim() !== "";
  if (typeof value === "number") return Number.isFinite(value);
  return true;
}

/** The text for a value, for places that cannot render a component. */
export function formatValue(value: string | number | boolean | null | undefined): string {
  return isRecorded(value) ? String(value) : NOT_RECORDED;
}

interface ValueProps {
  value: string | number | boolean | null | undefined;
}

export function Value({ value }: ValueProps) {
  if (!isRecorded(value)) return <span className={styles.notRecorded}>{NOT_RECORDED}</span>;
  return <>{String(value)}</>;
}
