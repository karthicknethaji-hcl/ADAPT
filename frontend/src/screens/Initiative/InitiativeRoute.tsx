// The layout of every screen under /initiatives/:initiativeId. It finds the initiative in the list
// and hands it to the screen; with the list still loading it shows nothing, with the list failed it
// says so and offers Retry, and with an id that is not in the list it says the page is not found,
// unless the reference data is still loading: the reference initiative is not in the list yet, so
// the page says it is on its way and opens by itself when it appears.
import { Outlet, useParams } from "react-router";
import { useInitiatives } from "../../initiatives/useInitiatives";
import { focusPageTitle } from "../../shell/focusPageTitle";
import { Banner, Button, Page, PageHeader } from "../../ui";
import { ReferenceStatusBanner } from "../Home/ReferenceStatusBanner";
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
            <Button
              variant="secondary"
              onClick={() => {
                reload();
                focusPageTitle(); // the button is replaced by the loading state
              }}
            >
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
  if (entry) return <Outlet context={entry} />;
  const { reference } = state.data;
  if (reference.state === "loading" || reference.state === "busy") {
    return (
      <Page>
        <PageHeader
          title="Opening the initiative"
          description="The reference data is still loading. This page opens when it is ready."
        />
        <ReferenceStatusBanner status={reference} />
      </Page>
    );
  }
  return <NotFound />;
}
