// FND-02, FND-17: the rail marks the current page in a way that does not depend on colour.
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { Rail } from "./Rail";

const INITIATIVE = { id: "ini-00000001", name: "Synthetic initiative" };

function rail(path: string, previewActivePath?: string) {
  return (
    <MemoryRouter initialEntries={[path]}>
      <Rail
        initiative={INITIATIVE}
        collapsed={false}
        onToggle={() => {}}
        previewActivePath={previewActivePath}
      />
    </MemoryRouter>
  );
}

describe("Rail", () => {
  it("FND-17: the link for the current page says so (aria-current) and is marked active", () => {
    render(rail("/initiatives/ini-00000001/frame"));
    const current = screen.getByRole("link", { name: "Frame" });
    expect(current).toHaveAttribute("aria-current", "page");
    expect(current.className).toContain("active");
    const other = screen.getByRole("link", { name: "Discover" });
    expect(other).not.toHaveAttribute("aria-current");
    expect(other.className).not.toContain("active");
  });

  it("FND-02: Home is current only at the root, not on every page", () => {
    render(rail("/initiatives/ini-00000001/frame"));
    expect(screen.getByRole("link", { name: "Home" })).not.toHaveAttribute("aria-current");
  });

  it("the catalogue preview can name the current page without a router location", () => {
    render(rail("/catalogue", "/initiatives/ini-00000001/discover"));
    expect(screen.getByRole("link", { name: "Discover" }).className).toContain("active");
    expect(screen.getByRole("link", { name: "Frame" }).className).not.toContain("active");
  });

  it("FND-02: the toggle is icon only: the words are its name and tooltip, not visible text", () => {
    render(rail("/"));
    const toggle = screen.getByRole("button", { name: "Collapse navigation" });
    expect(toggle).toHaveAttribute("title", "Collapse navigation");
    expect(toggle.className).toContain("iconOnly");
    expect(toggle).not.toHaveAttribute("aria-expanded");
  });

  it("FND-02: expanded, the rail is headed Navigation; collapsed, only the toggle is left", () => {
    const { rerender } = render(rail("/"));
    expect(screen.getByText("Navigation")).toBeInTheDocument();
    rerender(
      <MemoryRouter initialEntries={["/"]}>
        <Rail initiative={INITIATIVE} collapsed onToggle={() => {}} />
      </MemoryRouter>,
    );
    expect(screen.queryByText("Navigation")).toBeNull();
    expect(screen.getByRole("button", { name: "Expand navigation" })).toHaveAttribute(
      "title",
      "Expand navigation",
    );
  });

  it("with no toggle (a narrow screen) the rail has neither the button nor the heading", () => {
    render(
      <MemoryRouter>
        <Rail initiative={INITIATIVE} collapsed />
      </MemoryRouter>,
    );
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByText("Navigation")).toBeNull();
  });
});
