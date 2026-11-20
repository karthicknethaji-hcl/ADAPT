// FND-06: progress that is not recorded says Not recorded and draws no bar. NaN is not a recorded
// value either; it used to draw an endless "busy" bar.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ProgressBar } from "./ProgressBar";

describe("ProgressBar", () => {
  it("draws a bar for a recorded value", () => {
    render(<ProgressBar label="Pages read" value={40} />);
    const bar = screen.getByRole("progressbar", { name: "Pages read" });
    expect(bar).toHaveAttribute("value", "40");
  });

  it.each([null, Number.NaN, Number.POSITIVE_INFINITY])(
    "FND-06: %s is not a recorded value: no bar, and it says Not recorded",
    (value) => {
      render(<ProgressBar label="Pages read" value={value} />);
      expect(screen.queryByRole("progressbar")).toBeNull();
      expect(screen.getByText("Not recorded")).toBeInTheDocument();
    },
  );

  it("zero is a recorded value, not a missing one", () => {
    render(<ProgressBar label="Pages read" value={0} />);
    expect(screen.getByRole("progressbar", { name: "Pages read" })).toHaveAttribute("value", "0");
    expect(screen.queryByText("Not recorded")).toBeNull();
  });
});
