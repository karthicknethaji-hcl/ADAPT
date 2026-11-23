// S-F1 (FND-03): the phase header. S-F3 (FND-07): where the Reference run and Live badges sit, and
// that an imported map carries neither. F1, F5: the Frame header at its three moments. UIR-04: the
// header carries no status chip (it sits beside the artefact heading).
import { render, screen } from "@testing-library/react";
import type { ComponentProps } from "react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../test/axe";
import { Button, type StepNavStep } from "../ui";
import { PhaseBar } from "./PhaseBar";

const DESCRIBE: StepNavStep[] = [
  { label: "Describe", state: "current" },
  { label: "Generate", state: "upcoming" },
  { label: "Review and Confirm", state: "upcoming" },
];
const ALL_DONE: StepNavStep[] = [
  { label: "Describe", state: "done", onSelect: () => undefined },
  { label: "Generate", state: "done", onSelect: () => undefined },
  { label: "Review and Confirm", state: "done", onSelect: () => undefined },
];

function bar(overrides: Partial<ComponentProps<typeof PhaseBar>> = {}) {
  return <PhaseBar title="Frame" steps={DESCRIBE} stepsLabel="Steps in Frame" {...overrides} />;
}

describe("PhaseBar", () => {
  it("S-F1, FND-03: it shows the title as the page heading and the steps, and passes axe", async () => {
    const { container } = render(bar({ badge: "live" }));
    expect(screen.getByRole("heading", { level: 1, name: "Frame" })).toBeInTheDocument();
    expect(screen.queryByText("In Progress")).toBeNull();
    expect(screen.getByRole("navigation", { name: "Steps in Frame" })).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("S-F1, FND-03: the title, the badge, the steps and the actions are in that order, in one row", () => {
    const { container } = render(bar({ badge: "reference", actions: <Button>Download</Button> }));
    const header = container.querySelector("header");
    expect(header?.children).toHaveLength(3); // title group, steps, actions
    const text = header?.textContent ?? "";
    const positions = ["Frame", "Reference run", "Describe", "Download"].map((word) =>
      text.indexOf(word),
    );
    expect(positions).toEqual([...positions].sort((a, b) => a - b));
    expect(positions.every((position) => position >= 0)).toBe(true);
  });

  it("S-F1: the progress strip of the old header is gone, and the steps are the phase's own", () => {
    render(bar());
    expect(screen.queryByRole("list", { name: /Progress in/ })).toBeNull();
    const steps = screen.getAllByRole("listitem");
    expect(steps.map((step) => step.textContent)).toEqual([
      "Describe: current",
      "Generate: not reached yet",
      "Review and Confirm: not reached yet",
    ]);
    expect(screen.getByRole("listitem", { current: "step" })).toHaveTextContent("Describe");
  });

  it("UIR-04, FND-03: the header has no status chip: the title group holds the heading and nothing else but a badge", () => {
    const { container } = render(bar());
    const group = container.querySelector("header")?.firstElementChild;
    expect(group?.children).toHaveLength(1);
    expect(group?.textContent).toBe("Frame");
  });

  it("S-F3, FND-07: replayed content carries Reference run and never Live", () => {
    render(bar({ badge: "reference" }));
    expect(screen.getByText("Reference run")).toBeInTheDocument();
    expect(screen.queryByText("Live")).toBeNull();
  });

  it("S-F3, FND-07 (M9 ruling, reverses the removal on request): content made now carries Live, never Reference run", () => {
    render(bar({ badge: "live" }));
    expect(screen.getByText("Live")).toBeInTheDocument();
    expect(screen.queryByText("Reference run")).toBeNull();
  });

  it("S-F3: the live flag draws Live where no badge is given", () => {
    render(bar({ live: true }));
    expect(screen.getByText("Live")).toBeInTheDocument();
    expect(screen.queryByText("Reference run")).toBeNull();
  });

  it("S-F3, REF-09: a reference initiative with live runs carries both badges, each once", () => {
    render(bar({ badge: "reference", live: true }));
    expect(screen.getAllByText("Reference run")).toHaveLength(1);
    expect(screen.getAllByText("Live")).toHaveLength(1);
  });

  it("S-F3: no live flag and no badge draws neither", () => {
    render(bar({ live: false }));
    expect(screen.queryByText("Live")).toBeNull();
    expect(screen.queryByText("Reference run")).toBeNull();
  });

  it("S-F3, FND-07, FRM-07: an imported map carries neither badge, because it is neither replayed nor made now", () => {
    render(bar());
    expect(screen.queryByText("Live")).toBeNull();
    expect(screen.queryByText("Reference run")).toBeNull();
  });

  it("F5: the confirmed header has every step done and the Download control at the right", () => {
    render(
      bar({
        steps: ALL_DONE,
        badge: "live",
        actions: (
          <Button variant="secondary" aria-haspopup="menu">
            Download
          </Button>
        ),
      }),
    );
    expect(document.querySelectorAll("[aria-current]")).toHaveLength(0);
    expect(screen.getAllByRole("button", { name: /: done$/ })).toHaveLength(3);
    expect(screen.getByRole("button", { name: "Download" })).toBeInTheDocument();
  });

  it("S-F1: with no actions nothing is drawn at the right", () => {
    const { container } = render(bar());
    expect(container.querySelector("header")?.children).toHaveLength(2);
    expect(screen.queryByRole("button")).toBeNull();
  });
});
