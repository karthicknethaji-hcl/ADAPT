// What must not be missed about an initiative: what did not match when the reference data was loaded
// (REF-06). Said in words, on the card and in the list. The handling line "BASF-confidential working
// data; not hosted" is not shown on any screen (REF-10, changed 23 Nov 2026, UIR-13): the downloads
// of the reference initiative still carry it in their headers and footers.
import type { HomeEntry } from "../../api/client";
import { Banner, Stack } from "../../ui";

export function EntryNotice({ entry }: { entry: HomeEntry }) {
  if (entry.load?.state !== "incomplete") return null;
  return (
    <Banner variant="warning" title="Could not be fully loaded">
      {entry.load.problems.length ? (
        <Stack as="ul" gap="1">
          {entry.load.problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </Stack>
      ) : (
        "The loaded data does not match what was recorded."
      )}
    </Banner>
  );
}
