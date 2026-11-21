// What Home does with the list (spec 03 HOM-03, HOM-05, HOM-09; stories H2 and H3; M2 gap 15).
import { describe, expect, it } from "vitest";
import { homeEntry, referenceEntry } from "../../test/fixtures";
import {
  attentionItems,
  computedNote,
  computedText,
  openItemsText,
  currentPhaseName,
  openPath,
  tileLabel,
  totals,
  updatedText,
  visibleInitiatives,
  whereTheyAre,
  type Query,
} from "./homeModel";

const ALL: Query = { search: "", phase: "all", sort: "updated" };

const frame = homeEntry({
  id: "ini-00000003",
  name: "Alpha frame",
  industry: "Insurance",
  phases: ["current", "todo", "todo", "todo", "todo"],
  updated_at: "2026-11-20T10:00:00.000Z",
});
const discover = homeEntry({
  id: "ini-00000004",
  name: "Bravo discover",
  industry: "Retail",
  phases: ["done", "current", "todo", "todo", "todo"],
  updated_at: "2026-11-21T09:00:00.000Z",
});
const design = homeEntry({
  id: "ini-00000005",
  name: "charlie design",
  industry: null,
  phases: ["done", "done", "current", "todo", "todo"],
  updated_at: "2026-11-19T09:00:00.000Z",
});
const LIST = [frame, discover, design];

describe("the current phase", () => {
  it("is the first phase marked current, so a supplied Frame does not hide Discover", () => {
    expect(currentPhaseName(referenceEntry())).toBe("Discover");
    expect(currentPhaseName(frame)).toBe("Frame");
    expect(currentPhaseName(design)).toBe("Design and Validate");
  });

  it("is the furthest phase done when none is current", () => {
    const done = homeEntry({ phases: ["done", "done", "todo", "todo", "todo"] });
    expect(currentPhaseName(done)).toBe("Discover");
  });

  it("is not recorded when nothing is current or done (a supplied phase alone: spec 03 line 159)", () => {
    expect(
      currentPhaseName(homeEntry({ phases: ["supplied", "todo", "todo", "todo", "todo"] })),
    ).toBeNull();
  });
});

describe("filter, search and sort (HOM-05, H3)", () => {
  it("H3: filtering to Discover keeps only the initiatives currently in Discover", () => {
    const shown = visibleInitiatives(LIST, { ...ALL, phase: "Discover" });
    expect(shown.map((e) => e.name)).toEqual(["Bravo discover"]);
  });

  it("H3: the reference initiative, Frame supplied and Discover current, is in Discover", () => {
    const shown = visibleInitiatives([referenceEntry(), ...LIST], { ...ALL, phase: "Discover" });
    expect(shown.map((e) => e.name).sort()).toEqual(["Bravo discover", "SWIFT PTW"]);
  });

  it("search matches the name or the industry, whatever the case", () => {
    expect(visibleInitiatives(LIST, { ...ALL, search: "ALPHA" }).map((e) => e.name)).toEqual([
      "Alpha frame",
    ]);
    expect(visibleInitiatives(LIST, { ...ALL, search: "retail" }).map((e) => e.name)).toEqual([
      "Bravo discover",
    ]);
    expect(visibleInitiatives(LIST, { ...ALL, search: "  insur " }).map((e) => e.name)).toEqual([
      "Alpha frame",
    ]);
  });

  it("H3: a search that matches nothing gives an empty list", () => {
    expect(visibleInitiatives(LIST, { ...ALL, search: "zzz" })).toEqual([]);
  });

  it("a missing industry never matches and never breaks the search", () => {
    expect(visibleInitiatives(LIST, { ...ALL, search: "null" })).toEqual([]);
  });

  it("search and phase filter combine", () => {
    expect(visibleInitiatives(LIST, { ...ALL, search: "design", phase: "Discover" })).toEqual([]);
  });

  it("H3: Recently Updated is newest first", () => {
    expect(visibleInitiatives(LIST, ALL).map((e) => e.name)).toEqual([
      "Bravo discover",
      "Alpha frame",
      "charlie design",
    ]);
  });

  it("Name is A to Z, whatever the case", () => {
    expect(visibleInitiatives(LIST, { ...ALL, sort: "name" }).map((e) => e.name)).toEqual([
      "Alpha frame",
      "Bravo discover",
      "charlie design",
    ]);
  });

  it("H3: Furthest Along puts the furthest phase first", () => {
    expect(visibleInitiatives(LIST, { ...ALL, sort: "furthest" }).map((e) => e.name)).toEqual([
      "charlie design",
      "Bravo discover",
      "Alpha frame",
    ]);
  });

  it("Furthest Along breaks a tie by phases finished or supplied, then by name", () => {
    const supplied = homeEntry({
      id: "ini-00000006",
      name: "Delta",
      phases: ["supplied", "current", "todo", "todo", "todo"],
    });
    const plain = homeEntry({
      id: "ini-00000007",
      name: "Echo",
      phases: ["todo", "current", "todo", "todo", "todo"],
    });
    const twin = homeEntry({
      id: "ini-00000008",
      name: "Bravo twin",
      phases: ["todo", "current", "todo", "todo", "todo"],
    });
    const shown = visibleInitiatives([plain, supplied, twin], { ...ALL, sort: "furthest" });
    expect(shown.map((e) => e.name)).toEqual(["Delta", "Bravo twin", "Echo"]);
  });

  it("the same updated time falls back to the name, so the order is stable", () => {
    const a = homeEntry({ id: "ini-00000009", name: "Same b" });
    const b = homeEntry({ id: "ini-0000000a", name: "Same a" });
    expect(visibleInitiatives([a, b], ALL).map((e) => e.name)).toEqual(["Same a", "Same b"]);
  });

  it("it returns a new list and leaves the one it was given as it was", () => {
    const given = [...LIST];
    visibleInitiatives(given, { ...ALL, sort: "name" });
    expect(given).toEqual(LIST);
  });
});

describe("updatedText (spec 03 section 5.2)", () => {
  const now = new Date("2026-11-21T12:00:00.000Z");
  const at = (milliseconds: number) => new Date(now.getTime() - milliseconds).toISOString();
  const minute = 60_000;
  const hour = 60 * minute;
  const day = 24 * hour;

  it.each([
    [0, "Updated just now"],
    [30_000, "Updated just now"],
    [-5_000, "Updated just now"],
    [minute, "Updated 1 minute ago"],
    [59 * minute, "Updated 59 minutes ago"],
    [hour, "Updated 1 hour ago"],
    [23 * hour, "Updated 23 hours ago"],
    [day, "Updated 1 day ago"],
    [2 * day, "Updated 2 days ago"],
    [6 * day, "Updated 6 days ago"],
    [7 * day, "Updated last week"],
    [13 * day, "Updated last week"],
    [14 * day, "Updated 2 weeks ago"],
    [21 * day, "Updated 3 weeks ago"],
    [34 * day, "Updated 4 weeks ago"],
    [35 * day, "Updated 1 month ago"],
    [90 * day, "Updated 3 months ago"],
    [364 * day, "Updated 12 months ago"],
    [365 * day, "Updated 1 year ago"],
    [800 * day, "Updated 2 years ago"],
  ])("%d ms ago reads %s", (elapsed, expected) => {
    expect(updatedText(at(elapsed), now)).toBe(expected);
  });

  it("FND-06: a time that cannot be read is not recorded, not a guess", () => {
    expect(updatedText("not a time", now)).toBeNull();
    expect(updatedText("", now)).toBeNull();
  });
});

describe("the counts of Home (HOM-03, gap 15)", () => {
  it("H2: Initiatives counts every initiative", () => {
    expect(totals(LIST).initiatives).toBe(3);
    expect(totals([]).initiatives).toBe(0);
  });

  it("H2: a total is the sum of the recorded counts and says what it is made from", () => {
    const some = [
      homeEntry({ open_items: 4 }),
      homeEntry({ id: "ini-0000000b", open_items: null }),
      homeEntry({ id: "ini-0000000c", open_items: 0 }),
    ];
    const sum = totals(some).openItems;
    expect(sum).toEqual({ value: 4, recorded: 2, of: 3 });
    expect(tileLabel("Open Items", sum)).toBe("Open Items (from 2 of 3 initiatives)");
  });

  it("FND-06: a total made from no recorded count is not recorded, never 0", () => {
    const sum = totals([
      homeEntry({ open_items: null }),
      referenceEntry({ open_items: null }),
    ]).openItems;
    expect(sum.value).toBeNull();
    expect(tileLabel("Open Items", sum)).toBe("Open Items");
  });

  it("a total where every count is recorded has a plain label", () => {
    const sum = totals([referenceEntry(), homeEntry()]).openItems;
    expect(sum).toEqual({ value: 53, recorded: 2, of: 2 });
    expect(tileLabel("Open Items", sum)).toBe("Open Items");
  });

  it("D5: Deliverables Generated is not recorded while no initiative has a count", () => {
    expect(totals(LIST).deliverables.value).toBeNull();
  });
});

describe("Where They Are (HOM-03)", () => {
  it("counts the initiatives currently in each phase and how many are in progress", () => {
    const where = whereTheyAre([referenceEntry(), ...LIST]);
    expect(where.perPhase).toEqual([
      { name: "Frame", count: 1 },
      { name: "Discover", count: 2 },
      { name: "Design and Validate", count: 1 },
      { name: "Decide", count: 0 },
      { name: "Deliver", count: 0 },
    ]);
    expect(where.inProgress).toBe(4);
    expect(where.unplaced).toBe(0);
  });

  it("an initiative with no current phase is counted apart, not put in a phase", () => {
    const lost = homeEntry({ phases: ["supplied", "todo", "todo", "todo", "todo"] });
    const where = whereTheyAre([lost, frame]);
    expect(where.unplaced).toBe(1);
    expect(where.inProgress).toBe(1);
    expect(where.perPhase.reduce((sum, phase) => sum + phase.count, 0)).toBe(1);
  });
});

describe("Needs Your Attention (HOM-04)", () => {
  it("H6: the reference initiative is listed, naming Confirm the baseline", () => {
    expect(attentionItems([referenceEntry(), homeEntry()])).toEqual([
      { id: "ini-00000001", name: "SWIFT PTW", action: "Confirm the baseline" },
    ]);
  });

  it("an empty list when nothing waits on the user, so the panel is hidden not empty", () => {
    expect(attentionItems(LIST)).toEqual([]);
  });
});

describe("opening an initiative (HOM-09, H4)", () => {
  it("H4: one with no stored map opens the form", () => {
    expect(openPath(homeEntry({ has_map: false }))).toBe("/initiatives/ini-00000002/frame");
  });

  it("H4: one with a stored map opens Overview", () => {
    expect(openPath(referenceEntry())).toBe("/initiatives/ini-00000001/overview");
  });
});

describe("H6, R12: the open items cell of the List view", () => {
  it("words the recorded and the computed counts side by side, and never adds them", () => {
    expect(openItemsText(49, 3)).toBe("49 recorded, 3 computed");
    expect(openItemsText(49, 0)).toBe("49 recorded, computed: None");
    expect(openItemsText(2, null)).toBe("2 recorded, computed: Not recorded");
    expect(openItemsText(0, 0)).toBe("0 recorded, computed: None");
    expect(openItemsText(null, 4)).toBe("Not recorded, 4 computed");
    expect(openItemsText(null, null)).toBe("Not recorded");
  });
});

describe("R12: the computed open items stay apart from the recorded ones", () => {
  it("a computed count is worded: a number, None for a computed zero, Not recorded before analysis", () => {
    expect(computedText(3)).toBe("3 computed");
    expect(computedText(0)).toBe("computed: None");
    expect(computedText(null)).toBe("computed: Not recorded");
  });

  it("the recorded sum is not changed by the computed counts, and the computed sum is its own", () => {
    const entries = [
      homeEntry({ open_items: 49, computed_open_items: 3 }),
      homeEntry({ id: "ini-0000000b", open_items: 1, computed_open_items: null }),
    ];
    const sums = totals(entries);
    expect(sums.openItems).toEqual({ value: 50, recorded: 2, of: 2 });
    expect(sums.computedOpenItems).toEqual({ value: 3, recorded: 1, of: 2 });
    expect(computedNote(sums.computedOpenItems)).toBe("plus 3 computed (from 1 of 2 initiatives)");
  });

  it("a computed total of none is None and of nothing known is Not recorded", () => {
    expect(computedNote({ value: 0, recorded: 2, of: 2 })).toBe("computed: None");
    expect(computedNote({ value: null, recorded: 0, of: 2 })).toBe("computed: Not recorded");
  });
});
