// DIS-17 (Checks in the Details panel): a pass and a warning differ by shape and by words, never by
// colour alone.
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoAxeViolations } from "../../test/axe";
import { CheckList } from "./CheckList";

describe("CheckList", () => {
  it("DIS-17: each line says in words whether it passed or needs a look", async () => {
    const { container } = render(
      <CheckList
        label="Checks on SY-01"
        items={[
          { ok: true, text: "Quote found on page 3" },
          { ok: false, text: "The page has not been checked by a person" },
        ]}
      />,
    );
    const items = within(screen.getByRole("list", { name: "Checks on SY-01" })).getAllByRole(
      "listitem",
    );
    expect(
      within(items[0] as HTMLElement).getByRole("img", { name: "Passed" }),
    ).toBeInTheDocument();
    expect(
      within(items[1] as HTMLElement).getByRole("img", { name: "Needs a look" }),
    ).toBeInTheDocument();
    await expectNoAxeViolations(container);
  });
});
