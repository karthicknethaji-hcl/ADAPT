// The routes of the app: Home, the catalogue and not found. Home's own scenarios are in HomeScreen.test.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as client from "./api/client";
import App from "./App";
import { response } from "./test/fixtures";

beforeEach(() => {
  vi.spyOn(client, "getActor").mockResolvedValue({
    id: "local",
    name: "Local user",
    initials: "LU",
  });
  vi.spyOn(client, "getInitiatives").mockResolvedValue(response([]));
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
  it("/ shows Home: its title and line, and with no initiative the empty state", async () => {
    open("/");
    expect(screen.getByRole("heading", { level: 1, name: "Initiatives" })).toBeInTheDocument();
    expect(screen.getByText(/Everything you are working on, in one place\./)).toBeInTheDocument();
    expect(await screen.findByRole("heading", { name: "No Initiatives Yet" })).toBeInTheDocument();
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
