// FND-05: a toast confirms an action and offers Undo where undo exists. It is announced to screen
// readers, and an Undo chance does not time out.
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEffect } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { ConfirmDialog } from "../ConfirmDialog/ConfirmDialog";
import { TOAST_SECONDS, ToastProvider } from "./ToastProvider";
import type { ToastApi } from "./ToastContext";
import { useToast } from "./useToast";

function Trigger({ undo }: { undo?: () => void }) {
  const toast = useToast();
  return (
    <button
      type="button"
      onClick={() =>
        toast.show({
          message: "Initiative renamed.",
          undo: undo ? { label: "Undo", onUndo: undo } : undefined,
        })
      }
    >
      Show
    </button>
  );
}

function setup(undo?: () => void) {
  return render(
    <ToastProvider>
      <Trigger undo={undo} />
    </ToastProvider>,
  );
}

describe("Toast", () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("FND-05: the message appears in a polite live region inside a labelled region", async () => {
    const { container } = setup();
    await userEvent
      .setup({ advanceTimers: vi.advanceTimersByTime })
      .click(screen.getByRole("button", { name: "Show" }));
    expect(screen.getByRole("region", { name: "Notifications" })).toBeInTheDocument();
    const live = screen.getByRole("region", { name: "Notifications" }).querySelector("[aria-live]");
    expect(live).toHaveAttribute("aria-live", "polite");
    expect(live).toHaveTextContent("Initiative renamed.");
    await expectNoAxeViolations(container);
  });

  it("FND-05: a toast with Undo offers it, runs it, and goes away", async () => {
    const onUndo = vi.fn();
    setup(onUndo);
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    await user.click(screen.getByRole("button", { name: "Show" }));
    await user.click(screen.getByRole("button", { name: "Undo" }));
    expect(onUndo).toHaveBeenCalledTimes(1);
    expect(screen.queryByText("Initiative renamed.")).toBeNull();
  });

  it("a toast without an action goes away by itself", async () => {
    setup();
    await userEvent
      .setup({ advanceTimers: vi.advanceTimersByTime })
      .click(screen.getByRole("button", { name: "Show" }));
    expect(screen.getByText("Initiative renamed.")).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(TOAST_SECONDS * 1000 + 100);
    });
    expect(screen.queryByText("Initiative renamed.")).toBeNull();
  });

  it("a toast with Undo stays until it is used or dismissed", async () => {
    setup(() => {});
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    await user.click(screen.getByRole("button", { name: "Show" }));
    act(() => {
      vi.advanceTimersByTime(10 * 60 * 1000);
    });
    expect(screen.getByText("Initiative renamed.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByText("Initiative renamed.")).toBeNull();
  });

  it("FND-05, FND-17: a toast raised under an open confirm dialog is in a region that is not inert, so it is announced", () => {
    // The dialog makes every direct child of <body> inert except its own. An inert live region is
    // hidden from a screen reader, so the toast region must sit outside the app root and be spared.
    const grabbed: { api: ToastApi | null } = { api: null };
    function Grab() {
      const toast = useToast();
      useEffect(() => {
        grabbed.api = toast;
      }, [toast]);
      return null;
    }
    const { container } = render(
      <ToastProvider>
        <Grab />
        <p>The page</p>
        <ConfirmDialog
          open
          title="Delete “X”?"
          removes="its map"
          canUndo={false}
          confirmLabel="Delete"
          onConfirm={() => {}}
          onCancel={() => {}}
        />
      </ToastProvider>,
    );
    // The app root (the render container) is inert while the dialog is open.
    expect(container).toHaveAttribute("inert");
    act(() => {
      grabbed.api?.show({ message: "Initiative renamed." });
    });
    const region = screen.getByRole("region", { name: "Notifications" });
    expect(region.closest("[inert]")).toBeNull();
    expect(region.parentElement).toBe(document.body);
    expect(screen.getByRole("status")).toHaveTextContent("Initiative renamed.");
  });

  it("useToast without a provider is an error that says what to do", () => {
    const quiet = vi.spyOn(console, "error").mockImplementation(() => {});
    expect(() => render(<Trigger />)).toThrow("ToastProvider");
    quiet.mockRestore();
  });

  it("FND-05: the live region is on the page before the first toast, or a screen reader would miss it", () => {
    setup();
    const region = screen.getByRole("region", { name: "Notifications" });
    expect(region.querySelector("[aria-live]")).toHaveAttribute("aria-live", "polite");
    expect(region).toHaveTextContent("");
  });

  it("FND-05: the region is not atomic, so a new toast does not make the old ones read again", () => {
    setup();
    expect(
      screen.getByRole("region", { name: "Notifications" }).querySelector("[aria-live]"),
    ).toHaveAttribute("aria-atomic", "false");
  });

  it("a toast without an action goes away after ten seconds, no sooner and no later", async () => {
    setup();
    await userEvent
      .setup({ advanceTimers: vi.advanceTimersByTime })
      .click(screen.getByRole("button", { name: "Show" }));
    expect(TOAST_SECONDS).toBe(10);
    act(() => {
      vi.advanceTimersByTime(9900);
    });
    expect(screen.getByText("Initiative renamed.")).toBeInTheDocument();
    act(() => {
      vi.advanceTimersByTime(200);
    });
    expect(screen.queryByText("Initiative renamed.")).toBeNull();
  });

  it("WCAG 2.2.1: a toast waits while the pointer is over it, and restarts when it leaves", async () => {
    setup();
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    await user.click(screen.getByRole("button", { name: "Show" }));
    const message = screen.getByText("Initiative renamed.");
    await user.hover(message);
    act(() => {
      vi.advanceTimersByTime(60 * 1000);
    });
    expect(screen.getByText("Initiative renamed.")).toBeInTheDocument();
    await user.unhover(message);
    act(() => {
      vi.advanceTimersByTime(10100);
    });
    expect(screen.queryByText("Initiative renamed.")).toBeNull();
  });

  it("WCAG 2.2.1: a toast waits while focus is inside it", async () => {
    setup();
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    await user.click(screen.getByRole("button", { name: "Show" }));
    screen.getByRole("button", { name: "Dismiss" }).focus();
    act(() => {
      vi.advanceTimersByTime(60 * 1000);
    });
    expect(screen.getByText("Initiative renamed.")).toBeInTheDocument();
  });

  it("WCAG 2.2.1: the pointer leaving a toast does not start the clock while focus is still inside it", async () => {
    setup();
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    await user.click(screen.getByRole("button", { name: "Show" }));
    const message = screen.getByText("Initiative renamed.");
    await user.hover(message);
    screen.getByRole("button", { name: "Dismiss" }).focus();
    await user.unhover(message);
    act(() => {
      vi.advanceTimersByTime(60 * 1000);
    });
    expect(screen.getByText("Initiative renamed.")).toBeInTheDocument();
  });

  it("FND-05: every message is drawn as a banner in one place, teal, amber or red, with a Dismiss button", async () => {
    function Kinds() {
      const toast = useToast();
      return (
        <>
          <button type="button" onClick={() => toast.show({ message: "Saved." })}>
            ok
          </button>
          <button
            type="button"
            onClick={() => toast.show({ message: "Mind this.", kind: "warning" })}
          >
            warn
          </button>
          <button type="button" onClick={() => toast.show({ message: "Failed.", kind: "error" })}>
            fail
          </button>
        </>
      );
    }
    render(
      <ToastProvider>
        <Kinds />
      </ToastProvider>,
    );
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    const region = screen.getByRole("region", { name: "Notifications" });
    await user.click(screen.getByRole("button", { name: "ok" }));
    expect(region.querySelector('[role="status"]')).toHaveTextContent("Saved.");
    await user.click(screen.getByRole("button", { name: "warn" }));
    // a new message replaces the one before it: never a stack
    expect(region).not.toHaveTextContent("Saved.");
    expect(region.querySelector('[role="status"]')).toHaveTextContent("Mind this.");
    await user.click(screen.getByRole("button", { name: "fail" }));
    expect(region).not.toHaveTextContent("Mind this.");
    expect(region.querySelector('[role="alert"]')).toHaveTextContent("Failed.");
    expect(region.querySelectorAll("button")).toHaveLength(1);
  });
});
