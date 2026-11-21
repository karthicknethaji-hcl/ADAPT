// FND-01 and the review of 21 Nov: the top bar is the prototype's solid navy bar, so its controls
// are the on-dark ones (white text, a white circle with navy initials, a white focus ring).
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../test/axe";
import { TopBar } from "./TopBar";

const READY = {
  status: "ready",
  actor: { id: "local", name: "Local user", initials: "LU" },
} as const;

function bar(initiativeName: string | null = null) {
  return (
    <MemoryRouter>
      <TopBar
        initiativeName={initiativeName}
        actor={READY}
        helpOpen={false}
        helpPanelId="help"
        onToggleHelp={() => {}}
      />
    </MemoryRouter>
  );
}

describe("TopBar", () => {
  it("FND-01: Help and the account button use the on-dark look, so they can be seen on navy", () => {
    render(bar());
    expect(screen.getByRole("button", { name: "Help" }).className).toContain("inverse");
    expect(screen.getByRole("button", { name: /Account menu/ }).className).toContain(
      "avatarOnDark",
    );
  });

  it("FND-01: the product link is on-dark too when an initiative is open", () => {
    render(bar("Synthetic initiative"));
    expect(screen.getByRole("link", { name: "Blueprint Studio" }).className).toContain("product");
  });

  it("FND-17: it passes axe", async () => {
    const { container } = render(bar("Synthetic initiative"));
    await expectNoAxeViolations(container);
  });
});
