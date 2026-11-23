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

// The states the design defines, kept here and not in the entries, so that deleting a state from
// an entry fails this test. The entry's own list of what it shows can never catch that.
const REQUIRED_STATES: Record<string, string[]> = {
  field: [
    "Plain",
    "With a hint, required",
    "With an error",
    "Disabled",
    "Select",
    "Select, with an error",
    "Select, disabled",
  ],
  segmented: ["Cards and List", "Joined, the first chosen", "Joined, the second chosen"],
  textarea: ["Plain, four rows", "With a hint, required", "With an error", "Disabled"],
  pickortype: ["Plain, with a hint", "With a value from outside the list", "With an error"],
  taginput: [
    "Empty",
    "With tags",
    "Focused",
    "Refused, with the error shown by the Field",
    "At the most",
    "Disabled",
  ],
  filedrop: [
    "Empty",
    "Roomy, with several paragraphs, as the evidence screen draws it",
    "A file held over the zone",
    "Checking the file",
    "Disabled",
    "With a link under the row",
  ],
  actionrow: ["Hint and a disabled action", "Hint and the action ready", "No hint"],
  tabs: [
    "Three tabs",
    "Underline look, as the Discover findings strip",
    "Underline look, with a status chip at the right end of the strip",
    "Underline look, with an approved (green) status chip",
    "Underline look, with the trailing slot empty",
    "The second tab selected",
  ],
  popover: ["Closed", "Open, with the RACI key"],
  artefacttitle: [
    "Baseline confirmed, with the counts",
    "Map to Confirm",
    "A draft of the next version",
    "Approved, in green",
    "No status",
  ],
  checkbox: ["Not ticked", "Ticked", "Disabled, with the reason"],
  coveragebar: [
    "All read as text",
    "Mixed, as a table row",
    "With pages that cannot be read",
    "Total, with the legend",
    "Zero pages",
    "Not recorded",
  ],
  menu: ["Closed", "Open", "Open, with a disabled item"],
  page: ["A page with a header and a panel", "A panel on the surface tone"],
  empty: ["With an action", "Without an action"],
  banner: [
    "Error with Retry",
    "Run-in note, amber, no icon",
    "Run-in note, teal, with a check",
    "Run-in note, teal, no icon",
  ],
  stat: ["Not recorded", "A bar, not recorded"],
  strip: [
    "Every state",
    "The reference initiative: Frame supplied, Discover current",
    "Five phases",
  ],
  badge: ["reference", "live", "illustrative", "synthetic"],
  stages: ["Mid-run, as the prototype draws it", "Every state"],
  run: [
    "Running, live",
    "Running, a reference run, worded as the prototype words it",
    "With counts, some not recorded",
  ],
  card: [
    "Card",
    "Initiative card, no phase recorded",
    "Initiative card, nothing recorded",
    "Initiative card, with a menu",
    "Initiative card, synthetic",
    "Initiative card, supplied map with a notice",
  ],
  table: [
    "With rows",
    "Compact, with a control and a bar in a row, the narrow columns fitted to their content",
    "Empty",
  ],
  evidence: [
    "Stated, high confidence, verified",
    "Inferred, low confidence, spot-check pending",
    "Not stated in source, added by a person",
    "Medium confidence, edited, verified by a person",
    "Values not recorded",
    "Rejected by a verifier",
    "Verify externally",
  ],
  review: ["A verifier rejected the unit"],
  topbar: [
    "No initiative open",
    "An initiative open",
    "A page name after Blueprint Studio",
    "Help open",
  ],
  accountcard: ["Name and role", "No role recorded", "Collapsed: the circle alone", "No user yet"],
  usermenu: [
    "Ready",
    "Open: the local user and the three disabled items",
    "No role recorded",
    "Collapsed: the circle alone",
    "Collapsed and open: the menu beside the circle",
    "The user is still loading",
    "The user could not be loaded",
  ],
  rail: [
    "No initiative, expanded",
    "An initiative, expanded",
    "An initiative, a page current",
    "An initiative, collapsed",
    "A narrow screen: collapsed with no toggle",
  ],
  sidepanel: [
    "Help, with nothing to say yet",
    "Help, with content",
    "Details, with a chip and a detail list",
    "Details, a long name on one line",
    "Details, without a chip",
  ],
  phasebar: [
    "Describe current",
    "Review and Confirm current",
    "All done, with Download",
    "With the Live badge",
    "With the Reference run badge",
    "Without a badge",
  ],
  stepnav: [
    "First step current",
    "Second step current, the done step is a button",
    "Third step current",
    "All done",
  ],
  downloadmenu: [
    "Closed",
    "Open, one format",
    "Open, two formats",
    "Open, a format that is not available",
  ],
  idchip: ["A group number", "A sub-capability number"],
  detaillist: ["Status, basis and why", "A value not recorded"],
  sectionlabel: ["The first label and a later one"],
  screenframe: ["Header, scrolling body and dock", "Centred body", "No dock"],
  dock: ["Hint and action", "Hint only", "With a chat slot"],
  refinedock: [
    "Collapsed",
    "Collapsed, with proposals to review",
    "Open and empty, with the four suggestion pills",
    "With a conversation and a pending proposal",
    "Thinking, with a stage name",
    "An applied proposal, with Undo",
    "A discarded and an undone proposal",
    "A failed answer, with Retry",
    "A refused send, with the error line",
    "In a narrow container, with long text",
  ],
  capabilitytree: [
    "Collapsed",
    "One group expanded",
    "Fully expanded",
    "A row selected",
    "With chips",
  ],
  icon: ["Every icon"],
  button: ["Inverse (on a navy bar)", "Pill, pressed and not pressed"],
  chip: ["All variants"],
  text: ["Headings", "Text"],
  layout: ["Stack", "Cluster", "Grid"],
  stepbadge: ["Every kind", "Dimmed"],
  stepcard: [
    "Default (point at it or tab to it to show its connect buttons)",
    "Selected, with its connect buttons shown",
    "Connect source",
    "Connect target (dashed amber edge)",
    "Unavailable while connecting, with its reason",
    "Start step, a pill",
    "Added step, dashed grey, not in the source",
    "Role or stage not stated, dashed grey",
    "Dimmed by a filter",
    "Rejected",
    "Every badge on one card",
    "A long label, clamped to two lines",
    "Source not recorded",
  ],
  connectbar: ["Choose the next step", "Choose the previous step"],
  swimlane: [
    "Stated and added flows, nothing selected",
    "A step selected, with its arrows' remove buttons",
    "Backward flows drawn, dotted with a hollow head",
    "Backward flows not drawn, counted in the legend",
    "Connect mode, from SY-03 to a next step",
    "Dimmed steps and a rejected step",
    "Role and stage not stated, in a trailing lane and column",
    "Bands, one per variant, each with its own stage header",
    "No steps",
  ],
  radiocardgroup: [
    "Two choices, none chosen",
    "Two choices, the second chosen",
    "A list with a name, a fit line, notes and chips, the first chosen",
    "A list, none chosen",
    "Disabled, as a confirmed version shows it",
  ],
  filterchips: [
    "None on",
    "One on",
    "Two on",
    "With a Not Recorded chip, shown only when some rows have no value",
  ],
  "swimlane-scale": ["Synthetic data, with the mode and backward-flow toggles and the readout"],
};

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
    // Every entry is rendered at once, so the page grows with the library: it needs more than the
    // default 5 s when the whole suite runs in parallel.
  }, 30_000);

  it("S-F8: every state the design defines is still in the catalogue (deleting one fails here)", () => {
    for (const [id, names] of Object.entries(REQUIRED_STATES)) {
      const entry = CATALOGUE_ENTRIES.find((candidate) => candidate.id === id);
      expect(entry, `entry ${id}`).toBeDefined();
      const shown = (entry?.states ?? []).map((state) => state.name);
      for (const name of names) expect(shown, `${id}: ${name}`).toContain(name);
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

  // The page holds every component in every state, so axe has a lot to read: it gets a long
  // timeout, because under a busy machine it takes longer than the five seconds of the default.
  it("FND-17: the catalogue page passes axe", async () => {
    const { container } = render(page());
    await expectNoAxeViolations(container, { previews: true });
  }, 30000);

  it("FND-06: the not-recorded examples read Not recorded and never 0 or a dash", () => {
    render(page());
    expect(screen.getAllByText("Not recorded").length).toBeGreaterThan(3);
  });
});
