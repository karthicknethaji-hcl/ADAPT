// The routes of the app in M1: Home (a placeholder, built in M2), the catalogue, and not found.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as client from "./api/client";
import App from "./App";

beforeEach(() => {
  vi.spyOn(client, "getActor").mockResolvedValue({
    id: "local",
    name: "Local user",
    initials: "LU",
  });
});
afterEach(() => {
  vi.restoreAllMocks();
  window.history.pushState({}, "", "/");
});

/** The first banner on the page is the real top bar; the catalogue previews come after it. */
function realTopBar(): HTMLElement {
  const [first] = screen.getAllByRole("banner");
  if (!first) throw new Error("no top bar");
  return first;
}

function open(path: string) {
  window.history.pushState({}, "", path);
  return render(<App />);
}

describe("App", () => {
  it("/ shows Home as a placeholder that says it is built in M2, with no count or card", async () => {
    open("/");
    expect(screen.getByRole("heading", { level: 1, name: "Initiatives" })).toBeInTheDocument();
    expect(screen.getByText(/Everything you are working on, in one place\./)).toBeInTheDocument();
    expect(screen.getByText(/built in the next milestone/i)).toBeInTheDocument();
    expect(screen.queryByText("Not recorded")).toBeNull();
    expect(document.title).toBe("Initiatives - Blueprint Studio");
    expect(
      await screen.findByRole("button", { name: /^Account menu for Local user/ }),
    ).toBeInTheDocument();
  });

  it("/catalogue shows the component catalogue inside the shell", async () => {
    open("/catalogue");
    expect(
      screen.getByRole("heading", { level: 1, name: "Component catalogue" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Main" })).toBeInTheDocument();
    expect(document.title).toBe("Component catalogue - Blueprint Studio");
    // The catalogue previews other account menus, so ask the real top bar, the page banner.
    expect(
      await within(realTopBar()).findByRole("button", {
        name: /^Account menu for Local user/,
      }),
    ).toBeInTheDocument();
  });

  it("an unknown address says the page is not found and offers Home", async () => {
    open("/no/such/screen");
    expect(screen.getByRole("heading", { name: "Page not found" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to Home" })).toHaveAttribute("href", "/");
    await screen.findByRole("button", { name: /^Account menu for Local user/ });
  });

  it.each(["/profile", "/preferences", "/signout", "/signed-out", "/restart"])(
    "USR-02: there is no screen at %s",
    async (path) => {
      open(path);
      expect(screen.getByRole("heading", { level: 1, name: "Page not found" })).toBeInTheDocument();
      await screen.findByRole("button", { name: /^Account menu for Local user/ });
    },
  );

  it("FND-13: when the backend is down the shell still renders and the account says why", async () => {
    vi.spyOn(client, "getActor").mockRejectedValue(
      new client.ApiError("The backend could not be reached.", null),
    );
    open("/");
    const account = await screen.findByRole("button", { name: "Account menu" });
    expect(screen.getByRole("heading", { level: 1, name: "Initiatives" })).toBeInTheDocument();
    await userEvent.setup().click(account);
    expect(screen.getByText("The backend could not be reached.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});
