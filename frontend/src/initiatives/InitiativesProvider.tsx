// The list of initiatives, loaded once and shared by Home and the shell (so the rail and the
// breadcrumb can name the initiative that is open). It owns the loading, the polling while the
// reference data loads, and the two changes Home makes (rename and delete).
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import {
  deleteInitiative,
  getInitiatives,
  renameInitiative,
  type DeleteResult,
  type HomeEntry,
} from "../api/client";
import {
  InitiativesContext,
  type InitiativesApi,
  type InitiativesState,
} from "./InitiativesContext";

/** How long loading may take before the screen says it is waiting (spec 03 section 5.4). */
export const SLOW_MS = 400;
/** How often the list is asked for again while the reference data is being loaded. */
export const POLL_MS = 1000;

const WAITING_ON_REFERENCE = new Set(["loading", "busy"]);

export function InitiativesProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<InitiativesState>({ status: "loading" });
  // The attempt that has gone on past 400 ms. A new attempt starts again from not slow.
  const [slowAttempt, setSlowAttempt] = useState<number | null>(null);
  const [attempt, setAttempt] = useState(0);

  // How many renames and deletes have changed the list here. An answer that was already on its way
  // when one happened describes the list from before it, so it is dropped; the next load is fresh.
  const changes = useRef(0);

  // Load, and load again after Retry.
  useEffect(() => {
    const controller = new AbortController();
    const startedAt = changes.current;
    const outdated = () => controller.signal.aborted || changes.current !== startedAt;
    getInitiatives(controller.signal).then(
      (data) => {
        if (!outdated()) setState({ status: "ready", data });
      },
      (error: unknown) => {
        if (outdated()) return;
        setState({
          status: "error",
          message: error instanceof Error ? error.message : "The initiatives could not be loaded.",
        });
      },
    );
    return () => controller.abort();
  }, [attempt]);

  // While the reference data loads, ask again. It stops as soon as the state is anything else.
  const polling = state.status === "ready" && WAITING_ON_REFERENCE.has(state.data.reference.state);
  useEffect(() => {
    if (!polling) return;
    const timer = setTimeout(() => setAttempt((count) => count + 1), POLL_MS);
    return () => clearTimeout(timer);
  }, [polling, state]);

  // Say so if the first answer takes longer than 400 ms.
  const loading = state.status === "loading";
  useEffect(() => {
    if (!loading) return;
    const timer = setTimeout(() => setSlowAttempt(attempt), SLOW_MS);
    return () => clearTimeout(timer);
  }, [loading, attempt]);
  const slow = loading && slowAttempt === attempt;

  const reload = useCallback(() => {
    setState({ status: "loading" });
    setAttempt((count) => count + 1);
  }, []);

  const rename = useCallback(async (id: string, name: string): Promise<HomeEntry> => {
    const entry = await renameInitiative(id, name);
    changes.current += 1;
    setState((current) =>
      current.status === "ready"
        ? {
            status: "ready",
            data: {
              ...current.data,
              initiatives: current.data.initiatives.map((item) => (item.id === id ? entry : item)),
            },
          }
        : current,
    );
    return entry;
  }, []);

  const remove = useCallback(async (id: string): Promise<DeleteResult> => {
    const result = await deleteInitiative(id);
    changes.current += 1;
    setState((current) =>
      current.status === "ready"
        ? {
            status: "ready",
            data: {
              ...current.data,
              initiatives: current.data.initiatives.filter((item) => item.id !== id),
            },
          }
        : current,
    );
    return result;
  }, []);

  const upsert = useCallback((entry: HomeEntry) => {
    changes.current += 1;
    setState((current) =>
      current.status === "ready"
        ? {
            status: "ready",
            data: {
              ...current.data,
              initiatives: current.data.initiatives.some((item) => item.id === entry.id)
                ? current.data.initiatives.map((item) => (item.id === entry.id ? entry : item))
                : [...current.data.initiatives, entry],
            },
          }
        : current,
    );
  }, []);

  const refresh = useCallback(async (): Promise<void> => {
    try {
      const data = await getInitiatives();
      changes.current += 1;
      setState({ status: "ready", data });
    } catch {
      // Only a refresh: the list on screen stays, and the next change or reload reads it again.
    }
  }, []);

  const api = useMemo<InitiativesApi>(
    () => ({ state, slow, reload, rename, remove, upsert, refresh }),
    [state, slow, reload, rename, remove, upsert, refresh],
  );
  return <InitiativesContext.Provider value={api}>{children}</InitiativesContext.Provider>;
}
