// The Details of the selected step: asked for when the step is chosen and again whenever the map
// state changes underneath it (a flow added from the map, an edit elsewhere). The answer to a change
// made in the panel is taken as it comes, so the panel never waits for another read. While a newer
// answer is on its way the older one stays on screen.
import { useCallback, useEffect, useState } from "react";
import { getStepDetails, type StepDetails } from "../../../api/discoverMap";

export type DetailsLoad =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; details: StepDetails };

export function useStepDetails(initiativeId: string, stepId: string, version: unknown) {
  const [load, setLoad] = useState<DetailsLoad>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    getStepDetails(initiativeId, stepId, controller.signal).then(
      (details) => {
        if (!controller.signal.aborted) setLoad({ status: "ready", details });
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        setLoad((current) =>
          current.status === "ready"
            ? current
            : {
                status: "error",
                message:
                  error instanceof Error ? error.message : "The details could not be loaded.",
              },
        );
      },
    );
    return () => controller.abort();
  }, [initiativeId, stepId, version, attempt]);

  /** Take the Details a change call answered with. */
  const apply = useCallback((details: StepDetails) => setLoad({ status: "ready", details }), []);
  /** Ask again, keeping what is on screen until the answer comes. */
  const reload = useCallback(() => setAttempt((count) => count + 1), []);
  /** Start again from the loading line, after a failed load. */
  const retry = useCallback(() => {
    setLoad({ status: "loading" });
    setAttempt((count) => count + 1);
  }, []);
  return { load, apply, reload, retry };
}
