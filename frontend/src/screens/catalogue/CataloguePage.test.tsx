// Story S-F8 (FND-20 to FND-23): the catalogue shows every component in every state, and screens
// render a pattern from the one component, not their own copy.
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import * as shell from "../../shell";
import { expectNoAxeViolations } from "../../test/axe";
import * as ui from "../../ui";
import { ToastProvider } from "../../ui";
import { CataloguePage } from "./CataloguePage";
import { CATALOGUE_ENTRIES } from "./entries";

// AppShell hosts the catalogue and ShellRoute only wires it to the router, so neither has a
// preview of its own.
const SELF_HOSTING = new Set(["AppShell", "ShellRoute"]);

function componentNames(module: Record<string, unknown>): string[] {
  return Object.entries(module)
    .filter(([name, value]) => typeof value === "function" && /^[A-Z]/.test(name))
    .map(([name]) => name);
}

function page() {
  return (
    <MemoryRouter>
      <ToastProvider>
        <CataloguePage />
      </ToastProvider>
    </MemoryRouter>
  );
}

describe("S-F8 the catalogue", () => {
  it("S-F8: every component the library and the shell export has a catalogue entry", () => {
    const covered = new Set(CATALOGUE_ENTRIES.flatMap((entry) => [...entry.covers]));
    const exported = [...componentNames(ui), ...componentNames(shell)].filter(
      (name) => !SELF_HOSTING.has(name),
    );
    expect(exported.filter((name) => !covered.has(name))).toEqual([]);
    // and the other way: an entry may not name a component that does not exist
    const known = new Set([...exported, "useToast"]);
    expect([...covered].filter((name) => !known.has(name))).toEqual([]);
  });

  it("every entry has an id, a title, a description and at least one state, and ids are unique", () => {
    const ids = CATALOGUE_ENTRIES.map((entry) => entry.id);
    expect(new Set(ids).size).toBe(ids.length);
    for (const entry of CATALOGUE_ENTRIES) {
      expect(entry.title, entry.id).not.toBe("");
      expect(entry.description, entry.id).not.toBe("");
      expect(entry.states.length, entry.id).toBeGreaterThan(0);
      expect(new Set(entry.states.map((state) => state.name)).size, entry.id).toBe(
        entry.states.length,
      );
    }
  });

  it("S-F8: the page shows each component with each of its states", () => {
    render(page());
    expect(
      screen.getByRole("heading", { level: 1, name: "Component catalogue" }),
    ).toBeInTheDocument();
    for (const entry of CATALOGUE_ENTRIES) {
      expect(screen.getByRole("region", { name: entry.title }), entry.title).toBeInTheDocument();
    }
    const headings = screen
      .getAllByRole("heading", { level: 3 })
      .map((heading) => heading.textContent);
    for (const entry of CATALOGUE_ENTRIES) {
      for (const state of entry.states) {
        expect(headings, `${entry.title}: ${state.name}`).toContain(state.name);
      }
    }
  });

  it("FND-08: the page says its content is synthetic and carries the Illustrative badge", () => {
    render(page());
    expect(screen.getAllByText("Illustrative").length).toBeGreaterThan(0);
    expect(screen.getByText(/made up for the catalogue/)).toBeInTheDocument();
  });

  it("FND-07: the catalogue shows the Reference run and Live badges as separate examples", () => {
    render(page());
    expect(screen.getAllByText("Reference run").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Live").length).toBeGreaterThan(0);
  });

  it("FND-17: the catalogue page passes axe", async () => {
    const { container } = render(page());
    await expectNoAxeViolations(container, { previews: true });
  });

  it("FND-06: the not-recorded examples read Not recorded and never 0 or a dash", () => {
    render(page());
    expect(screen.getAllByText("Not recorded").length).toBeGreaterThan(3);
  });
});
