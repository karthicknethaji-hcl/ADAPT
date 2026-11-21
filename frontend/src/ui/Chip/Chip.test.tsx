// FND-07, FND-08: the three badges. Spec 01 section 5.3: a chip is never colour only.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Badge, type BadgeKind } from "../Badge/Badge";
import { Chip, type ChipVariant } from "./Chip";

const VARIANTS: ChipVariant[] = ["green", "amber", "red", "blue", "purple", "neutral"];

describe("Chip", () => {
  it.each(VARIANTS)("FND-17: the %s chip carries its meaning in text", async (variant) => {
    const { container } = render(<Chip variant={variant}>Label for {variant}</Chip>);
    expect(screen.getByText(`Label for ${variant}`)).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });
});

describe("Badge", () => {
  const expected: [BadgeKind, string][] = [
    ["reference", "Reference run"],
    ["live", "Live"],
    ["illustrative", "Illustrative"],
  ];

  it.each(expected)("FND-07, FND-08: the %s badge reads %s", (kind, label) => {
    render(<Badge kind={kind} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it("FND-07: Reference run and Live are different words, never one badge for both", () => {
    const { rerender } = render(<Badge kind="reference" />);
    expect(screen.queryByText("Live")).toBeNull();
    rerender(<Badge kind="live" />);
    expect(screen.queryByText("Reference run")).toBeNull();
  });

  it("FND-07: Reference run is the purple (AI or reference) chip, Live the blue one, Illustrative the amber one", () => {
    const { rerender } = render(<Badge kind="reference" />);
    expect(screen.getByText("Reference run").className).toContain("purple");
    rerender(<Badge kind="live" />);
    expect(screen.getByText("Live").className).toContain("blue");
    rerender(<Badge kind="illustrative" />);
    expect(screen.getByText("Illustrative").className).toContain("amber");
  });
});
