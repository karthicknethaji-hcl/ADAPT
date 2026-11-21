// The New Initiative form is built in milestone M4 (spec 04). This is where Home's New Initiative
// button goes until then.
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { Banner, Page, PageHeader } from "../../ui";

export function NewInitiativePage() {
  useDocumentTitle("New Initiative");
  return (
    <Page>
      <PageHeader title="New Initiative" />
      <Banner variant="info" title="Built in milestone M4">
        The form that creates an initiative is not built yet. It will ask for the name, the industry
        and what the exercise is about, then generate or import the capability map (spec 04).
      </Banner>
    </Page>
  );
}
