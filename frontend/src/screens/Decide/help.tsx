// What the Help panel says on Decide (spec 01 FND-04). A constant, so the shell is given the same
// element every render.
import { SectionLabel, Stack, Text } from "../../ui";

export const DECIDE_HELP = (
  <Stack gap="3">
    <SectionLabel first>Upcoming in a future release</SectionLabel>
    <Text>
      This is a preview of the business case template. Nothing here is generated or saved in this
      version.
    </Text>
    <SectionLabel>Costs and benefits</SectionLabel>
    <Text>
      They stay Not recorded until real figures are recorded. The product never makes one up.
    </Text>
  </Stack>
);
