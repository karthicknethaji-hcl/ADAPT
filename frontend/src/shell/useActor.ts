import { useCallback, useEffect, useState } from "react";
import { getActor, type Actor } from "../api/client";

export type ActorState =
  { status: "loading" } | { status: "ready"; actor: Actor } | { status: "error"; message: string };

/** Load the local user. The state says which of loading, ready or failed it is in. */
export function useActor(): { actor: ActorState; retry: () => void } {
  const [state, setState] = useState<ActorState>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    getActor(controller.signal).then(
      (actor) => {
        if (!controller.signal.aborted) setState({ status: "ready", actor });
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        setState({
          status: "error",
          message: error instanceof Error ? error.message : "The account could not be loaded.",
        });
      },
    );
    return () => controller.abort();
  }, [attempt]);
  const retry = useCallback(() => {
    setState({ status: "loading" });
    setAttempt((count) => count + 1);
  }, []);
  return { actor: state, retry };
}
