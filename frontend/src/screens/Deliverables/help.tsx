// What the Help panel says on Deliverables (spec 01 FND-04). A constant, so the shell is given the same
// element every render.
import { SectionLabel, Stack, Text } from "../../ui";

export const DELIVERABLES_HELP = (
  <Stack gap="3">
    <SectionLabel first>What is listed</SectionLabel>
    <Text>
      Every deliverable of the initiative across all phases, with its status read from what is
      recorded. Not Created Yet means nothing is stored for it.
    </Text>
    <SectionLabel>How it is made</SectionLabel>
    <Text>
      The Output type says how the content was made: Deterministic (no model), Gen AI, Augmented LLM
      workflow. It follows the pipeline each deliverable comes from.
    </Text>
    <SectionLabel>Downloads</SectionLabel>
    <Text>
      A download is built by code from what is stored, so the counts in a file equal the counts on
      screen. Only formats that work in this version are offered. Every file is an internal working
      draft, not a client deliverable.
    </Text>
  </Stack>
);
