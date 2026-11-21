// DIS-10, R14, FND-17: a badge is always words (an open item shows its id, a handover H1), never
// colour alone.
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { StepBadge, badgeWords, type StepBadgeSpec } from "./StepBadge";

const KINDS: [StepBadgeSpec, string, string][] = [
  [{ kind: "open-item", id: "U-05" }, "Open item U-05", "U-05"],
  [{ kind: "handover", label: "H1" }, "Handover H1", "H1"],
  [{ kind: "review" }, "Review", "Review"],
  [{ kind: "edited" }, "Edited", "Edited"],
  [{ kind: "rejected" }, "Rejected", "Rejected"],
  [{ kind: "to-check" }, "To check", "To check"],
];

describe("DIS-10, R14: step badges are words", () => {
  it.each(KINDS)("R14: %j reads %s and shows %s", (badge, words, shown) => {
    const { container } = render(<StepBadge badge={badge} />);
    expect(badgeWords(badge)).toBe(words);
    expect(container).toHaveTextContent(words);
    // what is drawn is the short form; the rest is for a screen reader
    const hidden = container.querySelector(".visually-hidden")?.textContent ?? "";
    expect(container.textContent?.replace(hidden, "")).toBe(shown);
  });

  it("R14: every kind has a distinct text, so no two rest on colour to be told apart", () => {
    expect(new Set(KINDS.map(([, words]) => words)).size).toBe(KINDS.length);
  });

  it("R13: a dimmed badge keeps its words and takes the dimmed look", () => {
    const { container } = render(<StepBadge badge={{ kind: "review" }} dimmed />);
    expect(container).toHaveTextContent("Review");
    expect(container.firstElementChild?.className).toContain("dimmed");
    expect(container.firstElementChild?.className).not.toContain("review");
  });

  it("FND-17: every kind passes axe", async () => {
    const { container } = render(
      <div>
        {KINDS.map(([badge, words]) => (
          <StepBadge key={words} badge={badge} />
        ))}
      </div>,
    );
    await expectNoAxeViolations(container);
  });
});
