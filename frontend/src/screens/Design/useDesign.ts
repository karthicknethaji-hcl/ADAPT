// The Design state of one initiative: loaded once, kept fresh after every change, and asked for again
// once a second while a run goes on (spec 02 AIS-11; the M3 decision: progress by GET snapshots).
// Like useDiscover, a read that fails while a state is on screen keeps that state.
import { useCallback, useEffect, useRef, useState } from "react";
import { getDesign, type DesignState } from "../../api/design";
import { isRunning } from "./designModel";

/** How often the state is asked for again while a run goes on. */
export const POLL_MS = 1000;

export type DesignLoad =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; design: DesignState };

export interface DesignApi {
  load: DesignLoad;
  /** Read the state again without showing a loading page; resolves with it. */
  refresh: () => Promise<DesignState | null>;
  /** Take a state a change call answered with, so the screen does not wait for another read. */
  apply: (state: DesignState) => void;
  /** Start again from a loading page, after a failed load. */
  retry: () => void;
}

const COULD_NOT_LOAD = "The Design and Validate page could not be loaded.";

export function useDesign(initiativeId: string): DesignApi {
  const [load, setLoad] = useState<DesignLoad>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  // A change made here while an answer was on its way makes that answer old: it is dropped.
  const generation = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    const started = generation.current;
    getDesign(initiativeId, controller.signal).then(
      (design) => {
        if (!controller.signal.aborted && generation.current === started) {
          setLoad({ status: "ready", design });
        }
      },
      (error: unknown) => {
        if (controller.signal.aborted || generation.current !== started) return;
        setLoad({
          status: "error",
          message: error instanceof Error ? error.message : COULD_NOT_LOAD,
        });
      },
    );
    return () => controller.abort();
  }, [initiativeId, attempt]);

  const refresh = useCallback(async (): Promise<DesignState | null> => {
    generation.current += 1;
    const started = generation.current;
    try {
      const design = await getDesign(initiativeId);
      if (generation.current !== started) return null;
      setLoad({ status: "ready", design });
      return design;
    } catch (error: unknown) {
      if (generation.current !== started) return null;
      // A single missed poll leaves the state as it is; only a screen with nothing to show says the
      // page could not be loaded.
      setLoad((current) =>
        current.status === "ready"
          ? current
          : { status: "error", message: error instanceof Error ? error.message : COULD_NOT_LOAD },
      );
      return null;
    }
  }, [initiativeId]);

  const apply = useCallback((design: DesignState) => {
    generation.current += 1;
    setLoad({ status: "ready", design });
  }, []);

  const running = load.status === "ready" && isRunning(load.design);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(() => {
      void refresh().then(() => setTick((count) => count + 1));
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [running, load, tick, refresh]);

  const retry = useCallback(() => {
    setLoad({ status: "loading" });
    setAttempt((count) => count + 1);
  }, []);

  return { load, refresh, apply, retry };
}
