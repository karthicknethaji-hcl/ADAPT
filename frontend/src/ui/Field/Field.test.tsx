// FND-17: labels, not placeholders. FND-20: one Field wraps every control.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Select } from "../Select/Select";
import { TextInput } from "../TextInput/TextInput";
import { Field } from "./Field";

describe("Field", () => {
  it("FND-17: the label is visible and names the control", async () => {
    const { container } = render(
      <Field label="Initiative name">{(control) => <TextInput {...control} />}</Field>,
    );
    expect(screen.getByLabelText("Initiative name")).toBeInstanceOf(HTMLInputElement);
    await expectNoAxeViolations(container);
  });

  it("FND-17: a required field says so in words, not only with a mark", () => {
    render(
      <Field label="Initiative name" required>
        {(control) => <TextInput {...control} />}
      </Field>,
    );
    expect(screen.getByText("(required)")).toBeInTheDocument();
    expect(screen.getByLabelText(/Initiative name/)).toBeRequired();
  });

  it("the hint is read out with the control", () => {
    render(
      <Field label="Industry" hint="Pick or type one.">
        {(control) => <TextInput {...control} />}
      </Field>,
    );
    expect(screen.getByLabelText("Industry")).toHaveAccessibleDescription("Pick or type one.");
  });

  it("an error is announced, marks the control invalid, and is read with it", async () => {
    const { container } = render(
      <Field label="Initiative name" error="Enter a name.">
        {(control) => <TextInput {...control} />}
      </Field>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a name.");
    const input = screen.getByLabelText("Initiative name");
    expect(input).toBeInvalid();
    expect(input).toHaveAccessibleDescription("Enter a name.");
    await expectNoAxeViolations(container);
  });

  it("a hint and an error are both read", () => {
    render(
      <Field label="Name" hint="Short." error="Too short.">
        {(control) => <TextInput {...control} />}
      </Field>,
    );
    expect(screen.getByLabelText("Name")).toHaveAccessibleDescription("Short. Too short.");
  });

  it("wraps a Select the same way", async () => {
    const { container } = render(
      <Field label="Sort by">
        {(control) => (
          <Select
            {...control}
            options={[
              { value: "recent", label: "Recently Updated" },
              { value: "name", label: "Name" },
            ]}
          />
        )}
      </Field>,
    );
    expect(screen.getByRole("combobox", { name: "Sort by" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Recently Updated" })).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });
});
