// The Refine with AI conversation of the Fit-Gap and Requirements screen (spec 02 AIS-11): read once,
// kept fresh after every change, and asked for again once a second while a request is being answered.
// A read that fails while a state is on screen keeps that state, and one missed poll does not end the
// polling. It makes no call at all when `enabled` is false.
import { useCallback, useEffect, useRef, useState } from "react";
import { getDesignRefine, type DesignRefineState } from "../../api/designRefine";

/** How often the conversation is asked for again while a request is running. */
export const DESIGN_REFINE_POLL_MS = 1000;

export interface DesignRefineApi {
  state: DesignRefineState | null;
  loadError: string | null;
  refresh: () => Promise<DesignRefineState | null>;
}

const COULD_NOT_LOAD = "The Refine with AI panel could not be loaded.";

/**
 * `watch` is a word that changes when what the conversation depends on changes outside it (the
 * version was confirmed or opened again): the conversation is read again, so Apply is off the moment
 * the version is frozen and on again when the next one is opened.
 */
export function useDesignRefine(
  initiativeId: string,
  enabled: boolean,
  watch = "",
): DesignRefineApi {
  const [state, setState] = useState<DesignRefineState | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  // A change made here while an answer was on its way makes that answer old: it is dropped.
  const generation = useRef(0);

  const refresh = useCallback(async (): Promise<DesignRefineState | null> => {
    if (!enabled) return null;
    generation.current += 1;
    const started = generation.current;
    try {
      const next = await getDesignRefine(initiativeId);
      if (generation.current !== started) return null;
      setState(next);
      setLoadError(null);
      return next;
    } catch (error: unknown) {
      if (generation.current !== started) return null;
      setLoadError(error instanceof Error ? error.message : COULD_NOT_LOAD);
      return null;
    }
  }, [initiativeId, enabled]);

  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    const started = generation.current;
    getDesignRefine(initiativeId, controller.signal).then(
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
  }, [initiativeId, enabled, watch]);

  const running = state?.pending != null;
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(() => {
      void refresh().then(() => setTick((count) => count + 1));
    }, DESIGN_REFINE_POLL_MS);
    return () => clearTimeout(timer);
  }, [running, state, tick, refresh]);

  return { state, loadError, refresh };
}
