// FND-03 and FND-07: the phase bar and where the Reference run and Live badges sit.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../test/axe";
import { PhaseBar, type PhaseStatus } from "./PhaseBar";

const STEPS = [
  { label: "Upload", state: "done" as const },
  { label: "Analyse", state: "current" as const },
];

describe("PhaseBar", () => {
  it("FND-03: it shows the title, a status chip and a progress strip, and passes axe", async () => {
    const { container } = render(
      <PhaseBar title="Discover" status="In Progress" steps={STEPS} badge="live" />,
    );
    expect(screen.getByRole("heading", { level: 1, name: "Discover" })).toBeInTheDocument();
    expect(screen.getByText("In Progress")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Progress in Discover" })).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it.each<PhaseStatus>(["Not Started", "In Progress", "Approved"])(
    "FND-03: the %s status is shown in words",
    (status) => {
      render(<PhaseBar title="Frame" status={status} steps={STEPS} badge="reference" />);
      expect(screen.getByText(status)).toBeInTheDocument();
    },
  );

  it("S-F3 (placement): replayed content carries Reference run and never Live", () => {
    render(<PhaseBar title="Frame" status="Approved" steps={STEPS} badge="reference" />);
    expect(screen.getByText("Reference run")).toBeInTheDocument();
    expect(screen.queryByText("Live")).toBeNull();
  });

  it("S-F3 (placement): content made now carries Live and never Reference run", () => {
    render(<PhaseBar title="Frame" status="In Progress" steps={STEPS} badge="live" />);
    expect(screen.getByText("Live")).toBeInTheDocument();
    expect(screen.queryByText("Reference run")).toBeNull();
  });

  it("FND-03: Download appears only where the screen has output, and runs when pressed", async () => {
    const onDownload = vi.fn();
    const { rerender } = render(
      <PhaseBar title="Frame" status="Approved" steps={STEPS} badge="live" />,
    );
    expect(screen.queryByRole("button", { name: /Download/ })).toBeNull();
    rerender(
      <PhaseBar
        title="Frame"
        status="Approved"
        steps={STEPS}
        badge="live"
        onDownload={onDownload}
        downloadLabel="Download Map"
      />,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Download Map" }));
    expect(onDownload).toHaveBeenCalledTimes(1);
  });
});
