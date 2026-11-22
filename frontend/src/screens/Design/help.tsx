// What the Help panel says on each Design and Validate step (spec 01 FND-04). Kept as constants so the
// shell is given the same element every render. The wording states the limits plainly: the suggestions
// are from general knowledge and must be checked outside the product, a line is "Not Evidenced" where
// the target documents are silent, "Unsupported" needs a quote, and Must-Have is proposed until the
// client defines it.
import type { ReactNode } from "react";
import { SectionLabel, Stack, Text } from "../../ui";
import type { DesignStep } from "./designModel";

const TARGET_HELP = (
  <Stack gap="3">
    <SectionLabel first>What this is for</SectionLabel>
    <Text>
      The fit-gap compares today&apos;s process with one target at a time. Name the target here. If
      you have one, describe the product so it can be told apart from others sold under the same
      name.
    </Text>
    <SectionLabel>Suggested solutions</SectionLabel>
    <Text>
      The names are example solutions from the model&apos;s general knowledge. They are not ranked
      and they are not checked, so verify them outside this product. The model&apos;s knowledge may
      be out of date. The fit-gap, not the suggestion, tests the fit.
    </Text>
    <SectionLabel>A kind of solution</SectionLabel>
    <Text>
      An entry with no vendor or product is a kind of solution, not a named product. It cannot be
      chosen. Use Yes, I Have One to describe a product.
    </Text>
  </Stack>
);

const DOCUMENTS_HELP = (
  <Stack gap="3">
    <SectionLabel first>What this is for</SectionLabel>
    <Text>
      Add the documents that say what the target can do. Each one is a PDF and is logged as a source
      with the role Target. Target documents are never counted as as-is evidence.
    </Text>
    <SectionLabel>With no documents</SectionLabel>
    <Text>
      You can run the fit-gap without target documents. Every line then reads Not Evidenced, because
      nothing was read to say otherwise.
    </Text>
    <SectionLabel>Pages that cannot be read</SectionLabel>
    <Text>
      A page that cannot be read is named. A line is never called silent on pages that were not
      read.
    </Text>
  </Stack>
);

const FITGAP_HELP = (
  <Stack gap="3">
    <SectionLabel first>Dispositions</SectionLabel>
    <Text>
      Each requirement is Standard Fit, Configurable, Local Process Change, Unsupported or Not
      Evidenced. Where the target documents say something, the line cites the words. Where they are
      silent, the line reads Not Evidenced, a question is added, and it is counted apart from the
      gaps and the fits.
    </Text>
    <SectionLabel>Unsupported</SectionLabel>
    <Text>
      Unsupported is kept only with a quote from the target documents that says in so many words the
      target cannot or does not do it. A proposal without one is changed to Not Evidenced.
    </Text>
    <SectionLabel>Editing a line</SectionLabel>
    <Text>
      Select a line to change its disposition, gap type or Must-Have. A change needs a reason, keeps
      the model&apos;s proposal in the history and marks the line Edited.
    </Text>
    <SectionLabel>Must-Have</SectionLabel>
    <Text>
      Must-Have is proposed until the client defines it. Confirming is blocked while a Must-Have
      requirement has no recorded disposition.
    </Text>
    <SectionLabel>Sampled review</SectionLabel>
    <Text>
      A sample of lines is selected by code for a person to read. Reviewer agreement reads Not
      recorded until a reviewer has read it.
    </Text>
  </Stack>
);

/** The Help for the Design and Validate step on screen. */
export function helpFor(step: DesignStep): ReactNode {
  return step === 1 ? TARGET_HELP : step === 2 ? DOCUMENTS_HELP : FITGAP_HELP;
}
