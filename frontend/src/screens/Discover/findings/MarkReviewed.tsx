// "Mark as Reviewed" and "Reset Review" for the roles or the rules that are ticked (change request
// BRV-12, BRV-13, BRV-15, 23 Nov 2026). The server counts what would happen, the dialog says so, and
// only then is the mark written. Marking a role or a rule changes that unit and nothing it rests on
// or leads to. The toast offers Undo for a mark until it is used.
import { useState } from "react";
import { reviewMany, type BulkReviewResult } from "../../../api/discoverFindings";
import { BulletList, Button, ConfirmDialog, useToast } from "../../../ui";
import { markLines, nothingToMark, resetLines } from "./bulkReviewModel";
import { reasonOf } from "./useLoaded";

interface MarkReviewedProps {
  initiativeId: string;
  kind: "roles" | "rules";
  /** What is ticked. */
  ids: readonly string[];
  action: "accept" | "reset";
  /** Primary only where no other button of the view is (the Rules view has Send Selected). */
  primary?: boolean;
  /** Why changes are refused (the baseline is approved), or undefined. */
  locked?: string;
  onChanged: () => Promise<void>;
  onProblem: (message: string | null) => void;
  /** The mark was written (or put back): the screen clears its ticks. */
  onDone: () => void;
}

export function MarkReviewed({
  initiativeId,
  kind,
  ids,
  action,
  primary = false,
  locked,
  onChanged,
  onProblem,
  onDone,
}: MarkReviewedProps) {
  const toast = useToast();
  const noun = kind === "roles" ? "role" : "rule";
  const [preview, setPreview] = useState<BulkReviewResult | null>(null);
  const [busy, setBusy] = useState(false);
  const marking = action === "accept";
  const count = (n: number) => `${n} ${n === 1 ? noun : `${noun}s`}`;

  const ask = async () => {
    onProblem(null);
    setBusy(true);
    try {
      const result = await reviewMany(initiativeId, kind, action, [...ids], true);
      if (result.changed === 0) {
        toast.show({
          message: marking
            ? nothingToMark(result, noun)
            : `No ${noun} selected was marked as reviewed.`,
          kind: "warning",
        });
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
      const back = await reviewMany(initiativeId, kind, "reset", unitIds, false);
      await onChanged();
      toast.show({ message: `Put back ${count(back.changed)} as not reviewed.` });
    } catch (failure: unknown) {
      onProblem(reasonOf(failure, "Nothing was changed."));
    }
  };

  const confirm = async () => {
    setPreview(null);
    setBusy(true);
    onProblem(null);
    try {
      const done = await reviewMany(initiativeId, kind, action, [...ids], false);
      await onChanged();
      onDone();
      // Something may have moved since the dry run: with nothing changed there is nothing to undo.
      toast.show(
        done.changed === 0
          ? { message: "Nothing needed changing.", kind: "warning" }
          : marking
            ? {
                message: `Marked ${count(done.changed)} as reviewed.`,
                undo: { label: "Undo", onUndo: () => void undo(done.unit_ids) },
              }
            : { message: `Put back ${count(done.changed)} as not reviewed.` },
      );
    } catch (failure: unknown) {
      onProblem(reasonOf(failure, "Nothing was changed."));
    } finally {
      setBusy(false);
    }
  };

  const n = preview?.changed ?? 0;
  return (
    <>
      <Button
        variant={marking && primary ? "primary" : "secondary"}
        disabled={ids.length === 0 || locked !== undefined || busy}
        title={locked}
        onClick={() => void ask()}
      >
        {marking ? "Mark as Reviewed" : "Reset Review"}
      </Button>
      <ConfirmDialog
        open={preview !== null}
        title={marking ? `Mark ${count(n)} as reviewed?` : `Put ${count(n)} back as not reviewed?`}
        effect={
          marking
            ? "Each is marked on its own, with its own history entry, and Undo puts them all back."
            : "Each goes back to not reviewed, with its own history entry. You can mark it again."
        }
        confirmVariant="primary"
        canUndo
        confirmLabel={marking ? `Mark ${count(n)}` : `Put back ${count(n)}`}
        onConfirm={() => void confirm()}
        onCancel={() => setPreview(null)}
      >
        {preview ? (
          <BulletList
            label="What this does"
            items={marking ? markLines(preview, noun) : resetLines(preview, noun)}
          />
        ) : null}
      </ConfirmDialog>
    </>
  );
}
