// The Refine with AI conversation of the Roles and RACI tab or of the workshop questions (spec 05
// DIS-45; spec 02 AIS-11): read once, kept fresh after every change, and asked for again once a
// second while a request is being answered. A read that fails while a state is on screen keeps that
// state, and one missed poll does not end the polling.
import { useCallback, useEffect, useRef, useState } from "react";
import {
  getFindingsRefine,
  type FindingsRefineKind,
  type FindingsRefineState,
} from "../../../api/discoverFindingsRefine";

/** How often the conversation is asked for again while a request is running. */
export const FINDINGS_REFINE_POLL_MS = 1000;

export interface FindingsRefineApi {
  state: FindingsRefineState | null;
  loadError: string | null;
  refresh: () => Promise<FindingsRefineState | null>;
}

const COULD_NOT_LOAD = "The Refine with AI panel could not be loaded.";

export function useFindingsRefine(
  initiativeId: string,
  kind: FindingsRefineKind,
): FindingsRefineApi {
  const [state, setState] = useState<FindingsRefineState | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  // A change made here while an answer was on its way makes that answer old: it is dropped.
  const generation = useRef(0);

  const refresh = useCallback(async (): Promise<FindingsRefineState | null> => {
    generation.current += 1;
    const started = generation.current;
    try {
      const next = await getFindingsRefine(initiativeId, kind);
      if (generation.current !== started) return null;
      setState(next);
      setLoadError(null);
      return next;
    } catch (error: unknown) {
      if (generation.current !== started) return null;
      setLoadError(error instanceof Error ? error.message : COULD_NOT_LOAD);
      return null;
    }
  }, [initiativeId, kind]);

  useEffect(() => {
    const controller = new AbortController();
    const started = generation.current;
    getFindingsRefine(initiativeId, kind, controller.signal).then(
      (next) => {
        if (controller.signal.aborted || generation.current !== started) return;
        setState(next);
        setLoadError(null);
      },
      (error: unknown) => {
        if (controller.signal.aborted || generation.current !== started) return;
        setLoadError(error instanceof Error ? error.message : COULD_NOT_LOAD);
      },
    );
    return () => controller.abort();
  }, [initiativeId, kind]);

  const running = state?.pending != null;
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(() => {
      void refresh().then(() => setTick((count) => count + 1));
    }, FINDINGS_REFINE_POLL_MS);
    return () => clearTimeout(timer);
  }, [running, state, tick, refresh]);

  return { state, loadError, refresh };
}
