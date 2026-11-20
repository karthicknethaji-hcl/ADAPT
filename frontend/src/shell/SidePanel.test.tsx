// FND-04, FND-17: the panel takes focus when a person opens it, and not from a page that loads with
// it already open (the catalogue previews).
import { render, screen } from "@testing-library/react";
import { StrictMode } from "react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { SidePanel } from "./SidePanel";

describe("SidePanel", () => {
  it("FND-17: a panel that is open on first render leaves focus where it was, even in StrictMode", () => {
    render(
      <StrictMode>
        <button type="button">Elsewhere</button>
        <SidePanel open mode="help" id="p" onClose={() => {}} />
      </StrictMode>,
    );
    expect(screen.getByRole("complementary", { name: "Help" })).not.toHaveFocus();
    expect(document.body).toHaveFocus();
  });

  it("FND-17: opening it later moves focus in, and closing it puts focus back", () => {
    const { rerender } = render(
      <>
        <button type="button">Opener</button>
        <SidePanel open={false} mode="help" id="p" onClose={() => {}} />
      </>,
    );
    const opener = screen.getByRole("button", { name: "Opener" });
    opener.focus();
    rerender(
      <>
        <button type="button">Opener</button>
        <SidePanel open mode="help" id="p" onClose={() => {}} />
      </>,
    );
    expect(screen.getByRole("complementary", { name: "Help" })).toHaveFocus();
    rerender(
      <>
        <button type="button">Opener</button>
        <SidePanel open={false} mode="help" id="p" onClose={() => {}} />
      </>,
    );
    expect(opener).toHaveFocus();
  });

  it("FND-17: Escape closes it after a click in the page has taken focus out of the panel", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(
      <>
        <button type="button">Elsewhere</button>
        <SidePanel open mode="help" id="p" onClose={onClose} />
      </>,
    );
    await user.click(screen.getByRole("button", { name: "Elsewhere" }));
    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("an open dialog takes the Escape, and the panel stays", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(
      <>
        <SidePanel open mode="help" id="p" onClose={onClose} />
        <div role="alertdialog" aria-label="Sure?" />
      </>,
    );
    await user.keyboard("{Escape}");
    expect(onClose).not.toHaveBeenCalled();
  });
});
