// What must not be missed about an initiative: the handling note of the reference data (REF-10) and
// what did not match when it was loaded (REF-06). Said in words, on the card and in the list.
import type { HomeEntry } from "../../api/client";
import { Banner, Stack, Text } from "../../ui";

export const REFERENCE_HANDLING_NOTE = "BASF-confidential working data; not hosted.";

export function EntryNotice({ entry }: { entry: HomeEntry }) {
  const incomplete = entry.load?.state === "incomplete";
  if (entry.badge !== "reference" && !incomplete) return null;
  return (
    <Stack gap="2">
      {entry.badge === "reference" ? <Text small>{REFERENCE_HANDLING_NOTE}</Text> : null}
      {incomplete ? (
        <Banner variant="warning" title="Could not be fully loaded">
          {entry.load?.problems.length ? (
            <Stack as="ul" gap="1">
              {entry.load.problems.map((problem) => (
                <li key={problem}>{problem}</li>
              ))}
            </Stack>
          ) : (
            "The loaded data does not match what was recorded."
          )}
        </Banner>
      ) : null}
    </Stack>
  );
}
