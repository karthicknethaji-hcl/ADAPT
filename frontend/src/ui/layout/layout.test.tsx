// FND-24: an inline style exists only inside the layout helpers, and only as a space-scale step.
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Cluster } from "./Cluster";
import { Grid } from "./Grid";
import { Stack } from "./Stack";

function gapOf(container: HTMLElement): string {
  const element = container.firstElementChild;
  if (!(element instanceof HTMLElement)) throw new Error("nothing rendered");
  return element.style.gap;
}

describe("layout helpers", () => {
  it("FND-24: Stack turns a space step into a token variable, never a raw size", () => {
    expect(gapOf(render(<Stack gap="5">x</Stack>).container)).toBe("var(--space-5)");
  });

  it("Cluster and Grid do the same", () => {
    expect(gapOf(render(<Cluster gap="1">x</Cluster>).container)).toBe("var(--space-1)");
    expect(gapOf(render(<Grid gap="6">x</Grid>).container)).toBe("var(--space-6)");
  });

  it("render the element they are asked for, so lists stay lists", () => {
    const { container } = render(
      <Stack as="ul">
        <li>one</li>
      </Stack>,
    );
    expect(container.querySelector("ul > li")).not.toBeNull();
  });
});
