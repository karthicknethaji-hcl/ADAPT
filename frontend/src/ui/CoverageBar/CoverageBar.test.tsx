// DIS-04, DIS-05, FND-06, FND-17: the coverage bar says its numbers in words, draws no bar for what
// is not recorded, and never leaves the hatch as the only sign of pages that cannot be read.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { CoverageBar } from "./CoverageBar";

describe("CoverageBar", () => {
  it("DIS-04: the bar is an image whose name carries the numbers, and axe finds nothing", async () => {
    const { container } = render(
      <CoverageBar
        label="Coverage of S1"
        coverage={{ read_as_text: 34, read_from_images: 5, cannot_be_read: 1 }}
      />,
    );
    expect(
      screen.getByRole("img", {
        name: "Coverage of S1: 34 read as text, 5 read from images, 1 can't be read",
      }),
    ).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("DIS-04: the legend says the three counts in words", () => {
    render(
      <CoverageBar
        size="total"
        legend
        label="Reading coverage across all sources"
        coverage={{ read_as_text: 72, read_from_images: 5, cannot_be_read: 1 }}
      />,
    );
    expect(screen.getByText("72 as text")).toBeInTheDocument();
    expect(screen.getByText("5 from images")).toBeInTheDocument();
    expect(screen.getByText("1 can't be read")).toBeInTheDocument();
  });

  it("DIS-05: a part with no pages is not drawn, and the legend still says 0", () => {
    const { container } = render(
      <CoverageBar
        legend
        label="Coverage of S2"
        coverage={{ read_as_text: 4, read_from_images: 0, cannot_be_read: 0 }}
      />,
    );
    expect(container.querySelectorAll("[role=img] > div")).toHaveLength(1);
    expect(screen.getByText("0 from images")).toBeInTheDocument();
  });

  it("FND-06: a source with no recorded coverage says Not recorded and draws no bar", () => {
    render(<CoverageBar label="Coverage of S3" coverage={null} />);
    expect(screen.getByText("Not recorded")).toBeInTheDocument();
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("FND-06: zero pages is said as No pages, not drawn as an empty bar", () => {
    render(
      <CoverageBar
        label="Coverage of S4"
        coverage={{ read_as_text: 0, read_from_images: 0, cannot_be_read: 0 }}
      />,
    );
    expect(screen.getByText("No pages")).toBeInTheDocument();
    expect(screen.queryByRole("img")).toBeNull();
  });
});
