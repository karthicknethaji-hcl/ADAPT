// DIS-08, AIS-11, FND-05: a note raised while the analysis runs is a toast that says it is still
// running and closes itself; it is not an amber box in the card. Once the run has ended there are
// none. Synthetic data only.
import { act, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { runningState } from "../../test/discoverFixtures";
import { ToastProvider, TOAST_SECONDS } from "../../ui/Toast/ToastProvider";
import { AnalysisRunning } from "./AnalysisRunning";

const CUT =
  "The reply for X-S1-096-100 was cut off at the output limit. Its pages are asked about again in two smaller calls.";

function view(warnings: string[], status: "running" | "failed" = "running") {
  const base = runningState().run;
  if (base === null) throw new Error("the fixture has no run");
  const run = { ...base, status, warnings };
  return (
    <ToastProvider>
      <AnalysisRunning
        run={run}
        canRetry={status === "failed"}
        onCancel={() => {}}
        onRetry={() => {}}
        onBackToSources={() => {}}
      />
    </ToastProvider>
  );
}

const notifications = () => screen.getByRole("region", { name: "Notifications" });

describe("AnalysisRunning notes", () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("a new note while running is a toast that says it is still running, and the card has no amber box", () => {
    const { rerender } = render(view([]));
    rerender(view([CUT]));
    expect(notifications()).toHaveTextContent(
      "Still running. The answer for S1 pages 96 to 100 was too long and was cut off",
    );
    expect(within(notifications()).getByRole("button", { name: "Dismiss" })).toBeInTheDocument();
    // not drawn in the card as well
    expect(screen.getAllByText(/cut off/)).toHaveLength(1);
  });

  it("the toast closes itself after the usual ten seconds", () => {
    const { rerender } = render(view([]));
    rerender(view([CUT]));
    expect(screen.getByText(/Still running\./)).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(TOAST_SECONDS * 1000 + 100);
    });
    expect(screen.queryByText(/Still running\./)).toBeNull();
  });

  it("a note is raised once, however often the state is read again", () => {
    const { rerender } = render(view([]));
    rerender(view([CUT]));
    rerender(view([CUT]));
    rerender(view([CUT]));
    expect(screen.getAllByText(/Still running\./)).toHaveLength(1);
  });

  it("notes already there when the page opens are not raised again", () => {
    render(view([CUT]));
    expect(screen.queryByText(/Still running\./)).toBeNull();
  });

  it("when the run has ended the card has no amber note and no toast is raised", () => {
    const { rerender } = render(view([]));
    rerender(view([CUT], "failed"));
    expect(screen.queryByText(CUT)).toBeNull();
    expect(screen.queryByText(/cut off/)).toBeNull();
    expect(screen.queryByText(/Still running\./)).toBeNull();
  });
});
