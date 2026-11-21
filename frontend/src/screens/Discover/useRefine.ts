// The Refine with AI conversation of the Process Map (spec 05 DIS-38; spec 02 AIS-11): read once,
// kept fresh after every change, and asked for again once a second while a request is being
// answered. Like useDiscover, a read that fails while a state is on screen keeps that state, and one
// missed poll does not end the polling.
import { useCallback, useEffect, useRef, useState } from "react";
import { getRefine, type RefineState } from "../../api/discoverRefine";

/** How often the conversation is asked for again while a request is running. */
export const REFINE_POLL_MS = 1000;

export interface RefineApi {
  /** null until the first read has answered, or when it could not be read. */
  state: RefineState | null;
  /** Why the first read failed, in words; null once a state has been read. */
  loadError: string | null;
  /** Read the conversation again; resolves with it, or null when the answer was old or failed. */
  refresh: () => Promise<RefineState | null>;
}

export function useRefine(initiativeId: string): RefineApi {
  const [state, setState] = useState<RefineState | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  // A change made here while an answer was on its way makes that answer old: it is dropped.
  const generation = useRef(0);

  const refresh = useCallback(async (): Promise<RefineState | null> => {
    generation.current += 1;
    const started = generation.current;
    try {
      const next = await getRefine(initiativeId);
      if (generation.current !== started) return null;
      setState(next);
      setLoadError(null);
      return next;
    } catch (error: unknown) {
      if (generation.current !== started) return null;
      setLoadError(
        error instanceof Error ? error.message : "The Refine with AI panel could not be loaded.",
      );
      return null;
    }
  }, [initiativeId]);

  // The first read. It is made here, not through `refresh`, as the other screens' hooks do.
  useEffect(() => {
    const controller = new AbortController();
    const started = generation.current;
    getRefine(initiativeId, controller.signal).then(
      (next) => {
        if (controller.signal.aborted || generation.current !== started) return;
        setState(next);
        setLoadError(null);
      },
      (error: unknown) => {
        if (controller.signal.aborted || generation.current !== started) return;
        setLoadError(
          error instanceof Error ? error.message : "The Refine with AI panel could not be loaded.",
        );
      },
    );
    return () => controller.abort();
  }, [initiativeId]);

  const running = state?.pending != null;
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(() => {
      void refresh().then(() => setTick((count) => count + 1));
    }, REFINE_POLL_MS);
    return () => clearTimeout(timer);
  }, [running, state, tick, refresh]);

  return { state, loadError, refresh };
}
