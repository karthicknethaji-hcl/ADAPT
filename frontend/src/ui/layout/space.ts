/** A step on the spacing scale in tokens.json (--space-1 to --space-7). */
export type Space = "1" | "2" | "3" | "4" | "5" | "6" | "7";

export function spaceVar(step: Space): string {
  return `var(--space-${step})`;
}
