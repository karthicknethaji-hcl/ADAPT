import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { Banner, Page, PageHeader } from "../../ui";

/**
 * Home is built in M2 (spec 03). Until then this says so, instead of showing an empty list that
 * could be mistaken for "no initiatives". It shows no count and no card, because there is no data.
 */
export function HomePlaceholder() {
  useDocumentTitle("Initiatives");
  return (
    <Page>
      <PageHeader title="Initiatives" description="Everything you are working on, in one place." />
      <Banner variant="info" title="Built in the next milestone">
        This screen lists your initiatives from milestone M2. Nothing is listed here yet.
      </Banner>
    </Page>
  );
}
