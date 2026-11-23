// One RACI letter in a circle (spec 05 DIS-21; the prototype's `rl`). A solid circle is a letter the
// source states, a dashed one is inferred, a ringed one was added by a person. The difference is the
// border and the words in the accessible name, never colour alone (FND-17). A rejected letter stays
// on screen, struck through, and its name says so (FND-11).
import { cx } from "../cx";
import styles from "./RaciLetter.module.css";

export type RaciLetterName = "R" | "A" | "C" | "I";
export type RaciLetterKind = "stated" | "inferred" | "added";

const MEANING: Record<RaciLetterName, string> = {
  R: "Responsible",
  A: "Accountable",
  C: "Consulted",
  I: "Informed",
};
const KIND_WORDS: Record<RaciLetterKind, string> = {
  stated: "stated in the source",
  inferred: "inferred",
  added: "added by you",
};

/** The letter in words, for a screen reader and for a cell's name: "A, Accountable, inferred". */
export function letterWords(
  letter: RaciLetterName,
  kind: RaciLetterKind,
  rejected = false,
): string {
  return `${letter}, ${MEANING[letter]}, ${KIND_WORDS[kind]}${rejected ? ", rejected" : ""}`;
}

interface RaciLetterProps {
  letter: RaciLetterName;
  kind: RaciLetterKind;
  rejected?: boolean;
}

export function RaciLetter({ letter, kind, rejected = false }: RaciLetterProps) {
  return (
    <span
      role="img"
      aria-label={letterWords(letter, kind, rejected)}
      title={letterWords(letter, kind, rejected)}
      className={cx(
        styles.letter,
        styles[letter],
        kind === "inferred" && styles.inferred,
        kind === "added" && styles.added,
        rejected && styles.rejected,
      )}
    >
      <span aria-hidden="true">{letter}</span>
    </span>
  );
}
