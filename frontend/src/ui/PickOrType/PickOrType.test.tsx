// S-F8 (the library) and F1 (the New Initiative form): the Industry box offers a list and accepts
// anything typed.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Field } from "../Field/Field";
import { PickOrType } from "./PickOrType";

const OPTIONS = ["Insurance", "Manufacturing", "Telecommunications"] as const;

function Controlled({ onValue }: { onValue?: (value: string) => void }) {
  const [value, setValue] = useState("");
  return (
    <Field label="Industry" hint="Pick from the list or type your own.">
      {(control) => (
        <PickOrType
          {...control}
          options={OPTIONS}
          value={value}
          onChange={(event) => {
            setValue(event.target.value);
            onValue?.(event.target.value);
          }}
        />
      )}
    </Field>
  );
}

describe("PickOrType", () => {
  it("S-F8, F1: it is a labelled text box wired to a native list of the options", async () => {
    const { container } = render(<Controlled />);
    const box = screen.getByLabelText("Industry");
    expect(box).toBeInstanceOf(HTMLInputElement);
    expect(box).toHaveAccessibleDescription("Pick from the list or type your own.");
    const list = container.querySelector("datalist");
    expect(list).not.toBeNull();
    expect(box).toHaveAttribute("list", list?.id);
    expect([...(list?.querySelectorAll("option") ?? [])].map((o) => o.value)).toEqual([...OPTIONS]);
    await expectNoAxeViolations(container);
  });

  it("F1: a value that is not in the list may be typed, and is reported", async () => {
    const onValue = vi.fn();
    render(<Controlled onValue={onValue} />);
    await userEvent.setup().type(screen.getByLabelText("Industry"), "Chemicals");
    expect(screen.getByLabelText("Industry")).toHaveValue("Chemicals");
    expect(onValue).toHaveBeenLastCalledWith("Chemicals");
  });

  it("F1: a value from the list is reported the same way", async () => {
    const onValue = vi.fn();
    render(<Controlled onValue={onValue} />);
    const user = userEvent.setup();
    await user.click(screen.getByLabelText("Industry"));
    await user.paste("Insurance");
    expect(onValue).toHaveBeenLastCalledWith("Insurance");
  });

  it("S-F8: two of them on one page each have their own list", () => {
    const { container } = render(
      <>
        <Field label="Industry">{(control) => <PickOrType {...control} options={OPTIONS} />}</Field>
        <Field label="Sector">{(control) => <PickOrType {...control} options={OPTIONS} />}</Field>
      </>,
    );
    const lists = [...container.querySelectorAll("datalist")].map((list) => list.id);
    expect(new Set(lists).size).toBe(2);
    expect(screen.getByLabelText("Industry")).toHaveAttribute("list", lists[0]);
    expect(screen.getByLabelText("Sector")).toHaveAttribute("list", lists[1]);
  });

  it("S-F8: a Field error marks the box invalid", () => {
    render(
      <Field label="Industry" error="Enter an industry.">
        {(control) => <PickOrType {...control} options={OPTIONS} />}
      </Field>,
    );
    expect(screen.getByLabelText("Industry")).toBeInvalid();
  });

  it("S-F8: an option can carry a label that the browser shows beside its value", () => {
    const { container } = render(
      <Field label="Comes after">
        {(control) => (
          <PickOrType
            {...control}
            options={[{ value: "ST-01", label: "ST-01 Receive the form" }]}
          />
        )}
      </Field>,
    );
    const option = container.querySelector("datalist option");
    expect(option).toHaveAttribute("value", "ST-01");
    expect(option).toHaveAttribute("label", "ST-01 Receive the form");
  });
});
