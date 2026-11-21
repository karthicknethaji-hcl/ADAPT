// HOM-06, FND-17: progress is never colour only; no record is Not recorded, not an empty bar.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { ProgressBar } from "../ProgressBar/ProgressBar";
import { StatTile } from "../StatTile/StatTile";
import { ProgressStrip } from "./ProgressStrip";

describe("ProgressStrip", () => {
  it("FND-17: each step's state is text for a screen reader, and the strip is a named list", async () => {
    const { container } = render(
      <ProgressStrip
        label="Progress by phase"
        steps={[
          { label: "Frame", state: "done" },
          { label: "Discover", state: "current" },
          { label: "Design and Validate", state: "todo" },
        ]}
      />,
    );
    expect(screen.getByRole("list", { name: "Progress by phase" })).toBeInTheDocument();
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "Frame: Done",
      "Discover: Current",
      "Design and Validate: Not started",
    ]);
    await expectNoAxeViolations(container);
  });
});

describe("ProgressStrip, the supplied state (M2 change request, section 4.3)", () => {
  it("HOM-06, FND-17: a supplied phase says so in words, and differs from done and not started", () => {
    render(
      <ProgressStrip
        label="Progress by phase"
        steps={[
          { label: "Frame", state: "supplied" },
          { label: "Discover", state: "current" },
          { label: "Design and Validate", state: "todo" },
        ]}
      />,
    );
    const items = screen.getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Frame: Supplied (imported), not confirmed",
      "Discover: Current",
      "Design and Validate: Not started",
    ]);
    expect(items[0]).toHaveClass("supplied");
    expect(items[0]).not.toHaveClass("done");
    expect(items[0]).toHaveAttribute("title", "Frame: Supplied (imported), not confirmed");
  });
});

describe("ProgressBar", () => {
  it("is a progress bar with a name and a value", async () => {
    const { container } = render(<ProgressBar label="Pages read" value={40} />);
    const bar = screen.getByRole("progressbar", { name: "Pages read" });
    expect(bar).toHaveAttribute("value", "40");
    expect(bar).toHaveAttribute("max", "100");
    await expectNoAxeViolations(container);
  });

  it("FND-06: with no recorded progress there is no bar, and it says Not recorded", () => {
    render(<ProgressBar label="Pages read" value={null} />);
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(screen.getByText(/Pages read:/)).toHaveTextContent("Pages read: Not recorded");
  });

  it("FND-06: a recorded zero is a real bar at zero", () => {
    render(<ProgressBar label="Pages read" value={0} />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("value", "0");
  });
});

describe("StatTile", () => {
  it("HOM-03 (the component): a count is shown with its label", async () => {
    const { container } = render(<StatTile label="Initiatives" value={3} />);
    expect(screen.getByText("Initiatives")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("HOM-03, FND-06 (the component): no recorded count reads Not recorded, never 0", () => {
    render(<StatTile label="Deliverables Generated" value={null} />);
    expect(screen.getByText("Not recorded")).toBeInTheDocument();
    expect(screen.queryByText("0")).toBeNull();
  });
});
