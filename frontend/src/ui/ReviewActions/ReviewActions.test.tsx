// FND-11 (display): the buttons mirror the review rules in app/services/review.py. Display only.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { ReviewActions, type ReviewState } from "./ReviewActions";

const button = (name: string) => screen.queryByRole("button", { name });

describe("ReviewActions", () => {
  it("S-F5 (display): a unit not yet reviewed offers Accept, Edit, Reject and Comment, not Reset", async () => {
    const { container } = render(<ReviewActions review="not_reviewed" />);
    expect(screen.getByRole("group", { name: "Review actions" })).toBeInTheDocument();
    for (const name of ["Accept", "Edit", "Reject", "Comment"]) expect(button(name)).toBeEnabled();
    expect(button("Reset Review")).toBeNull();
    expect(screen.getByText("Not reviewed")).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it.each<[ReviewState, string]>([
    ["accepted", "Accepted"],
    ["edited", "Edited"],
    ["rejected", "Rejected"],
  ])("a %s unit offers Reset Review and says %s in words", (review, label) => {
    render(<ReviewActions review={review} />);
    expect(button("Reset Review")).toBeEnabled();
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it("an accepted unit cannot be accepted again, and a rejected one cannot be rejected again", () => {
    const { rerender } = render(<ReviewActions review="accepted" />);
    expect(button("Accept")).toBeDisabled();
    expect(button("Reject")).toBeEnabled();
    rerender(<ReviewActions review="rejected" />);
    expect(button("Reject")).toBeDisabled();
    expect(button("Accept")).toBeEnabled();
  });

  it("FND-10: a unit a verifier rejected can be neither accepted nor edited, and the screen says why", () => {
    render(<ReviewActions review="not_reviewed" failedVerifier />);
    expect(button("Accept")).toBeDisabled();
    expect(button("Edit")).toBeDisabled();
    expect(button("Reject")).toBeEnabled();
    expect(button("Comment")).toBeEnabled();
    expect(screen.getByText(/rejected, not repaired/)).toBeInTheDocument();
  });

  it("each button calls its callback, and with no callback it does nothing", async () => {
    const user = userEvent.setup();
    const handlers = {
      onAccept: vi.fn(),
      onEdit: vi.fn(),
      onReject: vi.fn(),
      onReset: vi.fn(),
      onComment: vi.fn(),
    };
    const { rerender } = render(<ReviewActions review="edited" {...handlers} />);
    for (const name of ["Accept", "Edit", "Reject", "Reset Review", "Comment"]) {
      await user.click(screen.getByRole("button", { name }));
    }
    for (const handler of Object.values(handlers)) expect(handler).toHaveBeenCalledTimes(1);
    rerender(<ReviewActions review="edited" />);
    await user.click(screen.getByRole("button", { name: "Accept" }));
  });

  it("FND-17: with a unit label the group and every button name the unit, for a page of hundreds", () => {
    render(<ReviewActions review="accepted" unitLabel="STEP-0042 Request a permit" />);
    expect(
      screen.getByRole("group", { name: "Review actions for STEP-0042 Request a permit" }),
    ).toBeInTheDocument();
    for (const name of [
      "Edit STEP-0042 Request a permit",
      "Reject STEP-0042 Request a permit",
      "Reset Review of STEP-0042 Request a permit",
      "Comment on STEP-0042 Request a permit",
    ]) {
      expect(screen.getByRole("button", { name }), name).toBeInTheDocument();
    }
  });

  it("DIS-16: a rejected step that can be restored offers Restore in place of Reject", async () => {
    const onRestore = vi.fn();
    render(
      <ReviewActions review="rejected" canRestore showComment={false} onRestore={onRestore} />,
    );
    expect(button("Reject")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Restore" }));
    expect(onRestore).toHaveBeenCalledOnce();
    expect(button("Comment")).toBeNull();
  });

  it("DIS-37: a locked group switches every action off and says why", () => {
    render(<ReviewActions review="accepted" locked="Version 0.1 is frozen." />);
    for (const name of ["Accept", "Edit", "Reject", "Reset Review"]) {
      expect(button(name)).toBeDisabled();
    }
    expect(screen.getByText("Version 0.1 is frozen.")).toBeInTheDocument();
  });

  it("the screen can switch Accept and Edit off with what it knows, and add chips after the state", () => {
    render(
      <ReviewActions
        review="not_reviewed"
        canAccept={false}
        canEdit={false}
        labelled={false}
        flags={<span>Image Page to Check</span>}
      />,
    );
    expect(button("Accept")).toBeDisabled();
    expect(button("Edit")).toBeDisabled();
    expect(screen.queryByText("Review:")).toBeNull();
    expect(screen.getByText("Image Page to Check")).toBeInTheDocument();
  });
});
