// S-F8 (the library): a multi-line box that wears the same label, hint and error as the other
// controls. F1 (the New Initiative form): "What the Exercise Is About" and "Anything Else" are
// labelled text areas.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Field } from "../Field/Field";
import { TextArea } from "./TextArea";

function Controlled() {
  const [text, setText] = useState("");
  return (
    <Field label="What the Exercise Is About" required>
      {(control) => (
        <TextArea {...control} value={text} onChange={(e) => setText(e.target.value)} />
      )}
    </Field>
  );
}

describe("TextArea", () => {
  it("S-F8, F1: inside a Field it is a labelled multi-line box, and axe finds nothing", async () => {
    const { container } = render(
      <Field label="Anything Else We Should Know?" hint="Optional.">
        {(control) => <TextArea {...control} />}
      </Field>,
    );
    const box = screen.getByLabelText("Anything Else We Should Know?");
    expect(box).toBeInstanceOf(HTMLTextAreaElement);
    expect(box).toHaveAccessibleDescription("Optional.");
    await expectNoAxeViolations(container);
  });

  it("S-F8: it takes the number of rows it is given, and has a sensible default", () => {
    const { rerender } = render(<TextArea aria-label="Notes" rows={4} />);
    expect(screen.getByRole("textbox", { name: "Notes" })).toHaveAttribute("rows", "4");
    rerender(<TextArea aria-label="Notes" />);
    expect(screen.getByRole("textbox", { name: "Notes" })).toHaveAttribute("rows", "3");
  });

  it("F1: typing reports the text, and a Field marks it required in words", async () => {
    render(<Controlled />);
    const box = screen.getByLabelText(/What the Exercise Is About/);
    expect(box).toBeRequired();
    expect(screen.getByText("(required)")).toBeInTheDocument();
    await userEvent.setup().type(box, "Understand how permits are approved");
    expect(box).toHaveValue("Understand how permits are approved");
  });

  it("S-F8: a Field error is announced and marks the box invalid", async () => {
    const { container } = render(
      <Field label="Describe it" error="Describe the exercise to continue.">
        {(control) => <TextArea {...control} />}
      </Field>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Describe the exercise to continue.");
    const box = screen.getByLabelText("Describe it");
    expect(box).toBeInvalid();
    expect(box).toHaveAccessibleDescription("Describe the exercise to continue.");
    await expectNoAxeViolations(container);
  });

  it("S-F8: a disabled box cannot be typed in", async () => {
    render(<TextArea aria-label="Notes" disabled defaultValue="Kept" />);
    const box = screen.getByRole("textbox", { name: "Notes" });
    expect(box).toBeDisabled();
    await userEvent.setup().type(box, "more");
    expect(box).toHaveValue("Kept");
  });
});
