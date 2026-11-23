// UIR-04: the artefact title with its status chip beside it.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { ArtefactTitle } from "./ArtefactTitle";

describe("ArtefactTitle", () => {
  it("UIR-04: the heading, the chip and the line after it are in that order and pass axe", async () => {
    const { container } = render(
      <ArtefactTitle title="Capability Map" status="Baseline Version 0.1">
        7 groups, 22 capabilities
      </ArtefactTitle>,
    );
    const heading = screen.getByRole("heading", { level: 2, name: "Capability Map" });
    const chip = screen.getByText("Baseline Version 0.1");
    const line = screen.getByText("7 groups, 22 capabilities");
    expect(heading.compareDocumentPosition(chip) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(chip.compareDocumentPosition(line) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await expectNoAxeViolations(container);
  });

  it("UIR-04: the chip is purple unless it is told green", () => {
    const { rerender } = render(<ArtefactTitle title="Process Map" status="Version 0.2, Draft" />);
    expect(screen.getByText("Version 0.2, Draft").className).toContain("purple");
    rerender(<ArtefactTitle title="Process Map" status="Approved" statusVariant="green" />);
    expect(screen.getByText("Approved").className).toContain("green");
  });

  it("UIR-04: with no status, or an empty one, no chip is drawn", () => {
    const { container, rerender } = render(<ArtefactTitle title="Capability Map" />);
    expect(container.textContent).toBe("Capability Map");
    rerender(<ArtefactTitle title="Capability Map" status="" />);
    expect(container.textContent).toBe("Capability Map");
  });
});
