// The Discover state of one initiative: loaded once, kept fresh after every change, and asked for
// again once a second while an analysis runs (spec 02 AIS-11; the M3 decision: progress by GET
// snapshots). Like useFrame, a read that fails while a state is on screen keeps that state.
import { useCallback, useEffect, useRef, useState } from "react";
import { getDiscover, type DiscoverState } from "../../api/discover";

/** How often the state is asked for again while an analysis runs. */
export const POLL_MS = 1000;

export type DiscoverLoad =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; discover: DiscoverState };

export interface DiscoverApi {
  load: DiscoverLoad;
  /** Read the state again without showing a loading page; resolves with it. */
  refresh: () => Promise<DiscoverState | null>;
  /** Take a state a change call answered with, so the screen does not wait for another read. */
  apply: (state: DiscoverState) => void;
  /** Start again from a loading page, after a failed load. */
  retry: () => void;
}

const COULD_NOT_LOAD = "The Discover page could not be loaded.";

/** A run that is going now, whichever screen the state calls for. */
export function isRunning(state: DiscoverState): boolean {
  return (
    state.screen === "running" ||
    state.run?.status === "running" ||
    state.run?.status === "cancelling"
  );
}

export function useDiscover(initiativeId: string): DiscoverApi {
  const [load, setLoad] = useState<DiscoverLoad>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  // A change made here while an answer was on its way makes that answer old: it is dropped.
  const generation = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    const started = generation.current;
    getDiscover(initiativeId, controller.signal).then(
      (discover) => {
        if (!controller.signal.aborted && generation.current === started) {
          setLoad({ status: "ready", discover });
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

  const refresh = useCallback(async (): Promise<DiscoverState | null> => {
    generation.current += 1;
    const started = generation.current;
    try {
      const discover = await getDiscover(initiativeId);
      if (generation.current !== started) return null;
      setLoad({ status: "ready", discover });
      return discover;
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

  const apply = useCallback((discover: DiscoverState) => {
    generation.current += 1;
    setLoad({ status: "ready", discover });
  }, []);

  const running = load.status === "ready" && isRunning(load.discover);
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
