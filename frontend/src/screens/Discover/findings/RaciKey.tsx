// The key to the RACI matrix (UIR-14, spec 05 DIS-21). It was two lines of text under the matrix that
// took room from the table on every visit. It is a Key button at the right end of the coverage strip
// that opens a popover: the four letters, how a letter looks (solid, dashed, ringed), the three row
// flags with what each means, and how to see a step's evidence. The letters and flags are drawn with
// the real components, so a person recognises them in the matrix instead of reading about them.
import { Cluster, Popover, RaciLetter, SectionLabel, Stack, StepBadge, Text } from "../../../ui";
import {
  FLAG_WORDS,
  KEY_EVIDENCE_HINT,
  KEY_KIND_WORDS,
  KEY_LETTER_WORDS,
  KEY_TITLE,
} from "./rolesModel";

interface RaciKeyProps {
  /** For the catalogue only: show the popover open. A screen leaves it closed. */
  initiallyOpen?: boolean;
}

export function RaciKey({ initiallyOpen }: RaciKeyProps) {
  return (
    <Popover label="Key" icon="info" title={KEY_TITLE} initiallyOpen={initiallyOpen}>
      <Stack gap="3">
        <Stack gap="2">
          <SectionLabel first>Letters</SectionLabel>
          <Cluster gap="4">
            {KEY_LETTER_WORDS.map((item) => (
              <Cluster key={item.letter} gap="2">
                <RaciLetter letter={item.letter} kind="stated" />
                <Text as="span">{item.word}</Text>
              </Cluster>
            ))}
          </Cluster>
        </Stack>
        <Stack gap="2">
          <SectionLabel>How a letter looks</SectionLabel>
          {KEY_KIND_WORDS.map((item) => (
            <Cluster key={item.kind} gap="2">
              <RaciLetter letter="A" kind={item.kind} />
              <Text as="span">{item.words}</Text>
            </Cluster>
          ))}
        </Stack>
        <Stack gap="2">
          <SectionLabel>Flags on a step</SectionLabel>
          {(
            [
              { flag: "No Role", badge: { kind: "no-role" } },
              { flag: "No A", badge: { kind: "no-a" } },
              { flag: "Joint A", badge: { kind: "joint-a" } },
            ] as const
          ).map((item) => (
            <Cluster key={item.flag} gap="2">
              <StepBadge badge={item.badge} />
              <Text as="span">{FLAG_WORDS[item.flag]}</Text>
            </Cluster>
          ))}
        </Stack>
        <Text small>{KEY_EVIDENCE_HINT}</Text>
      </Stack>
    </Popover>
  );
}
