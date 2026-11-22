// What the Help panel says on each Discover screen (spec 01 FND-04). Kept as constants so the shell is
// given the same element every render. The wording states the limits plainly: results are proposed
// by the model and checked by script, a page read from an image needs a person's check, and a
// process that runs across a page boundary cannot be one unit.
import type { ReactNode } from "react";
import { SectionLabel, Stack, Text } from "../../ui";
import type { DiscoverView } from "./discoverModel";

const COLLECT_HELP = (
  <Stack gap="3">
    <SectionLabel first>What this is for</SectionLabel>
    <Text>
      Add the documents that show how the work is done today. Each one is a PDF. Every step, role
      and control found later is traced back to a page of one of them.
    </Text>
    <SectionLabel>Each document is logged</SectionLabel>
    <Text>
      A file gets a source ID and a role, and its pages are counted. You can change the role. A file
      that is not a PDF, is damaged, is locked with a password, is empty or is already added is
      refused, and nothing is kept from it.
    </Text>
    <SectionLabel>Your files stay on this computer</SectionLabel>
    <Text>
      Adding a file does not send it anywhere. Pages and text go to the model only when you start
      the assessment, and only when the product says Live AI is on.
    </Text>
  </Stack>
);

const ASSESS_HELP = (
  <Stack gap="3">
    <SectionLabel first>Reading coverage</SectionLabel>
    <Text>
      Each page is read one of three ways. As text: the file holds the words. From images: the page
      has no text, so the model reads the picture, and a person checks what it found. Can&apos;t be
      read: the page could not be opened or drawn.
    </Text>
    <SectionLabel>Nothing is skipped silently</SectionLabel>
    <Text>
      A page that can&apos;t be read becomes an open item of type Not Read. You tick the box to say
      you know before the assessment can start. Pages read from images get a spot-check in the
      findings, and the findings cannot be approved until they are checked.
    </Text>
    <SectionLabel>Mentioned, Not Supplied</SectionLabel>
    <Text>
      Documents that your sources refer to but you have not added. The model proposes each one, and
      you can change whether it is Needed or Decide. Not recorded means the assessment has not run
      yet.
    </Text>
    <SectionLabel>A limit to know</SectionLabel>
    <Text>
      A process that runs across a page boundary cannot be one unit. Each unit comes from one page,
      so a step that spans two pages is found as separate pieces.
    </Text>
  </Stack>
);

const RUN_HELP = (
  <Stack gap="3">
    <SectionLabel first>While it runs</SectionLabel>
    <Text>
      The assessment runs in five named stages, one after another. The counts are made by scripts:
      proposed is what the model offered, verified passed every check, rejected failed a check and
      is not used. Nothing is repaired; a rejected unit is rejected.
    </Text>
    <SectionLabel>Cancel</SectionLabel>
    <Text>
      Cancel stops at the next safe point. Units that already passed their checks are kept and the
      result is labelled partial.
    </Text>
    <SectionLabel>If it fails</SectionLabel>
    <Text>
      The failure is named, with what was kept. Retry runs again only what failed or was stopped.
    </Text>
  </Stack>
);

const FINDINGS_HELP = (
  <Stack gap="3">
    <SectionLabel first>Reading the map</SectionLabel>
    <Text>
      Solid blue arrows with a filled head follow the order the sources give. Dashed purple arrows
      with a filled head are flows you added. Dotted arrows with a hollow head go back to an earlier
      stage; they are not drawn, and each is listed in the Details of its step. A flow marked
      &ldquo;Order inferred&rdquo; in the Details was read from the order of the steps on a page, or
      from one stage to the next; no source states it in words. An amber badge is an open item. A
      purple badge is a handover to another role. &ldquo;Review&rdquo; marks a step that needs your
      attention. Hover a step and use its round buttons to connect it to a next or previous step.
    </Text>
    <SectionLabel>What you are looking at</SectionLabel>
    <Text>
      The findings are proposed by the model and checked by script. A step is shown with the words
      of its source and the page it came from. Nothing here has been checked by a person until you
      accept it.
    </Text>
    <SectionLabel>Pages read from images</SectionLabel>
    <Text>
      A step that rests on a page read from an image needs a person&apos;s check against the page
      itself. The model&apos;s reading is not enough.
    </Text>
    <SectionLabel>The loaded reference data</SectionLabel>
    <Text>
      On the reference initiative the findings are shown as they were recorded. They are not
      analysed again, and Assess is read-only.
    </Text>
  </Stack>
);

/** The Help for what the Discover page is showing now. */
export function helpFor(view: DiscoverView): ReactNode {
  switch (view) {
    case "collect":
      return COLLECT_HELP;
    case "assess":
      return ASSESS_HELP;
    case "run":
      return RUN_HELP;
    case "findings":
      return FINDINGS_HELP;
  }
}
