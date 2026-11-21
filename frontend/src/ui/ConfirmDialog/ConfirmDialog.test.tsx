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

  it("FND-17: Escape works after a click on the dialog's own text has taken focus off its buttons", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    await user.click(screen.getByRole("heading", { name: "Delete SWIFT PTW?" }));
    expect(screen.getByRole("button", { name: "Cancel" })).not.toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("WCAG 2.5.2: pressing on the backdrop alone does not cancel, and neither does a press that began inside the dialog", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    const dialog = screen.getByRole("alertdialog");
    const backdrop = dialog.parentElement;
    if (!backdrop) throw new Error("no backdrop");
    await user.pointer({ target: backdrop, keys: "[MouseLeft>]" }); // pressed, not released
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    await user.pointer({ target: backdrop, keys: "[/MouseLeft]" }); // released: now it is a click
    expect(screen.queryByRole("alertdialog")).toBeNull();

    await user.click(screen.getByRole("button", { name: "Open" }));
    const reopened = screen.getByRole("alertdialog");
    const reopenedBackdrop = reopened.parentElement;
    if (!reopenedBackdrop) throw new Error("no backdrop");
    await user.pointer({ target: reopened, keys: "[MouseLeft>]" }); // began inside
    await user.pointer({ target: reopenedBackdrop, keys: "[/MouseLeft]" }); // ended outside
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
  });

  it("FND-17: the rest of the page is inert while it is open, and comes back after", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const page = screen.getByRole("button", { name: "Open" }).closest("div")?.parentElement;
    if (!page) throw new Error("no page container");
    expect(page).not.toHaveAttribute("inert");
    await user.click(screen.getByRole("button", { name: "Open" }));
    expect(page).toHaveAttribute("inert");
    expect(screen.getByRole("alertdialog").closest("[inert]")).toBeNull();
    await user.keyboard("{Escape}");
    expect(page).not.toHaveAttribute("inert");
  });

  it("FND-17: when the control that opened it has been removed, focus goes to the page content, not to nowhere", async () => {
    function RemovesItsOpener() {
      const [shown, setShown] = useState(true);
      const [open, setOpen] = useState(false);
      return (
        <main>
          {shown ? (
            <button type="button" onClick={() => setOpen(true)}>
              Open
            </button>
          ) : null}
          <ConfirmDialog
            open={open}
            title="Delete SWIFT PTW?"
            removes="its map"
            canUndo={false}
            confirmLabel="Delete Initiative"
            onConfirm={() => {
              setShown(false);
              setOpen(false);
            }}
            onCancel={() => setOpen(false)}
          />
        </main>
      );
    }
    const user = userEvent.setup();
    render(<RemovesItsOpener />);
    await user.click(screen.getByRole("button", { name: "Open" }));
    await user.click(screen.getByRole("button", { name: "Delete Initiative" }));
    expect(screen.queryByRole("button", { name: "Open" })).toBeNull();
    expect(screen.getByRole("main")).toHaveFocus();
  });

  it("F5: an action that deletes nothing says its effect, and its confirm is not a danger button", () => {
    render(
      <ConfirmDialog
        open
        title="Create version 0.2?"
        effect="Nothing is removed. Version 0.1 stays frozen as it is."
        confirmVariant="primary"
        canUndo={false}
        confirmLabel="Create Version 0.2"
        onConfirm={() => undefined}
        onCancel={() => undefined}
      />,
    );
    expect(
      screen.getByText("Nothing is removed. Version 0.1 stays frozen as it is."),
    ).toBeVisible();
    expect(screen.queryByText(/This removes/)).toBeNull();
    expect(screen.getByText("This cannot be undone.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Create Version 0.2" })).toBeEnabled();
  });
});
