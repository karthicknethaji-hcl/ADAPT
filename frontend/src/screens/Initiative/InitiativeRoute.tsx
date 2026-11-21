// The layout of every screen under /initiatives/:initiativeId. It finds the initiative in the list
// and hands it to the screen; with the list still loading it shows nothing, with the list failed it
// says so and offers Retry, and with an id that is not in the list it says the page is not found.
import { Outlet, useParams } from "react-router";
import { useInitiatives } from "../../initiatives/useInitiatives";
import { Banner, Button, Page } from "../../ui";
import { NotFound } from "../NotFound/NotFound";

export function InitiativeRoute() {
  const { initiativeId } = useParams();
  const { state, reload } = useInitiatives();
  if (state.status === "loading") return null;
  if (state.status === "error") {
    return (
      <Page>
        <Banner
          variant="error"
          title="The initiative could not be loaded"
          action={
            <Button variant="secondary" onClick={reload}>
              Retry
            </Button>
          }
        >
          {state.message}
        </Banner>
      </Page>
    );
  }
  const entry = state.data.initiatives.find((candidate) => candidate.id === initiativeId);
  return entry ? <Outlet context={entry} /> : <NotFound />;
}
