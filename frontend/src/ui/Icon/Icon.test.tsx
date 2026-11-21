// FND-25: one icon component, one set. FND-17: an icon beside text is decorative.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { ICON_NAMES, Icon } from "./Icon";

describe("Icon", () => {
  it("FND-25: every registered name renders", () => {
    for (const name of ICON_NAMES) {
      const { container, unmount } = render(<Icon name={name} />);
      expect(container.querySelector("svg"), name).not.toBeNull();
      unmount();
    }
  });

  it("FND-25, F4, S-F8: the map's disclosure signs (plus, minus) and the Refine composer's send arrow are in the set", () => {
    // The tree's toggle shows plus or minus (FRM-14) and the Refine composer sends with an arrow
    // (FRM-16): both come from the one set, never an inline drawing.
    expect(ICON_NAMES).toEqual(expect.arrayContaining(["plus", "minus", "send"]));
    for (const name of ["minus", "send"] as const) {
      const { container, unmount } = render(<Icon name={name} />);
      expect(container.querySelector("svg"), name).not.toBeNull();
      unmount();
    }
  });

  it("FND-17: an icon beside text is hidden from screen readers", () => {
    const { container } = render(<Icon name="check" />);
    expect(container.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("FND-17: an icon that stands alone is announced by its label", async () => {
    const { container } = render(<Icon name="help" label="Help" />);
    expect(screen.getByRole("img", { name: "Help" })).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });
});
