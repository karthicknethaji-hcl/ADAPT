// FND-01 and the review of 21 Nov: the top bar is the prototype's solid navy bar, so its controls
// are the on-dark ones (white text, a white focus ring). UIR-11: it has no account control any more:
// the account menu is the user card at the foot of the rail.
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../test/axe";
import { TopBar } from "./TopBar";

function bar(initiativeName: string | null = null, pageName?: string) {
  return (
    <MemoryRouter>
      <TopBar
        initiativeName={initiativeName}
        pageName={pageName}
        helpOpen={false}
        helpPanelId="help"
        onToggleHelp={() => {}}
      />
    </MemoryRouter>
  );
}

describe("TopBar", () => {
  it("FND-01: Help uses the on-dark look, so it can be seen on navy", () => {
    render(bar());
    expect(screen.getByRole("button", { name: "Help" }).className).toContain("inverse");
  });

  it("UIR-11, USR-01: the top bar has no account control: Help is its one button, and no avatar", () => {
    render(bar("Synthetic initiative"));
    expect(screen.getAllByRole("button").map((button) => button.textContent)).toEqual(["Help"]);
    expect(screen.queryByRole("button", { name: /Account menu/ })).toBeNull();
    expect(screen.queryByText("LU")).toBeNull();
  });

  it("FND-01: the product link is on-dark too when an initiative is open", () => {
    render(bar("Synthetic initiative"));
    expect(screen.getByRole("link", { name: "Blueprint Studio" }).className).toContain("product");
  });

  it("FND-01, FRM-01: with no initiative open, a page name follows Blueprint Studio (Blueprint Studio / New Initiative)", () => {
    render(bar(null, "New Initiative"));
    const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(crumbs).toHaveTextContent("Blueprint Studio/New Initiative");
    // Blueprint Studio takes you home, and the page is the current one
    expect(screen.getByRole("link", { name: "Blueprint Studio" })).toHaveAttribute("href", "/");
    expect(screen.getByText("New Initiative").closest("li")).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  it("FND-01: an open initiative's name wins over a page name, and Home shows neither", () => {
    const { unmount } = render(bar("Synthetic initiative", "New Initiative"));
    expect(screen.getByText("Synthetic initiative")).toBeInTheDocument();
    expect(screen.queryByText("New Initiative")).toBeNull();
    unmount();
    render(bar(null));
    expect(screen.queryByRole("link", { name: "Blueprint Studio" })).toBeNull();
    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toHaveTextContent(
      /^Blueprint Studio$/,
    );
  });

  it("FND-17: it passes axe with a page name", async () => {
    const { container } = render(bar(null, "New Initiative"));
    await expectNoAxeViolations(container);
  });

  it("FND-17: it passes axe", async () => {
    const { container } = render(bar("Synthetic initiative"));
    await expectNoAxeViolations(container);
  });
});
