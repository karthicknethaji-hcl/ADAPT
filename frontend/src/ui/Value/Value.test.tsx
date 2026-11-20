// S-F2 (FND-06): "Given a field has no recorded value, when the screen renders, then it shows
// Not recorded, and it does not show 0, 0% or an example value."
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { NOT_RECORDED, Value, formatValue, isRecorded } from "./Value";

describe("S-F2 honest blanks", () => {
  it.each([null, undefined, "", "   ", Number.NaN, Number.POSITIVE_INFINITY])(
    "S-F2: %s renders Not recorded",
    (value) => {
      const { container } = render(<Value value={value} />);
      expect(container).toHaveTextContent(NOT_RECORDED);
      expect(container).not.toHaveTextContent("0");
      expect(container).not.toHaveTextContent("—");
      expect(container).not.toHaveTextContent("-");
    },
  );

  it("S-F2: a recorded zero is a value and is shown as 0", () => {
    const { container } = render(<Value value={0} />);
    expect(container).toHaveTextContent("0");
    expect(container).not.toHaveTextContent(NOT_RECORDED);
  });

  it("S-F2: recorded text and numbers are shown as they are", () => {
    expect(render(<Value value="Chemicals" />).container).toHaveTextContent("Chemicals");
    expect(render(<Value value={42} />).container).toHaveTextContent("42");
    expect(render(<Value value={false} />).container).toHaveTextContent("false");
  });

  it("S-F2: formatValue gives the same answers for places that cannot render a component", () => {
    expect(formatValue(null)).toBe("Not recorded");
    expect(formatValue(undefined)).toBe("Not recorded");
    expect(formatValue("")).toBe("Not recorded");
    expect(formatValue(0)).toBe("0");
    expect(formatValue("x")).toBe("x");
  });

  it("isRecorded agrees with Value", () => {
    expect(isRecorded(null)).toBe(false);
    expect(isRecorded(0)).toBe(true);
    expect(isRecorded("a")).toBe(true);
    expect(isRecorded(Number.NaN)).toBe(false);
  });
});
