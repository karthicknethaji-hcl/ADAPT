// FND-04, FND-17: the panel takes focus when a person opens it, and not from a page that loads with
// it already open (the catalogue previews).
import { render, screen } from "@testing-library/react";
import { StrictMode } from "react";
import { describe, expect, it } from "vitest";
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
});
