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

  it("UIR-06: the rail has no Navigation heading; Home is in the top row, on the left, with the toggle on its right", () => {
    const { container } = render(rail("/"));
    expect(screen.queryByText("Navigation")).toBeNull();
    const head = container.querySelector("nav > div");
    expect(head).not.toBeNull();
    const kids = Array.from(head?.children ?? []);
    expect(kids[0]).toContainElement(screen.getByRole("link", { name: "Home" }));
    expect(kids[1]).toContainElement(screen.getByRole("button", { name: "Collapse navigation" }));
  });

  it("UIR-06: collapsed, the toggle keeps its name and tooltip, and the rail keeps its two dividers", () => {
    render(
      <MemoryRouter initialEntries={["/"]}>
        <Rail initiative={INITIATIVE} collapsed onToggle={() => {}} />
      </MemoryRouter>,
    );
    expect(screen.getByRole("button", { name: "Expand navigation" })).toHaveAttribute(
      "title",
      "Expand navigation",
    );
    expect(screen.getAllByRole("separator")).toHaveLength(2);
  });

  it("UIR-06, WCAG 2.4.3: pressing the toggle keeps keyboard focus on it: it is the same button before and after", () => {
    const view = (collapsed: boolean) => (
      <MemoryRouter initialEntries={["/"]}>
        <Rail initiative={INITIATIVE} collapsed={collapsed} onToggle={() => {}} />
      </MemoryRouter>
    );
    const { rerender } = render(view(false));
    const toggle = screen.getByRole("button", { name: "Collapse navigation" });
    toggle.focus();
    rerender(view(true));
    const after = screen.getByRole("button", { name: "Expand navigation" });
    expect(after).toBe(toggle);
    expect(after).toHaveFocus();
    // the page order is Home, then the toggle, in both states
    const head = document.querySelector("nav > div");
    expect(head?.firstElementChild).toContainElement(screen.getByRole("link", { name: "Home" }));
    expect(head?.lastElementChild).toContainElement(after);
  });

  it("UIR-06, UIR-08: a divider under the top row and a second one before Deliverables, the phases in one list and Deliverables in another", () => {
    const { container } = render(rail("/"));
    expect(screen.getAllByRole("separator")).toHaveLength(2);
    const lists = container.querySelectorAll("ul");
    expect(lists).toHaveLength(2);
    expect(Array.from(lists[0]?.querySelectorAll("a") ?? []).map((a) => a.textContent)).toEqual([
      "Overview",
      "Frame",
      "Discover",
      "Design and Validate",
      "Decide",
      "Deliver",
    ]);
    expect(Array.from(lists[1]?.querySelectorAll("a") ?? []).map((a) => a.textContent)).toEqual([
      "Deliverables",
    ]);
    // the order in the page: the first divider, the phases, the second divider, Deliverables
    const nav = container.querySelector("nav");
    const order = Array.from(nav?.children ?? []).map((node) => node.tagName);
    expect(order).toEqual(["DIV", "HR", "UL", "HR", "UL"]);
  });

  it("UIR-06: with no initiative open only the top row and one divider are drawn", () => {
    render(
      <MemoryRouter>
        <Rail initiative={null} collapsed={false} onToggle={() => {}} />
      </MemoryRouter>,
    );
    expect(screen.getAllByRole("separator")).toHaveLength(1);
    expect(screen.getAllByRole("link").map((a) => a.textContent)).toEqual(["Home"]);
  });

  it("UIR-07: the initiative's name is not drawn in the rail but is in the navigation's name", () => {
    render(rail("/"));
    expect(screen.queryByText(/Initiative:/)).toBeNull();
    expect(screen.queryByText("Synthetic initiative")).toBeNull();
    expect(
      screen.getByRole("navigation", { name: "Main, Synthetic initiative" }),
    ).toBeInTheDocument();
  });

  it("UIR-07: with no initiative the navigation is just Main", () => {
    render(
      <MemoryRouter>
        <Rail initiative={null} collapsed={false} />
      </MemoryRouter>,
    );
    expect(screen.getByRole("navigation", { name: "Main" })).toBeInTheDocument();
  });

  it("UIR-09: the account card sits last in the rail, after the groups", () => {
    const { container } = render(
      <MemoryRouter>
        <Rail initiative={INITIATIVE} collapsed={false} account={<button>Card</button>} />
      </MemoryRouter>,
    );
    const nav = container.querySelector("nav");
    const last = nav?.lastElementChild;
    expect(last).toContainElement(screen.getByRole("button", { name: "Card" }));
  });

  it("with no toggle (a narrow screen) the rail has neither the button nor a heading", () => {
    render(
      <MemoryRouter>
        <Rail initiative={INITIATIVE} collapsed />
      </MemoryRouter>,
    );
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByText("Navigation")).toBeNull();
  });
});
