// The evidence for one unit: where it came from, how sure the product is, who touched it, and
// whether a script verified it, always in the same place and the same words (spec 01 FND-09,
// FND-12). DISPLAY ONLY in M1: nothing here edits a unit. The first real screen is M5.
import { useId } from "react";
import { Chip, type ChipVariant } from "../Chip/Chip";
import { Heading } from "../Heading/Heading";
import { Text } from "../Text/Text";
import { Value } from "../Value/Value";
import styles from "./EvidenceBlock.module.css";

// "Not recorded" is a stored word, not a missing value: a unit loaded from the reference data holds
// it where the file states nothing (M2 change request, decision D1). Only such a unit can carry it;
// the backend refuses it on a live or manual unit. It shows as a neutral chip with the words.
export type Basis = "Stated" | "Inferred" | "Not recorded";
export type Confidence = "High" | "Medium" | "Low" | "Not recorded";
export type Provenance = "Automated" | "Edited" | "Manual" | "Not recorded";
export type Verification =
  "proposed" | "verified" | "vision_spot_check_pending" | "verified_by_human" | "rejected";

// The chip colour is a hint. The word beside it carries the meaning.
const BASIS: Record<Basis, ChipVariant> = {
  Stated: "green",
  Inferred: "amber",
  "Not recorded": "neutral",
};
const CONFIDENCE: Record<Confidence, ChipVariant> = {
  High: "green",
  Medium: "blue",
  Low: "amber",
  "Not recorded": "neutral",
};
const PROVENANCE: Record<Provenance, ChipVariant> = {
  Automated: "purple",
  Edited: "blue",
  Manual: "blue",
  "Not recorded": "neutral",
};
const VERIFICATION: Record<Verification, { variant: ChipVariant; label: string }> = {
  proposed: { variant: "amber", label: "Proposed" },
  verified: { variant: "green", label: "Verified" },
  vision_spot_check_pending: { variant: "amber", label: "Spot-check pending" },
  verified_by_human: { variant: "green", label: "Verified by a person" },
  rejected: { variant: "red", label: "Rejected" },
};

interface EvidenceBlockProps {
  sourceId: string;
  location: string;
  /** The verbatim quote. Empty means the unit has no source statement. */
  excerpt: string;
  /** null means the value is not recorded, and the block says so (never a guess). */
  basis: Basis | null;
  confidence: Confidence | null;
  provenance: Provenance | null;
  verification: Verification | null;
  /** The reason a person gave when they added a unit that no source states. */
  addedReason?: string | null;
  /** A legal or audit reference: it must be checked outside the product (CLAUDE.md rule 10). */
  verifyExternally?: boolean;
}

export function EvidenceBlock({
  sourceId,
  location,
  excerpt,
  basis,
  confidence,
  provenance,
  verification,
  addedReason,
  verifyExternally = false,
}: EvidenceBlockProps) {
  const headingId = useId();
  const verificationChip = verification === null ? null : VERIFICATION[verification];
  return (
    <section className={styles.block} aria-labelledby={headingId}>
      <Heading level={3} id={headingId}>
        Evidence
      </Heading>
      {excerpt.trim() === "" ? (
        <div className={styles.quote}>
          <Text>Not stated in source</Text>
          {provenance === "Manual" ? (
            <Text tone="muted">
              Added by you. Your reason: <Value value={addedReason ?? null} />
            </Text>
          ) : null}
        </div>
      ) : (
        <blockquote className={styles.quote}>{excerpt}</blockquote>
      )}
      <dl className={styles.fields}>
        <dt>Source</dt>
        <dd>
          <Value value={sourceId} />
        </dd>
        <dt>Location</dt>
        <dd>
          <Value value={location} />
        </dd>
        <dt>Basis</dt>
        <dd>
          {basis === null ? <Value value={null} /> : <Chip variant={BASIS[basis]}>{basis}</Chip>}
        </dd>
        <dt>Confidence</dt>
        <dd>
          {confidence === null ? (
            <Value value={null} />
          ) : (
            <Chip variant={CONFIDENCE[confidence]}>{confidence}</Chip>
          )}
        </dd>
        <dt>Provenance</dt>
        <dd>
          {provenance === null ? (
            <Value value={null} />
          ) : (
            <Chip variant={PROVENANCE[provenance]}>{provenance}</Chip>
          )}
        </dd>
        <dt>Verification</dt>
        <dd>
          {verificationChip === null ? (
            <Value value={null} />
          ) : (
            <Chip variant={verificationChip.variant}>{verificationChip.label}</Chip>
          )}
        </dd>
      </dl>
      {verifyExternally ? <Chip variant="amber">Verify externally</Chip> : null}
    </section>
  );
}
