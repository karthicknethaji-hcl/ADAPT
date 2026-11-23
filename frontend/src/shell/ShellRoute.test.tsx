// FND-17: a route change moves focus to the new screen's title, so a keyboard or screen reader user
// is told the page changed. The first load does not steal focus.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client";
import { ShellRoute } from "./ShellRoute";

afterEach(() => {
  vi.restoreAllMocks();
});

function mockActor() {
  vi.spyOn(client, "getActor").mockResolvedValue({
    id: "local",
    name: "Local user",
    initials: "LU",
    role: "Discovery consultant",
  });
}

describe("ShellRoute", () => {
  it("FND-17: the first load leaves focus alone", async () => {
    mockActor();
    render(
      <MemoryRouter initialEntries={["/"]}>
        <Routes>
          <Route element={<ShellRoute />}>
            <Route path="/" element={<h1>First screen</h1>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    await screen.findByRole("heading", { name: "First screen" });
    expect(document.body).toHaveFocus();
  });

  it("FND-17: navigating moves focus to the new screen's title", async () => {
    mockActor();
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/"]}>
        <Routes>
          <Route element={<ShellRoute />}>
            <Route path="/" element={<Link to="/second">Go to the second screen</Link>} />
            <Route path="/second" element={<h1>Second screen</h1>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    await user.click(await screen.findByRole("link", { name: "Go to the second screen" }));
    expect(await screen.findByRole("heading", { name: "Second screen" })).toHaveFocus();
  });

  it("FND-01, FRM-01: on the New Initiative form the breadcrumb is Blueprint Studio / New Initiative", async () => {
    mockActor();
    render(
      <MemoryRouter initialEntries={["/initiatives/new"]}>
        <Routes>
          <Route element={<ShellRoute />}>
            <Route path="/initiatives/new" element={<h1>New Initiative</h1>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    const crumbs = await screen.findByRole("navigation", { name: "Breadcrumb" });
    expect(crumbs).toHaveTextContent("Blueprint Studio/New Initiative");
    expect(screen.getByRole("link", { name: "Blueprint Studio" })).toBeInTheDocument();
  });

  it("FND-01: on Home and on other pages the breadcrumb is Blueprint Studio alone", async () => {
    mockActor();
    render(
      <MemoryRouter initialEntries={["/"]}>
        <Routes>
          <Route element={<ShellRoute />}>
            <Route path="/" element={<h1>Home screen</h1>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    const crumbs = await screen.findByRole("navigation", { name: "Breadcrumb" });
    expect(crumbs).toHaveTextContent(/^Blueprint Studio$/);
  });

  it("FND-17: a screen with no title gets focus on the content area instead", async () => {
    mockActor();
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/"]}>
        <Routes>
          <Route element={<ShellRoute />}>
            <Route path="/" element={<Link to="/bare">Go bare</Link>} />
            <Route path="/bare" element={<p>No title here</p>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    await user.click(await screen.findByRole("link", { name: "Go bare" }));
    expect(await screen.findByText("No title here")).toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveFocus();
  });
});
