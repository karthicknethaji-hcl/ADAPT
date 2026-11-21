// S-F8 (the library) and F3 (the file drop of the import): the zone is a labelled group, Browse is
// the one control and opens the file picker, a chosen or dropped file is reported, a drag over the
// zone shows, and a busy or disabled zone ignores input.
import { createEvent, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ComponentProps } from "react";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Button } from "../Button/Button";
import { FileDrop } from "./FileDrop";

const sheet = () =>
  new File(["x"], "model.xlsx", {
    type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  });

function zone(props: Partial<ComponentProps<typeof FileDrop>> = {}) {
  const onFiles = vi.fn();
  const view = render(
    <FileDrop
      title="Add Your Capability Model"
      description="A spreadsheet with your levels and capabilities."
      accept=".xlsx"
      onFiles={onFiles}
      {...props}
    />,
  );
  const input = view.container.querySelector<HTMLInputElement>('input[type="file"]');
  if (input === null) throw new Error("the file input is missing");
  return { ...view, onFiles, input };
}

const group = () => screen.getByRole("group", { name: "Add Your Capability Model" });
const dragOf = (files: File[] = []) => ({ dataTransfer: { types: ["Files"], files } });

describe("FileDrop", () => {
  it("S-F8, F3: it is a labelled group with its words, the Browse button and the drop hint; axe finds nothing", async () => {
    const { container } = zone();
    expect(group()).toHaveAccessibleDescription("A spreadsheet with your levels and capabilities.");
    expect(screen.getByRole("button", { name: "Browse Files" })).toBeInTheDocument();
    expect(screen.getByText("or drop a file here")).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });

  it("S-F8: the file input only takes what it is told to, and is kept out of the way", () => {
    const { input } = zone({ accept: ".xlsx" });
    expect(input).toHaveAttribute("accept", ".xlsx");
    expect(input).not.toHaveAttribute("multiple");
    expect(input).toHaveAttribute("hidden");
    expect(input).toHaveAttribute("tabindex", "-1");
  });

  it("S-F8: a zone for several files says so to the picker", () => {
    const { input } = zone({ multiple: true });
    expect(input).toHaveAttribute("multiple");
  });

  it("F3: the Browse button opens the file picker", async () => {
    const { input } = zone();
    const click = vi.spyOn(input, "click");
    await userEvent.setup().click(screen.getByRole("button", { name: "Browse Files" }));
    expect(click).toHaveBeenCalledTimes(1);
  });

  it("F3: the Browse button is the one stop for the keyboard, and Enter opens the picker", async () => {
    const { input } = zone();
    const click = vi.spyOn(input, "click");
    const user = userEvent.setup();
    await user.tab();
    expect(screen.getByRole("button", { name: "Browse Files" })).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(click).toHaveBeenCalledTimes(1);
  });

  it("F3: choosing a file reports it, and choosing the same file again reports it again", async () => {
    const { onFiles, input } = zone();
    const user = userEvent.setup();
    const file = sheet();
    await user.upload(input, file);
    expect(onFiles).toHaveBeenCalledExactlyOnceWith([file]);
    await user.upload(input, file);
    expect(onFiles).toHaveBeenCalledTimes(2);
  });

  it("F3: dropping a file on the zone reports it", () => {
    const { onFiles } = zone();
    const file = sheet();
    fireEvent.drop(group(), dragOf([file]));
    expect(onFiles).toHaveBeenCalledExactlyOnceWith([file]);
  });

  it("F3: a drop with several files reports them all, and the screen decides what to say", () => {
    const { onFiles } = zone();
    const files = [sheet(), sheet()];
    fireEvent.drop(group(), dragOf(files));
    expect(onFiles).toHaveBeenCalledExactlyOnceWith(files);
  });

  it("F3: a drop that carries no file reports nothing", () => {
    const { onFiles } = zone();
    fireEvent.drop(group(), dragOf([]));
    expect(onFiles).not.toHaveBeenCalled();
  });

  it("F3: holding a file over the zone shows it, and leaving the zone or dropping ends it", () => {
    zone();
    expect(group().className).not.toMatch(/\bover\b/);
    fireEvent.dragEnter(group(), dragOf());
    expect(group().className).toMatch(/\bover\b/);
    fireEvent.dragLeave(group());
    expect(group().className).not.toMatch(/\bover\b/);
    fireEvent.dragOver(group(), dragOf());
    expect(group().className).toMatch(/\bover\b/);
    fireEvent.drop(group(), dragOf([sheet()]));
    expect(group().className).not.toMatch(/\bover\b/);
  });

  it("F3: moving from the zone onto something inside it does not end the drag", () => {
    zone();
    fireEvent.dragEnter(group(), dragOf());
    // jsdom has no DragEvent, so the event cannot take relatedTarget as an init value.
    const leave = createEvent.dragLeave(group());
    Object.defineProperty(leave, "relatedTarget", {
      value: screen.getByRole("button", { name: "Browse Files" }),
    });
    fireEvent(group(), leave);
    expect(group().className).toMatch(/\bover\b/);
  });

  it("F3: dragging something that is not a file does not show the drag state", () => {
    zone();
    fireEvent.dragEnter(group(), { dataTransfer: { types: ["text/plain"], files: [] } });
    expect(group().className).not.toMatch(/\bover\b/);
  });

  it("F3: the zone always takes the drag, or the browser would open the dropped file in place of the page", () => {
    zone({ disabled: true });
    const over = createEvent.dragOver(group(), dragOf());
    fireEvent(group(), over);
    expect(over.defaultPrevented).toBe(true);
    const drop = createEvent.drop(group(), dragOf([sheet()]));
    fireEvent(group(), drop);
    expect(drop.defaultPrevented).toBe(true);
  });

  it("S-F8: it can start in the drag-over state, for the catalogue", () => {
    zone({ initiallyOver: true });
    expect(group().className).toMatch(/\bover\b/);
  });

  it("F3: busy, the message takes the place of the Browse button and the drop hint, and is announced", () => {
    zone({ busy: true });
    expect(screen.getByRole("status")).toHaveTextContent("Checking the file…");
    expect(screen.queryByRole("button", { name: "Browse Files" })).toBeNull();
    expect(screen.queryByText("or drop a file here")).toBeNull();
    expect(group()).toHaveAttribute("aria-busy", "true");
  });

  it("F3: the message is a live region that was already there, so it is read out when it appears", () => {
    const onFiles = vi.fn();
    const props = {
      title: "Add Your Capability Model",
      description: "A spreadsheet.",
      accept: ".xlsx",
      onFiles,
    };
    const { rerender } = render(<FileDrop {...props} />);
    const region = screen.getByRole("status");
    expect(region).toBeEmptyDOMElement();
    rerender(<FileDrop {...props} busy />);
    expect(screen.getByRole("status")).toBe(region);
    expect(region).toHaveTextContent("Checking the file…");
  });

  it("F3: busy, a chosen or dropped file is ignored", () => {
    const { onFiles, input } = zone({ busy: true });
    fireEvent.drop(group(), dragOf([sheet()]));
    fireEvent.dragEnter(group(), dragOf());
    expect(group().className).not.toMatch(/\bover\b/);
    expect(input).toBeDisabled();
    expect(onFiles).not.toHaveBeenCalled();
  });

  it("F3: disabled, the Browse button is disabled and a dropped file is ignored", async () => {
    const { onFiles, input, container } = zone({ disabled: true });
    expect(screen.getByRole("button", { name: "Browse Files" })).toBeDisabled();
    expect(input).toBeDisabled();
    fireEvent.drop(group(), dragOf([sheet()]));
    expect(onFiles).not.toHaveBeenCalled();
    await expectNoAxeViolations(container);
  });

  it("F3: the words of the button and the hint can be changed by the screen", () => {
    zone({ browseLabel: "Choose Files", dropHint: "or drop files here", multiple: true });
    expect(screen.getByRole("button", { name: "Choose Files" })).toBeInTheDocument();
    expect(screen.getByText("or drop files here")).toBeInTheDocument();
  });

  it("F3: extra content goes under the row, for example a link to the template", async () => {
    const { container } = zone({
      children: <Button variant="tertiary">Download the import template</Button>,
    });
    const extra = screen.getByRole("button", { name: "Download the import template" });
    const browse = screen.getByRole("button", { name: "Browse Files" });
    expect(browse.compareDocumentPosition(extra) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await expectNoAxeViolations(container);
  });
});
