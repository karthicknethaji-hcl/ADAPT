// S-F8 (the library) and F1 (the New Initiative form): "Who It Is For" and "Current KPIs" are tag
// boxes. Enter or a comma adds a tag, a refused tag stays with its reason, a tag is removed by a
// button with a real name, and everything said is announced.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Field } from "../Field/Field";
import { TagInput } from "./TagInput";

interface HarnessProps {
  initial?: string[];
  validate?: (draft: string) => string | null;
  onRefuse?: (message: string) => void;
  onChangeSpy?: (next: string[]) => void;
  maxTags?: number;
  maxLength?: number;
  disabled?: boolean;
  error?: string;
  removeLabel?: (tag: string) => string;
}

function Harness({ initial = [], onChangeSpy, error, ...rest }: HarnessProps) {
  const [tags, setTags] = useState<string[]>(initial);
  return (
    <>
      <Field
        label="Current KPIs"
        hint="Names only, no figures. Press Enter to add each one."
        error={error}
      >
        {(control) => (
          <TagInput
            {...control}
            value={tags}
            onChange={(next) => {
              setTags(next);
              onChangeSpy?.(next);
            }}
            {...rest}
          />
        )}
      </Field>
      <p data-testid="held">{tags.join("|")}</p>
    </>
  );
}

const box = () => screen.getByLabelText("Current KPIs");
const held = () => screen.getByTestId("held");
const status = () => screen.getByRole("status");

describe("TagInput", () => {
  it("S-F8, F1: it is a labelled text box, described by its hint, and axe finds nothing", async () => {
    const { container } = render(<Harness initial={["Permit turnaround"]} />);
    expect(box()).toBeInstanceOf(HTMLInputElement);
    expect(box()).toHaveAccessibleDescription(
      "Names only, no figures. Press Enter to add each one.",
    );
    expect(within(screen.getByRole("list")).getByText("Permit turnaround")).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("S-F8: with no tags there is no empty list, only the text box", () => {
    render(<Harness />);
    expect(screen.queryByRole("list")).toBeNull();
    expect(box()).toHaveValue("");
  });

  it("F1: Enter adds the trimmed text as a tag, empties the box and announces it", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.type(box(), "  Permit turnaround  {Enter}");
    expect(held().textContent).toBe("Permit turnaround");
    expect(box()).toHaveValue("");
    expect(status()).toHaveTextContent("Added Permit turnaround");
    expect(screen.getAllByRole("listitem")).toHaveLength(1);
  });

  it("F1: a comma adds the text before it, and the comma itself is not typed", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.type(box(), "Requester,");
    expect(held().textContent).toBe("Requester");
    expect(box()).toHaveValue("");
    await user.type(box(), "Issuer,Approver");
    expect(held().textContent).toBe("Requester|Issuer");
    expect(box()).toHaveValue("Approver");
  });

  it("F1: text pasted with commas becomes one tag for each part, in order", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(box());
    await user.paste("Requester, Issuer, Approver");
    expect(held().textContent).toBe("Requester|Issuer");
    expect(box()).toHaveValue(" Approver");
  });

  it("F1: Enter on an empty box adds nothing", async () => {
    const onChangeSpy = vi.fn();
    const user = userEvent.setup();
    render(<Harness onChangeSpy={onChangeSpy} />);
    await user.type(box(), "   {Enter}");
    expect(onChangeSpy).not.toHaveBeenCalled();
    expect(held().textContent).toBe("");
  });

  it("F1: Enter in the box does not submit a form around it", async () => {
    const onSubmit = vi.fn((event: { preventDefault: () => void }) => event.preventDefault());
    const user = userEvent.setup();
    render(
      <form onSubmit={onSubmit}>
        <Harness />
      </form>,
    );
    await user.type(box(), "Requester{Enter}");
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("F1: a tag that is already there, in any capitals, is not added twice, and that is announced", async () => {
    const onChangeSpy = vi.fn();
    const user = userEvent.setup();
    render(<Harness initial={["Requester"]} onChangeSpy={onChangeSpy} />);
    await user.type(box(), "requester{Enter}");
    expect(onChangeSpy).not.toHaveBeenCalled();
    expect(held().textContent).toBe("Requester");
    expect(box()).toHaveValue("");
    expect(status()).toHaveTextContent("Already added: requester");
  });

  it("F1: a refused tag stays in the box and its message goes to onRefuse; nothing is added", async () => {
    const onRefuse = vi.fn();
    const onChangeSpy = vi.fn();
    const validate = (draft: string) =>
      /\d/.test(draft) ? "Names only. Leave the figures out." : null;
    const user = userEvent.setup();
    render(
      <Harness
        validate={validate}
        onRefuse={onRefuse}
        onChangeSpy={onChangeSpy}
        error="Names only. Leave the figures out."
      />,
    );
    await user.type(box(), "Turnaround 95%{Enter}");
    expect(onRefuse).toHaveBeenCalledExactlyOnceWith("Names only. Leave the figures out.");
    expect(onChangeSpy).not.toHaveBeenCalled();
    expect(box()).toHaveValue("Turnaround 95%");
    expect(box()).toBeInvalid();
    expect(screen.getByRole("alert")).toHaveTextContent("Names only. Leave the figures out.");
  });

  it("F1: a refusal after a comma keeps the refused text without the comma, and a later fix adds it", async () => {
    const onRefuse = vi.fn();
    const validate = (draft: string) => (/\d/.test(draft) ? "No figures." : null);
    const user = userEvent.setup();
    render(<Harness validate={validate} onRefuse={onRefuse} />);
    await user.type(box(), "Turnaround 95%,");
    expect(onRefuse).toHaveBeenCalledWith("No figures.");
    expect(box()).toHaveValue("Turnaround 95%");
    await user.clear(box());
    await user.type(box(), "Turnaround{Enter}");
    expect(held().textContent).toBe("Turnaround");
  });

  it("F1: without onRefuse the refusal is announced instead, so it is never silent", async () => {
    const user = userEvent.setup();
    render(<Harness validate={() => "Not that."} />);
    await user.type(box(), "x{Enter}");
    expect(status()).toHaveTextContent("Not that.");
    expect(box()).toHaveValue("x");
  });

  it("F1: leaving the box adds a valid draft", async () => {
    const user = userEvent.setup();
    render(
      <>
        <Harness />
        <button type="button">Elsewhere</button>
      </>,
    );
    await user.type(box(), "Requester");
    expect(held().textContent).toBe("");
    await user.click(screen.getByRole("button", { name: "Elsewhere" }));
    expect(held().textContent).toBe("Requester");
    expect(box()).toHaveValue("");
  });

  it("F1: leaving the box with a refused draft keeps it and reports the refusal", async () => {
    const onRefuse = vi.fn();
    const user = userEvent.setup();
    render(
      <>
        <Harness validate={() => "No."} onRefuse={onRefuse} />
        <button type="button">Elsewhere</button>
      </>,
    );
    await user.type(box(), "x");
    await user.tab();
    expect(onRefuse).toHaveBeenCalledWith("No.");
    expect(held().textContent).toBe("");
    expect(box()).toHaveValue("x");
  });

  it("F1: Backspace in an empty box does not delete a tag", async () => {
    const user = userEvent.setup();
    render(<Harness initial={["Requester", "Issuer"]} />);
    await user.click(box());
    await user.keyboard("{Backspace}{Backspace}");
    expect(held().textContent).toBe("Requester|Issuer");
  });

  it("F1: each tag has a remove button named for it, which removes it and returns focus to the box", async () => {
    const user = userEvent.setup();
    render(<Harness initial={["Requester", "Issuer"]} />);
    await user.click(screen.getByRole("button", { name: "Remove Requester" }));
    expect(held().textContent).toBe("Issuer");
    expect(box()).toHaveFocus();
    expect(status()).toHaveTextContent("Removed Requester");
  });

  it("F1: a tag can be removed with the keyboard alone", async () => {
    const user = userEvent.setup();
    render(<Harness initial={["Requester", "Issuer"]} />);
    await user.tab();
    expect(screen.getByRole("button", { name: "Remove Requester" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: "Remove Issuer" })).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(held().textContent).toBe("Requester");
    expect(box()).toHaveFocus();
  });

  it("F1: the name of the remove button can be worded by the screen", () => {
    render(
      <Harness initial={["Requester"]} removeLabel={(tag) => `Remove ${tag} from Who It Is For`} />,
    );
    expect(
      screen.getByRole("button", { name: "Remove Requester from Who It Is For" }),
    ).toBeInTheDocument();
  });

  it("F1: the same sentence said twice in a row is announced again", async () => {
    const user = userEvent.setup();
    render(<Harness initial={["Requester"]} />);
    await user.type(box(), "requester{Enter}");
    const first = within(status()).getByText("Already added: requester");
    await user.type(box(), "requester{Enter}");
    const second = within(status()).getByText("Already added: requester");
    expect(second).not.toBe(first);
  });

  it("F1: no more than maxTags can be added; the draft stays and the refusal says why", async () => {
    const onRefuse = vi.fn();
    const user = userEvent.setup();
    render(<Harness initial={["A", "B"]} maxTags={2} onRefuse={onRefuse} />);
    await user.type(box(), "C{Enter}");
    expect(onRefuse).toHaveBeenCalledExactlyOnceWith("No more than 2 can be added.");
    expect(held().textContent).toBe("A|B");
    expect(box()).toHaveValue("C");
  });

  it("F1: maxLength limits what can be typed in the box", () => {
    render(<Harness maxLength={5} />);
    expect(box()).toHaveAttribute("maxlength", "5");
  });

  it("S-F8: disabled, the box and every remove button are disabled", async () => {
    const user = userEvent.setup();
    const { container } = render(<Harness initial={["Requester"]} disabled />);
    expect(box()).toBeDisabled();
    expect(screen.getByRole("button", { name: "Remove Requester" })).toBeDisabled();
    await user.type(box(), "x{Enter}");
    expect(held().textContent).toBe("Requester");
    await expectNoAxeViolations(container);
  });

  it("S-F8: an error marks the box invalid and is read with it, and axe finds nothing", async () => {
    const { container } = render(
      <Harness initial={["Requester"]} error="Add at least one role." />,
    );
    expect(box()).toBeInvalid();
    expect(box()).toHaveAccessibleDescription(/Add at least one role\./);
    await expectNoAxeViolations(container);
  });

  it("S-F8: required is said to a screen reader without making the empty box block a form", () => {
    render(
      <Field label="Who It Is For" required>
        {(control) => <TagInput {...control} value={["Requester"]} onChange={() => {}} />}
      </Field>,
    );
    const input = screen.getByLabelText(/Who It Is For/);
    expect(input).toHaveAttribute("aria-required", "true");
    expect(input).not.toHaveAttribute("required");
  });

  it("S-F8: clicking in the box, outside the text box, puts the cursor in the text box", async () => {
    const user = userEvent.setup();
    const { container } = render(<Harness />);
    const wrapper = container.querySelector("input")?.parentElement;
    expect(wrapper).not.toBeNull();
    if (wrapper) await user.click(wrapper);
    expect(box()).toHaveFocus();
  });
});
