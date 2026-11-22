// What the Help panel says on the Overview (spec 01 FND-04). A constant, so the shell is given the same
// element every render.
import { SectionLabel, Stack, Text } from "../../ui";

export const OVERVIEW_HELP = (
  <Stack gap="3">
    <SectionLabel first>Your next move</SectionLabel>
    <Text>
      One suggested action sits at the top. The pipeline shows where each phase stands, in words.
    </Text>
    <SectionLabel>Not recorded</SectionLabel>
    <Text>
      A count that has not been produced yet reads Not recorded. It is never shown as a zero.
    </Text>
    <SectionLabel>Needs your decision</SectionLabel>
    <Text>
      Each item goes to where the decision is made. A check that did not run is said in words, not
      shown as nothing waiting.
    </Text>
  </Stack>
);
