// A screen of an initiative that a later milestone builds. It names the initiative, carries the
// Reference run or Synthetic badge where the initiative has one (FND-07), says which milestone builds
// the screen, and for the reference initiative states its handling note (REF-10).
import { useOutletContext } from "react-router";
import type { HomeEntry } from "../../api/client";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { Badge, Banner, Page, PageHeader, Stack, Text, Value } from "../../ui";
import { REFERENCE_HANDLING_NOTE } from "../Home/EntryNotice";
import type { PendingPageSpec } from "./pages";

export function PendingPage({ page }: { page: PendingPageSpec }) {
  const entry = useOutletContext<HomeEntry>();
  useDocumentTitle(`${page.title} - ${entry.name}`);
  return (
    <Page>
      <PageHeader
        title={page.title}
        description={entry.name}
        badges={entry.badge ? <Badge kind={entry.badge} /> : undefined}
      />
      <Stack gap="4">
        {entry.badge === "reference" ? (
          <Banner variant="info">{REFERENCE_HANDLING_NOTE}</Banner>
        ) : null}
        <Banner variant="info" title={`Built in milestone ${page.milestone}`}>
          This screen is not built yet. It will hold: {page.holds}
        </Banner>
        {page.segment === "frame" && !entry.has_map ? (
          <Text>
            What you entered is kept with the initiative. Name: {entry.name}. Industry:{" "}
            <Value value={entry.industry} />.
          </Text>
        ) : null}
      </Stack>
    </Page>
  );
}
