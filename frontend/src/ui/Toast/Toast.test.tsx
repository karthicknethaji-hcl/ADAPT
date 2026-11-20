// FND-05: a toast confirms an action and offers Undo where undo exists. It is announced to screen
// readers, and an Undo chance does not time out.
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { TOAST_SECONDS, ToastProvider } from "./ToastProvider";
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
    const status = screen.getByRole("status");
    expect(status).toHaveAttribute("aria-live", "polite");
    expect(status).toHaveTextContent("Initiative renamed.");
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

  it("useToast without a provider is an error that says what to do", () => {
    const quiet = vi.spyOn(console, "error").mockImplementation(() => {});
    expect(() => render(<Trigger />)).toThrow("ToastProvider");
    quiet.mockRestore();
  });
});
