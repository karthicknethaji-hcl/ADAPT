// The Frame state of one initiative: loaded once, kept fresh after every change, and polled once a
// second while a generation runs (spec 02 AIS-11; the M3 decision: progress by GET snapshots).
import { useCallback, useEffect, useRef, useState } from "react";
import { getFrame, type FrameState } from "../../api/frame";

/** How often the state is asked for again while the map is being generated. */
export const POLL_MS = 1000;

export type FrameLoad =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; frame: FrameState };

export interface FrameApi {
  load: FrameLoad;
  /** Read the state again without showing a loading page; resolves with it. */
  refresh: () => Promise<FrameState | null>;
  /** Start again from a loading page, after a failed load. */
  retry: () => void;
  /** Show a state a change already returned, so the screen does not read it again. */
  replace: (frame: FrameState) => void;
}

export function useFrame(initiativeId: string): FrameApi {
  const [load, setLoad] = useState<FrameLoad>({ status: "loading" });
  const [attempt, setAttempt] = useState(0);
  // A change made here while an answer was on its way makes that answer old: it is dropped.
  const generation = useRef(0);

  useEffect(() => {
    const controller = new AbortController();
    const started = generation.current;
    getFrame(initiativeId, controller.signal).then(
      (frame) => {
        if (!controller.signal.aborted && generation.current === started) {
          setLoad({ status: "ready", frame });
        }
      },
      (error: unknown) => {
        if (controller.signal.aborted || generation.current !== started) return;
        setLoad({
          status: "error",
          message: error instanceof Error ? error.message : "The Frame page could not be loaded.",
        });
      },
    );
    return () => controller.abort();
  }, [initiativeId, attempt]);

  const refresh = useCallback(async (): Promise<FrameState | null> => {
    generation.current += 1;
    const started = generation.current;
    try {
      const frame = await getFrame(initiativeId);
      // A newer change or read was made while this answer was on its way: this one is old.
      if (generation.current !== started) return null;
      setLoad({ status: "ready", frame });
      return frame;
    } catch (error: unknown) {
      if (generation.current !== started) return null;
      // A read that fails while a state is already on screen (a single missed poll) leaves that
      // state as it is; only a screen with nothing to show says the page could not be loaded.
      setLoad((current) =>
        current.status === "ready"
          ? current
          : {
              status: "error",
              message:
                error instanceof Error ? error.message : "The Frame page could not be loaded.",
            },
      );
      return null;
    }
  }, [initiativeId]);

  // Asked again while a map is being generated and while a Refine request is running. The next
  // ask is scheduled after each answer, whether it came or failed, so one missed read does not
  // end the polling.
  const generating =
    load.status === "ready" &&
    (load.frame.stage === "generating" || load.frame.chat?.pending != null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!generating) return;
    const timer = setTimeout(() => {
      void refresh().then(() => setTick((count) => count + 1));
    }, POLL_MS);
    return () => clearTimeout(timer);
  }, [generating, load, tick, refresh]);

  const retry = useCallback(() => {
    setLoad({ status: "loading" });
    setAttempt((count) => count + 1);
  }, []);

  const replace = useCallback((frame: FrameState) => {
    generation.current += 1;
    setLoad({ status: "ready", frame });
  }, []);

  return { load, refresh, retry, replace };
}
