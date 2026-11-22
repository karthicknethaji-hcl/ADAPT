// Loads what one findings tab shows and keeps it fresh after a change (spec 01 FND-13: every async
// view has a loading and an error state). A read that fails while a result is on screen keeps that
// result; only a screen with nothing to show says it could not be loaded. A change made here makes an
// answer that was on its way old, and it is dropped.
import { useCallback, useEffect, useRef, useState } from "react";

export type Loaded<T> =
  { status: "loading" } | { status: "error"; message: string } | { status: "ready"; value: T };

export interface LoadedApi<T> {
  load: Loaded<T>;
  /** Read again, keeping what is on screen until the answer comes. */
  reload: () => Promise<void>;
  /** Take an answer a change call returned, so the screen does not wait for another read. */
  apply: (value: T) => void;
  /** Start again from the loading line, after a failed load. */
  retry: () => void;
}

export function useLoaded<T>(
  read: (signal: AbortSignal) => Promise<T>,
  key: string,
  fallback: string,
): LoadedApi<T> {
  const [stored, setStored] = useState<{ key: string; load: Loaded<T> }>({
    key,
    load: { status: "loading" },
  });
  // Another initiative or item is another page: the old one is never shown while the new one loads.
  const load: Loaded<T> = stored.key === key ? stored.load : { status: "loading" };
  const setLoad = useCallback(
    (next: Loaded<T> | ((current: Loaded<T>) => Loaded<T>)) =>
      setStored((current) => {
        const before = current.key === key ? current.load : ({ status: "loading" } as Loaded<T>);
        return { key, load: typeof next === "function" ? next(before) : next };
      }),
    [key],
  );
  const [attempt, setAttempt] = useState(0);
  const generation = useRef(0);
  const reader = useRef(read);
  reader.current = read;

  useEffect(() => {
    const controller = new AbortController();
    const started = generation.current;
    reader.current(controller.signal).then(
      (value) => {
        if (!controller.signal.aborted && generation.current === started) {
          setLoad({ status: "ready", value });
        }
      },
      (error: unknown) => {
        if (controller.signal.aborted || generation.current !== started) return;
        setLoad({ status: "error", message: error instanceof Error ? error.message : fallback });
      },
    );
    return () => controller.abort();
  }, [key, attempt, fallback, setLoad]);

  const reload = useCallback(async (): Promise<void> => {
    generation.current += 1;
    const started = generation.current;
    try {
      const value = await reader.current(new AbortController().signal);
      if (generation.current === started) setLoad({ status: "ready", value });
    } catch (error: unknown) {
      if (generation.current !== started) return;
      setLoad((current) =>
        current.status === "ready"
          ? current
          : { status: "error", message: error instanceof Error ? error.message : fallback },
      );
    }
  }, [fallback, setLoad]);

  const apply = useCallback(
    (value: T) => {
      generation.current += 1;
      setLoad({ status: "ready", value });
    },
    [setLoad],
  );
  const retry = useCallback(() => {
    setLoad({ status: "loading" });
    setAttempt((count) => count + 1);
  }, [setLoad]);
  return { load, reload, apply, retry };
}

/** The reason a refusal gives, in the backend's words, or a fallback sentence. */
export function reasonOf(error: unknown, fallback: string): string {
  if (error instanceof Error && "detail" in error && typeof error.detail === "string") {
    return error.detail;
  }
  return error instanceof Error ? error.message : fallback;
}
