// What a read-only screen shows until its state is ready: a loading line, or the error with a Retry
// (spec 01 5.4). Once the state is ready it hands the state to its children.
import type { ReactNode } from "react";
import { Banner, Button, Page, Text } from "../../ui";
import type { Loaded } from "./useLoaded";

interface LoadGateProps<T> {
  state: Loaded<T>;
  retry: () => void;
  /** "Loading the Overview…" */
  loading: string;
  /** "The Overview could not be loaded". */
  failed: string;
  children: (data: T) => ReactNode;
}

export function LoadGate<T>({ state, retry, loading, failed, children }: LoadGateProps<T>) {
  if (state.status === "loading") {
    return (
      <Page>
        <Text tone="muted">{loading}</Text>
      </Page>
    );
  }
  if (state.status === "error") {
    return (
      <Page>
        <Banner
          variant="error"
          title={failed}
          action={
            <Button variant="secondary" onClick={retry}>
              Retry
            </Button>
          }
        >
          {state.message}
        </Banner>
      </Page>
    );
  }
  return <>{children(state.data)}</>;
}
