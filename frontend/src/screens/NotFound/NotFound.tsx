import { Link } from "react-router";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { EmptyState, Page, PageHeader, Text } from "../../ui";

export function NotFound() {
  useDocumentTitle("Page not found");
  return (
    <Page>
      <PageHeader title="Page not found" />
      <EmptyState
        icon="warning"
        title="Nothing is at this address"
        description="There is no screen here."
        action={
          <Text>
            <Link to="/">Go to Home</Link>
          </Text>
        }
      />
    </Page>
  );
}
