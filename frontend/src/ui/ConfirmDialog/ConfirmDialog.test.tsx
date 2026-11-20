// FND-05: a confirm dialog states what is removed and whether it can be undone. FND-17: it traps
// focus, closes on Escape and gives focus back.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { ConfirmDialog } from "./ConfirmDialog";

function Harness({
  canUndo = false,
  onConfirm = () => {},
}: {
  canUndo?: boolean;
  onConfirm?: () => void;
}) {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button type="button" onClick={() => setOpen(true)}>
        Open
      </button>
      <ConfirmDialog
        open={open}
        title="Delete SWIFT PTW?"
        removes="its capability map, documents, findings and deliverables"
        canUndo={canUndo}
        confirmLabel="Delete Initiative"
        onConfirm={() => {
          onConfirm();
          setOpen(false);
        }}
        onCancel={() => setOpen(false)}
      />
    </div>
  );
}

describe("ConfirmDialog", () => {
  it("FND-05: it names what is removed and says it cannot be undone", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    const dialog = screen.getByRole("alertdialog", { name: "Delete SWIFT PTW?" });
    expect(dialog).toHaveAccessibleDescription(
      "This removes its capability map, documents, findings and deliverables. This cannot be undone.",
    );
    expect(dialog).toHaveAttribute("aria-modal", "true");
  });

  it("FND-05: it says so when the action can be undone", async () => {
    const user = userEvent.setup();
    render(<Harness canUndo />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    expect(screen.getByText("This can be undone.")).toBeInTheDocument();
    expect(screen.queryByText("This cannot be undone.")).toBeNull();
  });

  it("is not on the page until it is opened, and passes axe when open", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Open" }));
    await expectNoAxeViolations(document.body);
  });

  it("FND-17: focus starts on Cancel, so a stray Enter does not delete", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    render(<Harness onConfirm={onConfirm} />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    expect(screen.getByRole("button", { name: "Cancel" })).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(onConfirm).not.toHaveBeenCalled();
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("FND-17: Tab and Shift+Tab stay inside the dialog", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    await user.tab();
    expect(screen.getByRole("button", { name: "Delete Initiative" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: "Cancel" })).toHaveFocus();
    await user.tab({ shift: true });
    expect(screen.getByRole("button", { name: "Delete Initiative" })).toHaveFocus();
  });

  it("FND-17: Escape cancels and focus returns to the button that opened it", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const opener = screen.getByRole("button", { name: "Open" });
    await user.click(opener);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(opener).toHaveFocus();
  });

  it("HOM-11 (the component): choosing the confirm button runs it once and closes", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    render(<Harness onConfirm={onConfirm} />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    await user.click(screen.getByRole("button", { name: "Delete Initiative" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("HOM-11 (the component): pressing the backdrop cancels, and pressing inside the dialog does not", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    await user.click(screen.getByRole("heading", { name: "Delete SWIFT PTW?" }));
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    const dialog = screen.getByRole("alertdialog");
    const backdrop = dialog.parentElement;
    if (!backdrop) throw new Error("no backdrop");
    await user.pointer({ target: backdrop, keys: "[MouseLeft]" });
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
});
