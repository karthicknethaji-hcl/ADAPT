// DIS-15, FND-11 (what was done to a step stays visible, and an edit keeps the original): each entry
// says what was done, who, when, the note, and for an edit what changed from what to what.
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { HistoryList } from "./HistoryList";

describe("HistoryList", () => {
  it("FND-11: an entry names the action, who and when, the reason, and each field before and after", async () => {
    const { container } = render(
      <HistoryList
        label="History of SY-01"
        items={[
          {
            action: "Edited",
            who: "You",
            when: "22 Nov 2026, 14:05 UTC",
            at: "2026-11-22T14:05:00.000Z",
            note: "The source says the manager approves.",
            noteLabel: "Reason",
            changes: [{ field: "Role", before: "Clerk", after: "Manager" }],
          },
          {
            action: "Accepted",
            who: "You",
            when: "22 Nov 2026, 14:06 UTC",
            at: "2026-11-22T14:06:00.000Z",
          },
        ]}
      />,
    );
    const items = within(screen.getByRole("list", { name: "History of SY-01" })).getAllByRole(
      "listitem",
      { hidden: false },
    );
    const first = items[0] as HTMLElement;
    expect(first).toHaveTextContent("Edited by You, 22 Nov 2026, 14:05 UTC");
    expect(first).toHaveTextContent("Reason: The source says the manager approves.");
    expect(first).toHaveTextContent("Role: was Clerk, now Manager");
    expect(screen.getByText("22 Nov 2026, 14:05 UTC")).toHaveAttribute(
      "datetime",
      "2026-11-22T14:05:00.000Z",
    );
    expect(
      items.some((item) => item.textContent === "Accepted by You, 22 Nov 2026, 14:06 UTC"),
    ).toBe(true);
    await expectNoAxeViolations(container);
  });

  it("a note with no label is called a note, and an empty note or change list draws nothing", () => {
    render(
      <HistoryList
        label="History"
        items={[
          {
            action: "Comment",
            who: "You",
            when: "x",
            at: "2026-11-22T14:05:00.000Z",
            note: "A comment.",
            changes: [],
          },
          { action: "Reset", who: "You", when: "y", at: "2026-11-22T14:06:00.000Z", note: "" },
        ]}
      />,
    );
    expect(screen.getByText("Note: A comment.")).toBeInTheDocument();
    expect(screen.queryByText(/^Note: $/)).toBeNull();
    expect(screen.queryAllByRole("list")).toHaveLength(1);
  });
});
