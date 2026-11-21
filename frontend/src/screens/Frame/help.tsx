// What the Help panel says on each Frame screen (spec 01 FND-04; M4 plan 3.0). Kept as constants so
// the shell is given the same element every render. The wording states the limits plainly: a
// generated map is a hypothesis, the KPI check is a heuristic, and a supplied model is kept as it is.
import type { ReactNode } from "react";
import type { FrameState } from "../../api/frame";
import { SectionLabel, Stack, Text } from "../../ui";

export const DESCRIBE_HELP = (
  <Stack gap="3">
    <SectionLabel first>What this is for</SectionLabel>
    <Text>
      Tell the product about the exercise. It builds a first capability map from what you write, or
      you bring a map you already have. A generated map comes from industry knowledge, not from your
      documents: it is a hypothesis for you to review.
    </Text>
    <SectionLabel>Who It Is For</SectionLabel>
    <Text>
      Roles or functions, if you know them. They are given to the map generator as context. Nothing
      else in the product depends on them, and Discover does not need them to find roles.
    </Text>
    <SectionLabel>Current KPIs</SectionLabel>
    <Text>
      Names only. The product records no figures. It refuses a percent sign, a currency, a
      comparison such as “&lt; 2h” and a number with a unit such as “4 days”. This check is a guess
      at what looks like a figure. It accepts a name such as “ISO 45001 compliance” and cannot tell
      “Cost down 12” from “Tier 1”, and it refuses a name with a digit before a unit letter such as
      “3D printing”: reword that one. Check your own entries.
    </Text>
    <SectionLabel>I Already Have One</SectionLabel>
    <Text>
      Use the product&apos;s template: a sheet named Model (ID, Level, Name, Parent ID) and a sheet
      named Totals with the number you expect at each level. The map is kept as you wrote it, and
      nothing is kept if the counts do not match.
    </Text>
  </Stack>
);

export const GENERATE_HELP = (
  <Stack gap="3">
    <SectionLabel first>While the map is built</SectionLabel>
    <Text>
      The map is built in stages and then checked by scripts. You can Cancel; what you entered is
      kept and you return to the form.
    </Text>
    <SectionLabel>If it fails</SectionLabel>
    <Text>
      A map that fails a check is not kept or shown. The failure is named, and Retry runs it again
      with what you entered. Open reference data opens the loaded SWIFT PTW initiative; it does not
      replay anything.
    </Text>
  </Stack>
);

export const REVIEW_HELP = (
  <Stack gap="3">
    <SectionLabel first>Reviewing the map</SectionLabel>
    <Text>
      Select an item to see where it sits, why it is here and what supports it. Nothing supports an
      item yet: Discover links steps from your documents to the map.
    </Text>
    <SectionLabel>Changing it</SectionLabel>
    <Text>
      Change This Item lets you edit, add below, move or remove an item. Each change needs a reason,
      is logged and keeps the original.
    </Text>
    <SectionLabel>Ask AI to Refine This</SectionLabel>
    <Text>
      Describe a change in plain words. The AI offers changes and checks them with scripts first;
      nothing changes until you press Apply, and Undo takes an applied change back while nothing
      else has changed since. Items it changed are marked Refined. Replies are made by a live model
      call, so they carry the Live badge.
    </Text>
    <SectionLabel>The baseline</SectionLabel>
    <Text>
      Confirm as Baseline freezes the map as a version. A later change creates the next version and
      lists what depends on the map, which then needs checking. The frozen map downloads as an Excel
      workbook or a PDF.
    </Text>
  </Stack>
);

/** The Help for what the Frame page is showing now. */
export function helpFor(frame: FrameState): ReactNode {
  if (frame.map !== null && (frame.stage === "review" || frame.stage === "confirmed")) {
    return REVIEW_HELP;
  }
  if (frame.stage === "generating" || frame.stage === "failed") return GENERATE_HELP;
  return DESCRIBE_HELP;
}
