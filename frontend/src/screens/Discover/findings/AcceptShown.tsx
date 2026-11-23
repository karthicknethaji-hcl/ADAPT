// "Accept All Shown" on the Matrix toolbar (change request BRV-01 to BRV-06, 23 Nov 2026). It asks
// the server what accepting the letters of the rows shown would do, says so in a dialog, and only
// then accepts them. Rows are never marked reviewed here, and the toast offers Undo until it is used.
import { useState } from "react";
import { acceptShown, undoAcceptShown, type BulkReviewResult } from "../../../api/discoverFindings";
import { BulletList, Button, ConfirmDialog, useToast } from "../../../ui";
import { letterLines, nothingToAccept } from "./bulkReviewModel";
import { reasonOf } from "./useLoaded";

interface AcceptShownProps {
  initiativeId: string;
  /** The rows the person sees now: the search and Needs Review are applied. */
  rowIds: readonly string[];
  /** Stated Only is on, so the inferred letters are not shown and are not accepted. */
  statedOnly: boolean;
  /** Why changes are refused (the baseline is approved), or undefined. */
  locked?: string;
  onChanged: () => Promise<void>;
  onProblem: (message: string | null) => void;
}

export function AcceptShown({
  initiativeId,
  rowIds,
  statedOnly,
  locked,
  onChanged,
  onProblem,
}: AcceptShownProps) {
  const toast = useToast();
  const [preview, setPreview] = useState<BulkReviewResult | null>(null);
  const [busy, setBusy] = useState(false);

  const ask = async () => {
    onProblem(null);
    setBusy(true);
    try {
      const result = await acceptShown(initiativeId, [...rowIds], statedOnly, true);
      if (result.changed === 0) {
        toast.show({ message: nothingToAccept(result), kind: "warning" });
      } else {
        setPreview(result);
      }
    } catch (failure: unknown) {
      onProblem(reasonOf(failure, "Nothing was changed."));
    } finally {
      setBusy(false);
    }
  };

  const undo = async (unitIds: string[]) => {
    onProblem(null);
    try {
      const back = await undoAcceptShown(initiativeId, unitIds);
      await onChanged();
      toast.show({
        message: `Put back ${back.changed} ${back.changed === 1 ? "letter" : "letters"} as not reviewed.`,
      });
    } catch (failure: unknown) {
      onProblem(reasonOf(failure, "Nothing was changed."));
    }
  };

  const accept = async () => {
    setPreview(null);
    setBusy(true);
    onProblem(null);
    try {
      const done = await acceptShown(initiativeId, [...rowIds], statedOnly, false);
      await onChanged();
      // Something may have moved since the dry run: with nothing accepted there is nothing to undo.
      toast.show(
        done.changed === 0
          ? { message: "Nothing needed accepting.", kind: "warning" }
          : {
              message: `Accepted ${done.changed} ${done.changed === 1 ? "letter" : "letters"}.`,
              undo: { label: "Undo", onUndo: () => void undo(done.unit_ids) },
            },
      );
    } catch (failure: unknown) {
      onProblem(reasonOf(failure, "Nothing was changed."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Button
        variant="secondary"
        disabled={rowIds.length === 0 || locked !== undefined || busy}
        title={locked}
        onClick={() => void ask()}
      >
        Accept All Shown
      </Button>
      <ConfirmDialog
        open={preview !== null}
        title={`Accept ${preview?.changed ?? 0} ${preview?.changed === 1 ? "letter" : "letters"}?`}
        effect="Each letter is accepted on its own, with its own history entry, and Undo puts them all back."
        confirmVariant="primary"
        canUndo
        confirmLabel={`Accept ${preview?.changed ?? 0} ${preview?.changed === 1 ? "letter" : "letters"}`}
        onConfirm={() => void accept()}
        onCancel={() => setPreview(null)}
      >
        {preview ? <BulletList label="What accepting does" items={letterLines(preview)} /> : null}
      </ConfirmDialog>
    </>
  );
}
