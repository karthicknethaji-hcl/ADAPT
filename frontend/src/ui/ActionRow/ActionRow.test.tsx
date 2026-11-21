// S-F8 (the library) and F1 (the New Initiative form): the foot of the form says why the action is
// not ready, and the action is disabled until it is.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Button } from "../Button/Button";
import { ActionRow } from "./ActionRow";

describe("ActionRow", () => {
  it("S-F8, F1: it shows the hint and then the action, and axe finds nothing", async () => {
    const { container } = render(
      <ActionRow hint="Add a name and an industry to continue.">
        <Button disabled>Generate Capability Map</Button>
      </ActionRow>,
    );
    const hint = screen.getByText("Add a name and an industry to continue.");
    const button = screen.getByRole("button", { name: "Generate Capability Map" });
    expect(hint.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(button).toBeDisabled();
    await expectNoAxeViolations(container);
  });

  it("F1: with the action ready the hint can be left out, and the action works", async () => {
    const onGo = vi.fn();
    render(
      <ActionRow>
        <Button onClick={onGo}>Generate Capability Map</Button>
      </ActionRow>,
    );
    expect(screen.queryByText(/to continue/)).toBeNull();
    await userEvent.setup().click(screen.getByRole("button", { name: "Generate Capability Map" }));
    expect(onGo).toHaveBeenCalledTimes(1);
  });

  it("S-F8: the hint is the small (12 px) text, and is plain text, not a button or a link", () => {
    render(
      <ActionRow hint="Describe the exercise to continue.">
        <Button disabled>Go</Button>
      </ActionRow>,
    );
    const hint = screen.getByText("Describe the exercise to continue.");
    expect(hint.className).toContain("small");
    expect(hint.tagName).toBe("SPAN");
  });
});
