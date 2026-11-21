// S-F8 (FND-20, FND-23): SectionLabel is the one section heading of a side panel. F4: the details of
// a node are grouped under Where It Sits and Status and Basis. FND-17: it is a real heading.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { SectionLabel } from "./SectionLabel";

describe("SectionLabel", () => {
  it("S-F8, F4: it is a level-three heading with the words it is given", () => {
    render(<SectionLabel>Where It Sits</SectionLabel>);
    expect(screen.getByRole("heading", { level: 3, name: "Where It Sits" })).toBeInTheDocument();
  });

  it("S-F8: the first label has no rule above it; a later one does", () => {
    render(
      <>
        <SectionLabel first>Where It Sits</SectionLabel>
        <SectionLabel>Status and Basis</SectionLabel>
      </>,
    );
    expect(screen.getByRole("heading", { name: "Where It Sits" }).className).toContain("first");
    expect(screen.getByRole("heading", { name: "Status and Basis" }).className).not.toContain(
      "first",
    );
  });

  it("S-F8, FND-17: it passes axe", async () => {
    const { container } = render(
      <>
        <h2>Panel</h2>
        <SectionLabel first>Where It Sits</SectionLabel>
      </>,
    );
    await expectNoAxeViolations(container);
  });
});
