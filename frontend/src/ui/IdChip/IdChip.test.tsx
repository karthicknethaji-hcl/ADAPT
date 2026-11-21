// S-F8 (FND-20, FND-23): IdChip is the one id label of a side panel. F4: it carries the node number.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { IdChip } from "./IdChip";

describe("IdChip", () => {
  it("S-F8, F4: it shows the identifier as text", () => {
    render(<IdChip>1.1.2</IdChip>);
    expect(screen.getByText("1.1.2")).toBeInTheDocument();
  });

  it("S-F8: it is not a control and carries no role of its own", () => {
    render(<IdChip>1.1</IdChip>);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText("1.1").tagName).toBe("SPAN");
  });

  it("S-F8, FND-17: it passes axe", async () => {
    const { container } = render(<IdChip>1.1</IdChip>);
    await expectNoAxeViolations(container);
  });
});
