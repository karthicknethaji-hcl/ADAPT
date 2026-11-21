// A3 (AIS-11, AIS-12): named stages with where each stands. FND-17: the state is a word, not only a
// colour. FND-06 does not apply: a stage always has a state.
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { StageList, STAGE_WORDS, type StageItem, type StageStatus } from "./StageList";

const MID_RUN: StageItem[] = [
  { name: "Reading what you wrote", status: "done" },
  { name: "Choosing a way to structure the industry", status: "done" },
  { name: "Building the value chain", status: "done" },
  { name: "Adding capabilities and sub-capabilities", status: "in_progress" },
  { name: "Checking the structure", status: "waiting" },
];

describe("StageList", () => {
  it("A3: the prototype's mid-run list reads Done, Done, Done, In progress, Waiting", () => {
    render(<StageList label="Progress of this run" stages={MID_RUN} />);
    const rows = within(screen.getByRole("list", { name: "Progress of this run" })).getAllByRole(
      "listitem",
    );
    expect(rows).toHaveLength(5);
    expect(rows.map((row) => row.textContent)).toEqual([
      "Reading what you wroteDone",
      "Choosing a way to structure the industryDone",
      "Building the value chainDone",
      "4Adding capabilities and sub-capabilitiesIn progress",
      "5Checking the structureWaiting",
    ]);
  });

  it("A3: a done stage shows a check and no number; the others show their place in the list", () => {
    const { container } = render(<StageList label="Progress" stages={MID_RUN} />);
    const markers = [...container.querySelectorAll("li > span[aria-hidden='true']")];
    expect(markers.map((marker) => marker.textContent)).toEqual(["", "", "", "4", "5"]);
    expect(markers[0]?.querySelector("svg")).not.toBeNull();
  });

  it("A3: every state has its own word, and the words differ from each other", () => {
    const statuses = Object.keys(STAGE_WORDS) as StageStatus[];
    expect(new Set(Object.values(STAGE_WORDS)).size).toBe(statuses.length);
    render(
      <StageList
        label="Every state"
        stages={statuses.map((status) => ({ name: `Stage ${status}`, status }))}
      />,
    );
    for (const status of statuses) {
      expect(screen.getByText(`Stage ${status}`).parentElement).toHaveTextContent(
        STAGE_WORDS[status],
      );
    }
  });

  it("A4: a failed stage says Failed and the stages after it say Not run, not Waiting", () => {
    render(
      <StageList
        label="Progress"
        stages={[
          { name: "Read", status: "done" },
          { name: "Ask", status: "failed" },
          { name: "Check", status: "not_run" },
        ]}
      />,
    );
    const rows = screen.getAllByRole("listitem");
    expect(rows[1]).toHaveTextContent("Failed");
    expect(rows[2]).toHaveTextContent("Not run");
    expect(screen.queryByText("Waiting")).toBeNull();
  });

  it("A3: the list is named for a screen reader and is not itself the live region", () => {
    render(<StageList label="Progress of this run" stages={MID_RUN} />);
    const list = screen.getByRole("list", { name: "Progress of this run" });
    expect(list).not.toHaveAttribute("aria-live");
  });

  it("A3: nothing is announced on the first render", () => {
    const { container } = render(<StageList label="Progress" stages={MID_RUN} />);
    const live = container.querySelector('[aria-live="polite"]');
    expect(live).not.toBeNull();
    expect(live).toHaveTextContent("");
  });

  it("A3: a change is announced with the stage name and its new word, not the word alone", () => {
    const { container, rerender } = render(<StageList label="Progress" stages={MID_RUN} />);
    rerender(
      <StageList
        label="Progress"
        stages={MID_RUN.map((s, i) => {
          if (i === 3) return { ...s, status: "done" as const };
          if (i === 4) return { ...s, status: "in_progress" as const };
          return s;
        })}
      />,
    );
    const live = container.querySelector('[aria-live="polite"]');
    expect(live).toHaveAttribute("aria-atomic", "true");
    expect(live).toHaveTextContent(
      "Adding capabilities and sub-capabilities: Done. Checking the structure: In progress",
    );
  });

  it("A3: a re-render with the same states announces nothing new", () => {
    const { container, rerender } = render(<StageList label="Progress" stages={MID_RUN} />);
    rerender(<StageList label="Progress" stages={MID_RUN.map((s) => ({ ...s }))} />);
    expect(container.querySelector('[aria-live="polite"]')).toHaveTextContent("");
  });

  it("A3: a stage that changes state is reflected on the same row, in the same place", () => {
    const { rerender } = render(<StageList label="Progress" stages={MID_RUN} />);
    const before = screen.getAllByRole("listitem")[3];
    rerender(
      <StageList
        label="Progress"
        stages={MID_RUN.map((s, i) => (i === 3 ? { ...s, status: "done" as const } : s))}
      />,
    );
    expect(screen.getAllByRole("listitem")[3]).toBe(before);
    expect(before).toHaveTextContent("Done");
  });

  it("FND-17: every state passes axe", async () => {
    const statuses = Object.keys(STAGE_WORDS) as StageStatus[];
    const { container } = render(
      <StageList
        label="Every state"
        stages={statuses.map((status) => ({ name: `Stage ${status}`, status }))}
      />,
    );
    await expectNoAxeViolations(container);
  });
});
