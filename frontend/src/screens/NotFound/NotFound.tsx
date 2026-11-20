import { Link } from "react-router";
import { useDocumentTitle } from "../../shell/useDocumentTitle";
import { EmptyState, Page, Text } from "../../ui";

export function NotFound() {
  useDocumentTitle("Page not found");
  return (
    <Page>
      <EmptyState
        icon="warning"
        title="Page not found"
        description="There is no screen at this address."
        action={
          <Text>
            <Link to="/">Go to Home</Link>
          </Text>
        }
      />
    </Page>
  );
}
