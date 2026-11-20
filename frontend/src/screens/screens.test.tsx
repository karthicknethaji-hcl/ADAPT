// FND-17 and .claude/rules/frontend.md: each screen passes axe as a whole page, inside the shell.
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { AppShell } from "../shell";
import { expectNoAxeViolations } from "../test/axe";
import { HomePlaceholder } from "./Home/HomePlaceholder";
import { NotFound } from "./NotFound/NotFound";

const READY = {
  status: "ready",
  actor: { id: "local", name: "Local user", initials: "LU" },
} as const;

function inShell(screenElement: React.ReactElement) {
  return (
    <MemoryRouter>
      <AppShell actor={READY}>{screenElement}</AppShell>
    </MemoryRouter>
  );
}

describe("screens", () => {
  it("HOM-01 (placeholder): Home has one level-one heading and passes axe as a whole page", async () => {
    const { container } = render(inShell(<HomePlaceholder />));
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    await expectNoAxeViolations(container, { wholePage: true });
  });

  it("FND-17: Page not found has a level-one heading and passes axe as a whole page", async () => {
    const { container } = render(inShell(<NotFound />));
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 1, name: "Page not found" })).toBeInTheDocument();
    await expectNoAxeViolations(container, { wholePage: true });
  });
});
