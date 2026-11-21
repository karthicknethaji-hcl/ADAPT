// S-F8 (FND-20, FND-23): Dock is the one bottom region of a screen. F2, F5 (FRM-12, FRM-14): Confirm as
// Baseline and Continue to Discover sit at its right with a hint at its left.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { Button } from "../Button/Button";
import { Dock } from "./Dock";

describe("Dock", () => {
  it("S-F8, F5: the hint comes before the action", () => {
    const { container } = render(
      <Dock
        hint="Baseline version 0.1 is frozen."
        action={<Button>Continue to Discover</Button>}
      />,
    );
    const text = container.textContent;
    expect(text).toBe("Baseline version 0.1 is frozen.Continue to Discover");
    expect(screen.getByRole("button", { name: "Continue to Discover" })).toBeInTheDocument();
  });

  it("S-F8: with a hint and no action it shows only the hint", () => {
    render(<Dock hint="Review the map, refine it if needed, then confirm it as the baseline." />);
    expect(screen.getByText(/Review the map/)).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("S-F8: with an action and no hint it shows only the action", () => {
    render(<Dock action={<Button>Confirm as Baseline</Button>} />);
    expect(screen.getByRole("button", { name: "Confirm as Baseline" })).toBeInTheDocument();
  });

  it("S-F8: a chat slot is drawn above the foot", () => {
    const { container } = render(
      <Dock
        chat={<section aria-label="Refine with AI">Chat here</section>}
        hint="A hint"
        action={<Button>Confirm</Button>}
      />,
    );
    expect(screen.getByRole("region", { name: "Refine with AI" })).toBeInTheDocument();
    expect(container.textContent).toBe("Chat hereA hintConfirm");
  });

  it("FND-17: it passes axe with every part present", async () => {
    const { container } = render(
      <Dock
        chat={<section aria-label="Refine with AI">Chat here</section>}
        hint="A hint"
        action={<Button>Confirm</Button>}
      />,
    );
    await expectNoAxeViolations(container);
  });
});
