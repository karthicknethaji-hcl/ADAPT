// S-F1 (FND-01 to FND-05): a screen has a fixed header, one scrolling body and a fixed dock inside
// the shell. FND-24: the frame needs no inline style. Layout itself (heights, scrolling) cannot be
// measured in jsdom; the fidelity check measures it in the browser.
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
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

// M9, FND-17: a part of the screen that scrolls must be reachable by keyboard. jsdom has no layout,
// so the heights are set by hand here; the real measure is the browser axe run of the M9 record.
describe("ScreenFrame, the scrolling body and the keyboard", () => {
  const sizes = {
    scroll: Object.getOwnPropertyDescriptor(HTMLElement.prototype, "scrollHeight"),
    client: Object.getOwnPropertyDescriptor(HTMLElement.prototype, "clientHeight"),
  };
  function scrolls(scrollHeight: number, clientHeight: number) {
    Object.defineProperty(HTMLElement.prototype, "scrollHeight", {
      configurable: true,
      get: () => scrollHeight,
    });
    Object.defineProperty(HTMLElement.prototype, "clientHeight", {
      configurable: true,
      get: () => clientHeight,
    });
  }
  afterEach(() => {
    for (const [name, descriptor] of [
      ["scrollHeight", sizes.scroll],
      ["clientHeight", sizes.client],
    ] as const) {
      if (descriptor) Object.defineProperty(HTMLElement.prototype, name, descriptor);
      else Reflect.deleteProperty(HTMLElement.prototype, name);
    }
  });

  it("FND-17: a body that scrolls and holds nothing to focus is a tab stop, so a keyboard can scroll it", () => {
    scrolls(900, 400);
    render(
      <ScreenFrame>
        <p>Only text</p>
      </ScreenFrame>,
    );
    expect(screen.getByText("Only text").closest(".body")).toHaveAttribute("tabindex", "0");
  });

  it("FND-17: a body that scrolls and holds a control is not a tab stop of its own", () => {
    scrolls(900, 400);
    render(
      <ScreenFrame>
        <button type="button">A control</button>
      </ScreenFrame>,
    );
    expect(screen.getByRole("button").closest(".body")).not.toHaveAttribute("tabindex");
  });

  it("FND-17: a body that does not scroll is not a tab stop", () => {
    scrolls(400, 400);
    render(
      <ScreenFrame>
        <p>Short text</p>
      </ScreenFrame>,
    );
    expect(screen.getByText("Short text").closest(".body")).not.toHaveAttribute("tabindex");
  });

  it("FND-17: a disabled control does not count as something to focus", () => {
    scrolls(900, 400);
    render(
      <ScreenFrame>
        <button type="button" disabled>
          Off
        </button>
      </ScreenFrame>,
    );
    expect(screen.getByRole("button").closest(".body")).toHaveAttribute("tabindex", "0");
  });
});
