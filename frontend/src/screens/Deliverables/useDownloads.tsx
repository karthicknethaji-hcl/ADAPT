// Downloads from the screens (spec 07 DLV-05 to DLV-07; M8b): one function that asks the backend for a
// file and says in a toast what happened, and the Download menu a phase header shows for the deliverable
// of its tab. A download that is refused says why and that nothing was made, in the backend's words.
import { useCallback, useEffect, useState, type ReactNode } from "react";
import {
  downloadAll,
  downloadDeliverable,
  getDeliverables,
  type DeliverableRow,
} from "../../api/deliverables";
import { DownloadMenu, useToast } from "../../ui";

/** How long a download may take before the screen says it is being prepared. */
const SLOW_MS = 400;

export interface Downloader {
  one: (row: Pick<DeliverableRow, "key" | "name">, format: string) => void;
  all: () => void;
}

/** What asks for a file and tells the person how it went. */
export function useDownloader(initiativeId: string): Downloader {
  const toast = useToast();
  const failed = useCallback(
    (error: unknown, what: string) =>
      toast.show({
        kind: "error",
        message: error instanceof Error ? error.message : `${what} could not be downloaded.`,
      }),
    [toast],
  );
  // A download that takes longer than 400 ms says it is being prepared (spec 07 5.6, Loading).
  const preparing = useCallback(
    (what: string, run: () => Promise<void>, done: string) => {
      let shown: string | null = null;
      const timer = window.setTimeout(() => {
        shown = toast.show({ message: `Preparing ${what}…` });
      }, SLOW_MS);
      run()
        .then(
          () => toast.show({ message: done }),
          (error: unknown) => failed(error, what),
        )
        .finally(() => {
          window.clearTimeout(timer);
          if (shown !== null) toast.dismiss(shown);
        });
    },
    [toast, failed],
  );
  const one = useCallback(
    (row: Pick<DeliverableRow, "key" | "name">, format: string) =>
      preparing(
        row.name,
        () => downloadDeliverable(initiativeId, row.key, format),
        `Downloaded ${row.name}.`,
      ),
    [initiativeId, preparing],
  );
  const all = useCallback(
    () =>
      preparing(
        "every available deliverable",
        () => downloadAll(initiativeId),
        "Downloaded every available deliverable as one zip.",
      ),
    [initiativeId, preparing],
  );
  return { one, all };
}

/**
 * The Download menu of a phase header for the deliverable of the open tab (the prototype's header
 * Download). It is offered only when that deliverable can be downloaded in this version; `refresh`
 * changes when the screen's state does, so a deliverable that has just been made shows its menu.
 */
export function useHeaderDownload(
  initiativeId: string,
  refresh: string,
): (deliverableKey: string) => ReactNode {
  const [rows, setRows] = useState<DeliverableRow[]>([]);
  const downloader = useDownloader(initiativeId);
  useEffect(() => {
    const controller = new AbortController();
    getDeliverables(initiativeId, controller.signal).then(
      (state) => {
        if (!controller.signal.aborted) setRows(state.rows);
      },
      () => undefined, // no menu is offered when the list cannot be read; the screen is unaffected
    );
    return () => controller.abort();
  }, [initiativeId, refresh]);
  return useCallback(
    (deliverableKey: string) => {
      const row = rows.find((item) => item.key === deliverableKey);
      if (row === undefined || !row.ready || row.formats.length === 0) return null;
      return (
        <DownloadMenu
          title={row.name}
          formats={row.formats.map((format) => ({
            label: format.label,
            onSelect: () => downloader.one(row, format.id),
          }))}
        />
      );
    },
    [rows, downloader],
  );
}
