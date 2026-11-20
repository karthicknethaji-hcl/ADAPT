import { useEffect, useState } from "react";
import { getActor, type Actor } from "../api/client";

export type ActorState =
  { status: "loading" } | { status: "ready"; actor: Actor } | { status: "error"; message: string };

/** Load the local user once. The state says which of loading, ready or failed it is in. */
export function useActor(): ActorState {
  const [state, setState] = useState<ActorState>({ status: "loading" });
  useEffect(() => {
    const controller = new AbortController();
    getActor(controller.signal).then(
      (actor) => setState({ status: "ready", actor }),
      (error: unknown) => {
        if (controller.signal.aborted) return;
        setState({
          status: "error",
          message: error instanceof Error ? error.message : "The account could not be loaded.",
        });
      },
    );
    return () => controller.abort();
  }, []);
  return state;
}
