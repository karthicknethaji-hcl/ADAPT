// A3 (AIS-11, AIS-12): progress, counts, Cancel. A4 (AIS-13, AIS-14): a failure names what failed
// and what was kept, and offers Retry only when it makes sense. FND-07: the badge. FND-06: a count
// that is not known says "Not recorded". The states the prototype does not draw are tested here
// too; they are proposed, not approved.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import type { StageItem } from "../StageList/StageList";
import { RunCard, type RunCardStatus } from "./RunCard";

const MID_RUN: StageItem[] = [
  { name: "Reading what you wrote", status: "done" },
  { name: "Adding capabilities", status: "in_progress" },
  { name: "Checking the structure", status: "waiting" },
];
const DETAIL = "The map is built in stages, then checked.";

function card(props: Partial<Parameters<typeof RunCard>[0]> = {}) {
  return (
    <RunCard
      title="Generating Your Capability Map"
      detail={DETAIL}
      mode="live"
      status="running"
      stages={MID_RUN}
      onCancel={() => {}}
      {...props}
    />
  );
}

describe("RunCard", () => {
  it("A3: it is a region named by its title, with the stages and Cancel, as the prototype draws it", () => {
    render(card());
    const region = screen.getByRole("region", { name: "Generating Your Capability Map" });
    expect(region).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent(
      "Generating Your Capability Map",
    );
    expect(screen.getByRole("list", { name: "Progress of this run" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Cancel" })).toBeEnabled();
  });

  it("A3: Cancel calls the handler once", async () => {
    const onCancel = vi.fn();
    render(card({ onCancel }));
    await userEvent.setup().click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("FND-07 (changed on request): a live run carries no chip, and never the Reference run badge", () => {
    render(card({ mode: "live" }));
    expect(screen.queryByText("Live")).toBeNull();
    expect(screen.queryByText("Reference run")).toBeNull();
  });

  it("FND-07, AIS-14: a replay carries the Reference run badge and never the Live badge", () => {
    render(card({ mode: "reference" }));
    expect(screen.getByText("Reference run")).toBeInTheDocument();
    expect(screen.queryByText("Live")).toBeNull();
  });

  it("A4: only a replay says it is replaying a recorded run; a live run does not (non-negotiable 4)", () => {
    const { rerender } = render(card({ mode: "reference" }));
    expect(screen.getByText(`Replaying a recorded run. ${DETAIL}`)).toBeInTheDocument();
    rerender(card({ mode: "live" }));
    expect(screen.getByText(DETAIL)).toBeInTheDocument();
    expect(screen.queryByText(/Replaying a recorded run/)).toBeNull();
  });

  it("FND-06: counts that are not known say Not recorded, and a recorded zero says 0", () => {
    const { rerender } = render(
      card({ counts: { proposed: null, verified: null, rejected: null } }),
    );
    const group = screen.getByRole("group", { name: "Units counted by the verifiers" });
    expect(group.textContent?.match(/Not recorded/g)).toHaveLength(3);
    expect(group).not.toHaveTextContent(/: 0/);
    rerender(card({ counts: { proposed: 3, verified: 0, rejected: 3 } }));
    expect(screen.getByRole("group", { name: "Units counted by the verifiers" })).toHaveTextContent(
      "Proposed: 3Verified: 0Rejected: 3",
    );
  });

  it("A3: a run that counts nothing shows no counts at all", () => {
    render(card());
    expect(screen.queryByRole("group", { name: "Units counted by the verifiers" })).toBeNull();
  });

  it("A3: a warning from the run is shown, for example that every unit was rejected", () => {
    render(card({ status: "completed", warnings: ["Every unit was rejected, so none was kept."] }));
    expect(screen.getByRole("status")).toHaveTextContent("Every unit was rejected");
  });

  it("A3: Cancelling disables the button and says it stops at the next safe point", () => {
    render(card({ status: "cancelling" }));
    expect(screen.getByRole("button", { name: "Cancelling…" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
    expect(screen.getByText(/next safe point/)).toBeInTheDocument();
  });

  it("A3: a finished run has no Cancel button", () => {
    for (const status of ["completed", "partial", "failed", "cancelled"] as RunCardStatus[]) {
      const { unmount } = render(
        card({ status, error: { message: "x", kept: "y", retryable: true } }),
      );
      expect(screen.queryByRole("button", { name: /Cancel/ }), status).toBeNull();
      unmount();
    }
  });

  it("A4: a failure names what failed and what was kept, and offers Retry when it makes sense", async () => {
    const onRetry = vi.fn();
    render(
      card({
        status: "failed",
        error: {
          message: "No reply within the configured time.",
          kept: "12 verified unit(s) were kept.",
          retryable: true,
        },
        onRetry,
        stages: [
          { name: "Read", status: "done" },
          { name: "Ask", status: "failed" },
          { name: "Check", status: "not_run" },
        ],
      }),
    );
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("This run failed");
    expect(alert).toHaveTextContent("No reply within the configured time.");
    expect(alert).toHaveTextContent("12 verified unit(s) were kept.");
    await userEvent.setup().click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("A4, AIS-13: a failure a repeat may not fix still offers Retry, and says so", async () => {
    const onRetry = vi.fn();
    render(
      card({
        status: "failed",
        error: {
          message: "The API rejected the credentials.",
          kept: "No unit was kept.",
          retryable: false,
        },
        onRetry,
      }),
    );
    expect(screen.getByRole("alert")).toHaveTextContent(
      "A repeat may fail the same way until the cause is fixed.",
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("A4: a failure a repeat is likely to fix does not add the warning", () => {
    render(
      card({
        status: "failed",
        error: { message: "No reply.", kept: "No unit was kept.", retryable: true },
        onRetry: () => {},
      }),
    );
    expect(screen.getByRole("alert")).not.toHaveTextContent("A repeat may fail");
  });

  it("A4: with no Retry handler given, no Retry button is drawn", () => {
    render(
      card({
        status: "failed",
        error: { message: "No reply.", kept: "No unit was kept.", retryable: true },
      }),
    );
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
  });

  it("A4, AIS-14: the way to the loaded data is Open reference data, never Use Reference run", async () => {
    const onOpenReference = vi.fn();
    render(
      card({
        status: "failed",
        error: { message: "No reply.", kept: "No unit was kept.", retryable: true },
        onRetry: () => {},
        onOpenReference,
      }),
    );
    expect(screen.queryByRole("button", { name: /Use Reference run/i })).toBeNull();
    await userEvent.setup().click(screen.getByRole("button", { name: "Open reference data" }));
    expect(onOpenReference).toHaveBeenCalledTimes(1);
  });

  it("A4: with no way to the reference data given, the button is not shown", () => {
    render(
      card({
        status: "failed",
        error: { message: "No reply.", kept: "No unit was kept.", retryable: true },
        onRetry: () => {},
      }),
    );
    expect(screen.queryByRole("button", { name: "Open reference data" })).toBeNull();
  });

  it("A3: a run stopped after units were kept says it is partial and what was kept", () => {
    render(card({ status: "partial", keptText: "12 verified unit(s) were kept." }));
    expect(screen.getByRole("status")).toHaveTextContent("this result is partial");
    expect(screen.getByRole("status")).toHaveTextContent("12 verified unit(s) were kept.");
  });

  it("A3: a run stopped with nothing kept says so and does not call itself partial", () => {
    render(card({ status: "cancelled" }));
    expect(screen.getByRole("status")).toHaveTextContent("Stopped by you");
    expect(screen.getByRole("status")).toHaveTextContent("Nothing was kept.");
    expect(screen.queryByText(/partial/)).toBeNull();
  });

  it("FND-17: every state passes axe", async () => {
    const error = { message: "No reply.", kept: "No unit was kept.", retryable: true };
    const states: Partial<Parameters<typeof RunCard>[0]>[] = [
      {},
      { mode: "reference" },
      { counts: { proposed: null, verified: null, rejected: null } },
      { status: "cancelling" },
      { status: "failed", error, onRetry: () => {}, onOpenReference: () => {} },
      { status: "partial", keptText: "3 verified unit(s) were kept." },
      { status: "cancelled" },
      { status: "completed", warnings: ["Every unit was rejected, so none was kept."] },
    ];
    for (const state of states) {
      const { container, unmount } = render(card(state));
      await expectNoAxeViolations(container);
      unmount();
    }
  });
});

describe("RunCard, found by the code review", () => {
  it("A4: a failed run with no reason still says it failed, and never shows nothing", () => {
    render(
      <RunCard
        title="Generating Your Capability Map"
        detail="The map is built in stages, then checked."
        mode="live"
        status="failed"
        stages={[{ name: "Ask", status: "failed" }]}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("This run failed");
    expect(screen.getByRole("alert")).toHaveTextContent("No reason was recorded");
  });
});

describe("RunCard, Cancel keeps its place", () => {
  it("A3, FND-17: pressing Cancel leaves focus on the same button, which now reads Cancelling", async () => {
    const onCancel = vi.fn();
    const props = {
      title: "Generating Your Capability Map",
      detail: "The map is built in stages, then checked.",
      mode: "live" as const,
      stages: [{ name: "Ask", status: "in_progress" as const }],
      onCancel,
    };
    const { rerender } = render(<RunCard {...props} status="running" />);
    const button = screen.getByRole("button", { name: "Cancel" });
    button.focus();
    await userEvent.setup().keyboard("{Enter}");
    expect(onCancel).toHaveBeenCalledTimes(1);
    rerender(<RunCard {...props} status="cancelling" />);
    const same = screen.getByRole("button", { name: "Cancelling…" });
    expect(same).toBe(button);
    expect(same).toHaveFocus();
    expect(same).toHaveAttribute("aria-disabled", "true");
  });

  it("A3: a second press while Cancelling asks nothing more of the run", async () => {
    const onCancel = vi.fn();
    render(
      <RunCard
        title="Generating"
        detail="d"
        mode="live"
        status="cancelling"
        stages={[{ name: "Ask", status: "in_progress" }]}
        onCancel={onCancel}
      />,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Cancelling…" }));
    expect(onCancel).not.toHaveBeenCalled();
  });

  it("A3: the status region is in the page before the words arrive, so they are announced", () => {
    const props = {
      title: "Generating",
      detail: "d",
      mode: "live" as const,
      stages: [{ name: "Ask", status: "in_progress" as const }],
      onCancel: () => {},
    };
    const { rerender } = render(<RunCard {...props} status="running" />);
    const region = screen.getByRole("status");
    expect(region).toBeEmptyDOMElement();
    rerender(<RunCard {...props} status="cancelling" />);
    expect(screen.getByRole("status")).toBe(region);
    expect(region).toHaveTextContent("next safe point");
  });
});
