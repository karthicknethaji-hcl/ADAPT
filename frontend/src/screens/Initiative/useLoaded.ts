// A read-only state of one initiative, loaded when the screen opens and again after a Retry. The
// Overview, Deliverables, Decide and Deliver screens read their state this way: nothing on them
// changes what is stored, so there is nothing to keep fresh while a person works.
import { useCallback, useEffect, useState } from "react";

export type Loaded<T> =
  { status: "loading" } | { status: "error"; message: string } | { status: "ready"; data: T };

export interface LoadedApi<T> {
  state: Loaded<T>;
  /** Start again from a loading page, after a failed load. */
  retry: () => void;
}

/** `load` must be stable (a useCallback on the initiative), or the read is made again each render. */
export function useLoaded<T>(
  load: (signal: AbortSignal) => Promise<T>,
  failure: string,
): LoadedApi<T> {
  const [state, setState] = useState<Loaded<T>>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    load(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setState({ status: "ready", data });
      },
      (error: unknown) => {
        if (controller.signal.aborted) return;
        setState({ status: "error", message: error instanceof Error ? error.message : failure });
      },
    );
    return () => controller.abort();
  }, [load, attempt, failure]);

  const retry = useCallback(() => {
    setState({ status: "loading" });
    setAttempt((count) => count + 1);
  }, []);
  return { state, retry };
}
