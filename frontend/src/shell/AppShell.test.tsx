// Story S-F1 (FND-01 to FND-05) and U1 (USR-01, USR-02): the shell and the account menu, which is the
// user card at the foot of the rail (UIR-09 to UIR-12).
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement, ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { expectNoAxeViolations } from "../test/axe";
import { Heading } from "../ui";
import { AppShell } from "./AppShell";
import { useHelp } from "./useHelp";
import type { ActorState } from "./useActor";

const READY: ActorState = {
  status: "ready",
  actor: { id: "local", name: "Karthick Nethaji", initials: "KN", role: "Discovery consultant" },
};
const INITIATIVE = { id: "ini-00000001", name: "Synthetic initiative" };
const PHASE_ORDER = [
  "Overview",
  "Frame",
  "Discover",
  "Design and Validate",
  "Decide",
  "Deliver",
  "Deliverables",
];

function shell(
  props: {
    initiative?: typeof INITIATIVE | null;
    actor?: ActorState;
    help?: ReactNode;
    onRetry?: () => void;
  } = {},
): ReactElement {
  return (
    <MemoryRouter>
      <AppShell
        actor={props.actor ?? READY}
        initiative={props.initiative ?? null}
        help={props.help}
        onRetryActor={props.onRetry}
      >
        <Heading level={1}>A synthetic screen</Heading>
      </AppShell>
    </MemoryRouter>
  );
}

function railNames(): string[] {
  // With an initiative open the name of the navigation follows Main (UIR-07).
  const nav = screen.getByRole("navigation", { name: /^Main/ });
  return within(nav)
    .getAllByRole("link")
    .map((link) => link.textContent ?? "");
}

describe("S-F1 navigate the shell", () => {
  it("S-F1: with no initiative selected the rail shows Home only", () => {
    render(shell());
    expect(railNames()).toEqual(["Home"]);
  });

  it("S-F1: with an initiative open the rail shows Overview, the five phases and Deliverables in order", () => {
    render(shell({ initiative: INITIATIVE }));
    expect(railNames()).toEqual(["Home", ...PHASE_ORDER]);
    // UIR-07: no caption in the rail; the name is in the navigation's accessible name
    expect(screen.queryByText("Initiative: Synthetic initiative")).toBeNull();
    expect(
      screen.getByRole("navigation", { name: "Main, Synthetic initiative" }),
    ).toBeInTheDocument();
  });

  it("S-F1: collapsing the rail keeps the same items in the same order, each with an accessible name", async () => {
    const user = userEvent.setup();
    render(shell({ initiative: INITIATIVE }));
    await user.click(screen.getByRole("button", { name: "Collapse navigation" }));
    // The label says what pressing does; it carries no aria-expanded too, or a screen reader
    // would read "Expand navigation, expanded".
    const toggle = screen.getByRole("button", { name: "Expand navigation" });
    expect(toggle).not.toHaveAttribute("aria-expanded");
    expect(railNames()).toEqual(["Home", ...PHASE_ORDER]);
    for (const name of ["Home", ...PHASE_ORDER]) {
      expect(screen.getByRole("link", { name })).toBeInTheDocument();
    }
    await user.click(toggle);
    expect(screen.getByRole("button", { name: "Collapse navigation" })).toBeInTheDocument();
  });

  it("FND-17 (reflow): on a narrow screen the rail stays collapsed and offers no toggle", () => {
    document.documentElement.style.setProperty("--breakpoint-narrow", "800px");
    const original = window.matchMedia;
    window.matchMedia = ((query: string) => ({
      matches: query === "(max-width: 800px)",
      addEventListener: () => {},
      removeEventListener: () => {},
    })) as unknown as typeof window.matchMedia;
    try {
      render(shell({ initiative: INITIATIVE }));
      expect(screen.queryByRole("button", { name: /navigation/ })).toBeNull();
      // still the same items, each with its name, only the labels are visually hidden
      expect(railNames()).toEqual(["Home", ...PHASE_ORDER]);
      expect(screen.getByRole("link", { name: "Frame" })).toHaveAttribute("title", "Frame");
    } finally {
      window.matchMedia = original;
      document.documentElement.style.removeProperty("--breakpoint-narrow");
    }
  });

  it("FND-02: every rail link goes to a screen of this initiative", () => {
    render(shell({ initiative: INITIATIVE }));
    expect(screen.getByRole("link", { name: "Design and Validate" })).toHaveAttribute(
      "href",
      "/initiatives/ini-00000001/design",
    );
    expect(screen.getByRole("link", { name: "Home" })).toHaveAttribute("href", "/");
  });

  it("FND-17: the skip link points at a content area that exists and can take focus", async () => {
    const user = userEvent.setup();
    render(shell());
    const skip = screen.getByRole("link", { name: "Skip to main content" });
    expect(skip).toHaveAttribute("href", "#main-content");
    const main = screen.getByRole("main");
    expect(main).toHaveAttribute("id", "main-content");
    await user.tab();
    expect(skip).toHaveFocus();
    main.focus();
    expect(main).toHaveFocus();
  });

  it("FND-01: the breadcrumb is Blueprint Studio, then the initiative name when one is open", () => {
    const { unmount } = render(shell());
    const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(within(crumbs).getAllByRole("listitem")).toHaveLength(1);
    expect(within(crumbs).getByText("Blueprint Studio")).toHaveAttribute("aria-current", "page");
    unmount();
    render(shell({ initiative: INITIATIVE }));
    const open = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(
      within(open)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(["Blueprint Studio", "/Synthetic initiative"]);
    expect(within(open).getByRole("link", { name: "Blueprint Studio" })).toHaveAttribute(
      "href",
      "/",
    );
  });

  it("USR-02: the page has no Restart Prototype or Signed Out text", () => {
    render(shell());
    expect(screen.queryByText(/Restart Prototype/i)).toBeNull();
    expect(screen.queryByText(/Signed Out/i)).toBeNull();
  });

  it("FND-17: a skip link, one main landmark, one banner and the navigation are all present", () => {
    render(shell());
    expect(screen.getByRole("link", { name: "Skip to main content" })).toHaveAttribute(
      "href",
      "#main-content",
    );
    expect(screen.getAllByRole("main")).toHaveLength(1);
    expect(screen.getAllByRole("banner")).toHaveLength(1);
  });

  it("FND-17: the shell passes axe as a whole page, collapsed or not, with help open or closed", async () => {
    const user = userEvent.setup();
    const { container } = render(shell({ initiative: INITIATIVE }));
    await expectNoAxeViolations(container, { wholePage: true });
    await user.click(screen.getByRole("button", { name: "Collapse navigation" }));
    await user.click(screen.getByRole("button", { name: "Help" }));
    await expectNoAxeViolations(container, { wholePage: true });
  });
});

describe("U1 account items are honest", () => {
  // Expanded the card is named by what it shows; collapsed, by its label. Both hold the name.
  const card = () => screen.getByRole("button", { name: /Karthick Nethaji/ });

  it("UIR-09: the user card is in the rail, shows the initials, the name and the role", () => {
    render(shell());
    const rail = screen.getByRole("navigation", { name: "Main" });
    expect(within(rail).getByRole("button", { name: /Karthick Nethaji/ })).toBe(card());
    expect(card()).toHaveTextContent("KN");
    expect(card()).toHaveTextContent("Karthick Nethaji");
    expect(card()).toHaveTextContent("Discovery consultant");
  });

  it("UIR-11: the card is the only account control: the top bar has none", () => {
    render(shell());
    expect(screen.getAllByRole("button", { name: /Karthick Nethaji/ })).toHaveLength(1);
    const banner = screen.getByRole("banner");
    expect(within(banner).queryByRole("button", { name: /Karthick Nethaji|Account/ })).toBeNull();
  });

  it("WCAG 2.5.3: expanded, the card is named by every word it shows: initials, name and role", () => {
    render(shell());
    expect(card()).toHaveAccessibleName("KN Karthick Nethaji Discovery consultant");
    expect(card()).not.toHaveAttribute("aria-label");
  });

  it("WCAG 2.5.3: collapsed, the circle shows only the initials, so its label holds them and the name", async () => {
    const user = userEvent.setup();
    render(shell({ initiative: INITIATIVE }));
    await user.click(screen.getByRole("button", { name: "Collapse navigation" }));
    expect(card()).toHaveAccessibleName("Account menu for Karthick Nethaji KN");
  });

  it("UIR-10: a blank role says Not recorded", () => {
    render(
      shell({
        actor: {
          status: "ready",
          actor: { id: "local", name: "Karthick Nethaji", initials: "KN", role: null },
        },
      }),
    );
    expect(card()).toHaveTextContent("Not recorded");
  });

  it("UIR-12: collapsed, the card is the initials alone, still named, and its menu still opens", async () => {
    const user = userEvent.setup();
    render(shell({ initiative: INITIATIVE }));
    await user.click(screen.getByRole("button", { name: "Collapse navigation" }));
    expect(card()).toHaveTextContent("KN");
    expect(card()).not.toHaveTextContent("Discovery consultant");
    expect(card()).toHaveAttribute("title", expect.stringContaining("Karthick Nethaji"));
    await user.click(card());
    expect(screen.getAllByRole("menuitem")).toHaveLength(3);
  });

  it("U1: the menu names the user and says there is no sign-in", async () => {
    const user = userEvent.setup();
    render(shell());
    await user.click(card());
    const menu = screen.getByRole("menu", { name: /^Account menu for Karthick Nethaji/ });
    expect(menu).toBeInTheDocument();
    expect(screen.getByText("Working on this computer. There is no sign-in.")).toBeInTheDocument();
  });

  it("U1, UIR-09: Profile, Settings and Sign Out are disabled and each says Not available in this version", async () => {
    const user = userEvent.setup();
    render(shell());
    await user.click(card());
    for (const name of ["Profile", "Settings", "Sign Out"]) {
      const item = screen.getByRole("menuitem", { name: new RegExp(name) });
      expect(item).toHaveAttribute("aria-disabled", "true");
      expect(item).toHaveAccessibleDescription("Not available in this version");
    }
    expect(screen.queryByRole("menuitem", { name: /Preferences/ })).toBeNull();
    expect(screen.getAllByText("Not available in this version")).toHaveLength(3);
    expect(screen.getAllByRole("menuitem")).toHaveLength(3); // no other account control
  });

  it("S-F1, U1: clicking Sign Out does nothing, and no Signed Out screen appears", async () => {
    const user = userEvent.setup();
    render(shell());
    await user.click(card());
    await user.click(screen.getByRole("menuitem", { name: /Sign Out/ }));
    expect(screen.getByRole("menu")).toBeInTheDocument();
    expect(screen.queryByText(/signed out/i)).toBeNull();
    expect(screen.getByRole("heading", { name: "A synthetic screen" })).toBeInTheDocument();
  });

  it("FND-13: a failure offers Retry, and pressing it asks again", async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();
    render(
      shell({ actor: { status: "error", message: "The backend could not be reached." }, onRetry }),
    );
    await user.click(screen.getByRole("button", { name: "Account menu" }));
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it("there is no Retry when the user loaded", async () => {
    const user = userEvent.setup();
    render(shell({ onRetry: () => {} }));
    await user.click(card());
    expect(screen.queryByRole("button", { name: "Retry" })).toBeNull();
  });

  it("FND-06: while the user is loading, or if it fails, the name is Not recorded and the failure is said", async () => {
    const user = userEvent.setup();
    const { unmount } = render(shell({ actor: { status: "loading" } }));
    await user.click(screen.getByRole("button", { name: "Account menu" }));
    expect(screen.getByText("Not recorded")).toBeInTheDocument();
    unmount();
    render(shell({ actor: { status: "error", message: "The backend could not be reached." } }));
    await user.click(screen.getByRole("button", { name: "Account menu" }));
    expect(screen.getByText("The backend could not be reached.")).toBeInTheDocument();
    expect(screen.getByText("Not recorded")).toBeInTheDocument();
  });
});
describe("FND-04 the right-hand panel", () => {
  it("opens as Help with a label naming the mode, says there is no help yet, and closes", async () => {
    const user = userEvent.setup();
    render(shell());
    const button = screen.getByRole("button", { name: "Help" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("complementary")).toBeNull();
    await user.click(button);
    const panel = screen.getByRole("complementary", { name: "Help" });
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(button).toHaveAttribute("aria-controls", panel.id);
    expect(within(panel).getByRole("heading", { name: "Help" })).toBeInTheDocument();
    expect(
      within(panel).getByText("Help is not available for this screen yet."),
    ).toBeInTheDocument();
    await user.click(within(panel).getByRole("button", { name: "Close" }));
    expect(screen.queryByRole("complementary")).toBeNull();
  });

  it("FND-04: a screen says its own Help with useHelp, and the Help goes with the screen", async () => {
    const user = userEvent.setup();
    const screenHelp = <p>What this screen is for.</p>;
    function HelpfulScreen() {
      useHelp(screenHelp);
      return <Heading level={1}>A helpful screen</Heading>;
    }
    const withScreen = (show: boolean) => (
      <MemoryRouter>
        <AppShell actor={READY} initiative={null}>
          {show ? <HelpfulScreen /> : <Heading level={1}>Another screen</Heading>}
        </AppShell>
      </MemoryRouter>
    );
    const { rerender } = render(withScreen(true));
    await user.click(screen.getByRole("button", { name: "Help" }));
    const panel = screen.getByRole("complementary", { name: "Help" });
    expect(within(panel).getByText("What this screen is for.")).toBeInTheDocument();
    expect(within(panel).queryByText(/not available for this screen yet/)).toBeNull();
    rerender(withScreen(false));
    expect(within(panel).queryByText("What this screen is for.")).toBeNull();
    expect(
      within(panel).getByText("Help is not available for this screen yet."),
    ).toBeInTheDocument();
  });

  it("FND-17: focus moves into the panel when it opens and back to the Help button when it closes", async () => {
    const user = userEvent.setup();
    render(shell());
    const button = screen.getByRole("button", { name: "Help" });
    await user.click(button);
    expect(screen.getByRole("complementary", { name: "Help" })).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Close" }));
    expect(button).toHaveFocus();
  });

  it("FND-17: Escape closes the panel and gives focus back to the Help button", async () => {
    const user = userEvent.setup();
    render(shell());
    const button = screen.getByRole("button", { name: "Help" });
    await user.click(button);
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("complementary")).toBeNull();
    expect(button).toHaveFocus();
  });

  it("a screen can supply its own help, and the panel then shows it instead of the default", async () => {
    const user = userEvent.setup();
    render(shell({ help: <p>Synthetic help for this screen.</p> }));
    await user.click(screen.getByRole("button", { name: "Help" }));
    expect(screen.getByText("Synthetic help for this screen.")).toBeInTheDocument();
    expect(screen.queryByText("Help is not available for this screen yet.")).toBeNull();
  });
});
