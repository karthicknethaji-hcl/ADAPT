import { Chip, type ChipVariant } from "../Chip/Chip";

/**
 * The three badges (spec 01 FND-07, FND-08).
 *   reference     replayed content. Every screen that shows it carries this badge.
 *   live          content made now by a model call. Never shown on replayed content.
 *   illustrative  synthetic or sample content, such as the Decide and Deliver stubs.
 */
export type BadgeKind = "reference" | "live" | "illustrative";

const BADGES: Record<BadgeKind, { variant: ChipVariant; label: string }> = {
  reference: { variant: "purple", label: "Reference run" },
  live: { variant: "blue", label: "Live" },
  illustrative: { variant: "amber", label: "Illustrative" },
};

export function Badge({ kind }: { kind: BadgeKind }) {
  const { variant, label } = BADGES[kind];
  return <Chip variant={variant}>{label}</Chip>;
}
