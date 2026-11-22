// What the Help panel says on Deliver (spec 01 FND-04). A constant, so the shell is given the same
// element every render.
import { SectionLabel, Stack, Text } from "../../ui";

export const DELIVER_HELP = (
  <Stack gap="3">
    <SectionLabel first>Upcoming in a future release</SectionLabel>
    <Text>
      This is a preview of the roadmap and features view. Nothing here is generated or saved in this
      version.
    </Text>
    <SectionLabel>Where a card sits</SectionLabel>
    <Text>
      A card comes from a requirement and sits by its recorded disposition. The mapping is a
      proposal, not a rule. A requirement with no recorded disposition is not placed.
    </Text>
    <SectionLabel>Dates and owners</SectionLabel>
    <Text>They read Not recorded until they are recorded.</Text>
  </Stack>
);
