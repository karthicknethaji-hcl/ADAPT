// S-F1 (FND-01 to FND-05): a screen has a fixed header, one scrolling body and a fixed dock inside
// the shell. FND-24: the frame needs no inline style. Layout itself (heights, scrolling) cannot be
// measured in jsdom; the fidelity check measures it in the browser.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { ScreenFrame } from "./ScreenFrame";

describe("ScreenFrame", () => {
  it("S-F1: the header comes first, then the body, then the dock", () => {
    const { container } = render(
      <ScreenFrame header={<p>Header</p>} dock={<p>Dock</p>}>
        <p>Body</p>
      </ScreenFrame>,
    );
    const order = [...container.querySelectorAll("p")].map((paragraph) => paragraph.textContent);
    expect(order).toEqual(["Header", "Body", "Dock"]);
  });

  it("S-F1: the body is the only part between the header and the dock, so it is the part that scrolls", () => {
    render(
      <ScreenFrame header={<p>Header</p>} dock={<p>Dock</p>}>
        <p>Body</p>
      </ScreenFrame>,
    );
    const frame = screen.getByText("Body").closest(".frame");
    expect(frame).not.toBeNull();
    const parts = [...(frame?.children ?? [])].map((part) => part.className);
    expect(parts).toEqual(["header", "body", "dock"]);
    expect(screen.getByText("Header").closest(".body")).toBeNull();
    expect(screen.getByText("Dock").closest(".body")).toBeNull();
    expect(screen.getByText("Body").closest(".body")).not.toBeNull();
  });

  it("S-F1: with no header and no dock only the body is drawn", () => {
    render(
      <ScreenFrame>
        <p>Body</p>
      </ScreenFrame>,
    );
    const frame = screen.getByText("Body").closest(".frame");
    expect([...(frame?.children ?? [])].map((part) => part.className)).toEqual(["body"]);
  });

  it("S-F1: centerBody centres the content; without it the content is not centred", () => {
    const { rerender } = render(
      <ScreenFrame centerBody>
        <p>Body</p>
      </ScreenFrame>,
    );
    expect(screen.getByText("Body").parentElement?.className).toContain("centered");
    rerender(
      <ScreenFrame>
        <p>Body</p>
      </ScreenFrame>,
    );
    expect(screen.getByText("Body").parentElement?.className).not.toContain("centered");
  });

  it("FND-24: it sets no inline style", () => {
    const { container } = render(
      <ScreenFrame header={<p>Header</p>} dock={<p>Dock</p>} centerBody>
        <p>Body</p>
      </ScreenFrame>,
    );
    expect(container.querySelectorAll("[style]")).toHaveLength(0);
  });

  it("FND-17: it passes axe", async () => {
    const { container } = render(
      <ScreenFrame header={<p>Header</p>} dock={<p>Dock</p>}>
        <p>Body</p>
      </ScreenFrame>,
    );
    await expectNoAxeViolations(container);
  });
});
