// DIS-15 (the Source Text and Evidence of a step in the Details panel): a passage from a source
// document, shown as text, with a mark that is more than a colour.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { QuoteBox } from "./QuoteBox";

describe("QuoteBox", () => {
  it("DIS-15: a highlighted passage is a mark, and the text is only ever text", async () => {
    const { container } = render(
      <QuoteBox highlight>{'The clerk <b>logs</b> it. <script>alert("x")</script>'}</QuoteBox>,
    );
    const mark = container.querySelector("mark");
    expect(mark).not.toBeNull();
    // document content is data: the tags are shown as written, never parsed
    expect(mark?.textContent).toBe('The clerk <b>logs</b> it. <script>alert("x")</script>');
    expect(container.querySelector("b, script")).toBeNull();
    await expectNoAxeViolations(container);
  });

  it("DIS-17: Evidence puts the passage in quotation marks", () => {
    render(<QuoteBox quoted>Sign the form</QuoteBox>);
    expect(screen.getByText(/Sign the form/)).toHaveTextContent("“Sign the form”");
  });

  it("a plain box carries whatever it is given (a step a person added has no passage)", () => {
    const { container } = render(
      <QuoteBox>
        <span>Not stated in source.</span>
      </QuoteBox>,
    );
    expect(screen.getByText("Not stated in source.")).toBeInTheDocument();
    expect(container.querySelector("mark")).toBeNull();
  });
});
