// DIS-01 to DIS-08, DIS-37 (the footer), FND-06, S-F3: what the Discover screens say, from the state.
// Synthetic data only.
import { describe, expect, it } from "vitest";
import {
  assessState,
  discoverRun,
  discoverState,
  findingsState,
  readyState,
  referenceDiscoverState,
  runningState,
  source,
} from "../../test/discoverFixtures";
import {
  acknowledgeLabel,
  acknowledgeUnreadWhere,
  chooseView,
  coverageLine,
  footModel,
  keptText,
  notSuppliedText,
  pagesText,
  phaseSteps,
  startBlock,
  staleText,
  unreadCount,
} from "./discoverModel";

const totals = (
  sources: number,
  pages: number | null,
  images: number | null,
  unread: number | null,
) => ({
  sources,
  pages,
  read_as_text: pages,
  read_from_images: images,
  cannot_be_read: unread,
});

describe("DIS-04, DIS-05: the foot's coverage line, in the prototype's shape", () => {
  it("names both counts when both are above zero", () => {
    expect(coverageLine(totals(4, 78, 5, 1))).toBe(
      "4 sources, 78 pages. 5 pages will need a spot-check, and 1 can't be read and will be listed as an open item.",
    );
  });

  it("leaves a clause out when its count is 0, and never prints 0 as a claim", () => {
    expect(coverageLine(totals(4, 78, 5, 0))).toBe(
      "4 sources, 78 pages. 5 pages will need a spot-check.",
    );
    expect(coverageLine(totals(4, 78, 0, 2))).toBe(
      "4 sources, 78 pages. 2 pages can't be read and will be listed as an open item.",
    );
    const none = coverageLine(totals(4, 78, 0, 0));
    expect(none).toBe("4 sources, 78 pages.");
    expect(none).not.toMatch(/\b0 pages/);
  });

  it("uses the singular for one", () => {
    expect(coverageLine(totals(1, 1, 1, 0))).toBe(
      "1 source, 1 page. 1 page will need a spot-check.",
    );
  });

  it("FND-06: a count that is not recorded is not printed", () => {
    expect(coverageLine(totals(2, null, null, null))).toBe("2 sources.");
  });
});

describe("DIS-06: the acknowledgement", () => {
  it("words the box with the number of pages, singular and plural", () => {
    expect(acknowledgeLabel(1)).toBe(
      "I understand that 1 page can't be read and will be listed as an open item.",
    );
    expect(acknowledgeLabel(3)).toBe(
      "I understand that 3 pages can't be read and will be listed as open items.",
    );
  });

  it("counts and places the pages that cannot be read", () => {
    const unread = {
      ...assessState().unread,
      pages: [
        { source_id: "S1", pages: [7] },
        { source_id: "S2", pages: [2, 9] },
      ],
    };
    expect(unreadCount(unread)).toBe(3);
    expect(acknowledgeUnreadWhere(unread)).toBe("Can't be read: S1 page 7; S2 pages 2, 9.");
  });
});

describe("DIS-01, DIS-06, R1, R9: why Start is disabled", () => {
  it("nothing added: the prototype's sentence", () => {
    expect(startBlock(discoverState())).toBe("Add your as-is evidence to start the assessment.");
    expect(footModel(discoverState())).toMatchObject({
      lines: ["Add your as-is evidence to start the assessment."],
      startShown: true,
      startEnabled: false,
    });
  });

  it("no As-Is source", () => {
    const state = readyState({ sources: [source({ role: "Reference" })] });
    expect(startBlock(state)).toBe("Set at least one source to As-Is to start the assessment.");
  });

  it("the Live AI guard's text is the backend's, exactly", () => {
    const reason = "Live AI is off: data-handling clearance not recorded";
    const state = readyState({
      live_ai: { allowed: false, reason, notice: null },
      can_start: false,
      cannot_start_reason: reason,
    });
    expect(startBlock(state)).toBe(reason);
    expect(footModel(state).lines).toContain(reason);
  });

  it("the notice is passed through as it arrived", () => {
    const notice = "Live AI is on. Source pages and text are sent to the Anthropic API.";
    const state = readyState({ live_ai: { allowed: true, reason: null, notice } });
    expect(footModel(state).notice).toBe(notice);
  });

  it("no confirmed baseline", () => {
    const state = readyState({
      baseline: { status: "not_confirmed", confirmed: false, version: null, current_version: null },
      can_start: false,
    });
    expect(startBlock(state)).toBe(
      "Confirm the capability map baseline in Frame to start the assessment.",
    );
  });

  it("unread pages not acknowledged, then acknowledged", () => {
    expect(startBlock(assessState())).toBe(
      "Acknowledge the pages that can't be read to start the assessment.",
    );
    const ticked = assessState({
      unread: { ...assessState().unread, acknowledged: true },
      can_start: true,
      cannot_start_reason: null,
    });
    expect(startBlock(ticked)).toBeNull();
    expect(footModel(ticked).startEnabled).toBe(true);
  });

  it("the reference initiative has no Start, and its foot says why in the backend's words", () => {
    const foot = footModel(referenceDiscoverState());
    expect(foot.startShown).toBe(false);
    expect(foot.lines[0]).toMatch(/not analysed again/);
  });

  it("once analysed, the foot offers the way back to the findings instead of Start", () => {
    expect(footModel(findingsState()).startShown).toBe(false);
  });
});

describe("S-F3, FND-06: what each field shows", () => {
  it("pages: counted, else as the reference file wrote them, else Not recorded", () => {
    expect(pagesText(source({ pages: 12 }))).toBe("12");
    expect(pagesText(source({ pages: null, pages_recorded: "about 12" }))).toBe("about 12");
    expect(pagesText(source({ pages: null, pages_recorded: null }))).toBe("Not recorded");
  });

  it("Mentioned, Not Supplied: Not recorded before the analysis, None for a computed zero", () => {
    expect(notSuppliedText(null)).toBe("Not recorded");
    expect(notSuppliedText([])).toBe("None");
    const one = [
      {
        id: "NS-1",
        name: "A form",
        disposition: "Needed",
        disposition_is_proposal: true,
        provenance: "Automated",
        provenance_wording: "Proposed by the model, checked by script",
        source_id: null,
        location: null,
      },
    ];
    expect(notSuppliedText(one)).toBe("1 document");
  });

  it("R9: the stale text names both versions, and a missing one is Not recorded", () => {
    expect(staleText({ stale: true, links_made_against: "0.1", current_version: "0.2" })).toBe(
      "The links from steps to the capability map were made against map version 0.1. Frame now holds version 0.2, so they may be out of date.",
    );
    expect(staleText({ stale: true, links_made_against: null, current_version: "0.2" })).toContain(
      "Not recorded",
    );
  });

  it("AIS-12: what a stopped run kept", () => {
    expect(keptText(null)).toBeUndefined();
    expect(keptText(1)).toBe("1 verified unit was kept.");
    expect(keptText(9)).toBe("9 verified units were kept.");
  });
});

describe("FND-03: the header steps and the screen", () => {
  it("a finished step opens its screen, the current and later ones open nothing", () => {
    const steps = phaseSteps(assessState());
    expect(steps.map((step) => [step.label, step.state, step.opens])).toEqual([
      ["Collect Evidence", "done", "collect"],
      ["Assess", "current", null],
      ["Validate Findings", "upcoming", null],
      ["Approve Baseline", "upcoming", null],
    ]);
  });

  it("the screen follows the state; a chosen step overrides it; a running analysis does not yield", () => {
    expect(chooseView(discoverState(), null, null)).toBe("collect");
    expect(chooseView(assessState(), null, null)).toBe("assess");
    expect(chooseView(findingsState(), null, null)).toBe("findings");
    expect(chooseView(findingsState(), "assess", null)).toBe("assess");
    expect(chooseView(runningState(), "collect", null)).toBe("run");
  });

  it("a run that ended without a result keeps its card until the person leaves it", () => {
    const failed = assessState({ run: discoverRun({ status: "failed" }) });
    expect(chooseView(failed, null, null)).toBe("run");
    expect(chooseView(failed, null, "run-0002")).toBe("assess");
    expect(chooseView(failed, "collect", null)).toBe("collect");
  });
});
