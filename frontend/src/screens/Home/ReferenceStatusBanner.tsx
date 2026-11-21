// The state of the reference data load, in words (spec 10 section 5.5): named steps while it loads,
// and for a file that is missing, changed or unreadable, what failed and where to place the file.
// A load that finished, or never ran, shows nothing here; an incomplete one is said on its card.
import type { ReferenceStatus } from "../../api/client";
import { Banner } from "../../ui";

export function ReferenceStatusBanner({ status }: { status: ReferenceStatus }) {
  switch (status.state) {
    case "loading":
      return (
        <Banner variant="info" title="Loading the SWIFT PTW reference data">
          {status.step !== null && status.steps_total > 0
            ? `Step ${status.steps_done + 1} of ${status.steps_total}: ${status.step}.`
            : "Starting."}
        </Banner>
      );
    case "busy":
      return (
        <Banner variant="info" title="The reference data is loading">
          Another start of the app is loading it. It appears here when that finishes.
        </Banner>
      );
    case "file_missing":
      return (
        <Banner variant="warning" title="The reference file was not found">
          {status.message ??
            "Place the reference file in the demo data folder and restart the app."}
        </Banner>
      );
    case "failed":
      return (
        <Banner variant="error" title="The reference data could not be loaded">
          {status.message ?? "Nothing was created. Restart the app."}
        </Banner>
      );
    case "idle":
    case "loaded":
    case "incomplete":
      return null;
  }
}
