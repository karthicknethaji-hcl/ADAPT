// DIS-01 to DIS-08, DIS-37 (the footer), FND-06, S-F3: what the Discover screens say, from the state.
// Synthetic data only.
import { describe, expect, it } from "vitest";
import {
  assessState,
  discoverRun,
  discoverState,
  findingsState,
  notSupplied,
  readyState,
  referenceDiscoverState,
  runningState,
  source,
} from "../../test/discoverFixtures";
import {
  acknowledgeLabel,
  acknowledgeUnreadWhere,
  chooseView,
  footModel,
  keptText,
  notSuppliedText,
  pagesText,
  phaseSteps,
  startBlock,
  stillRunningText,
  staleText,
  unreadCount,
} from "./discoverModel";

describe("DIS-04, DIS-05: the foot carries no coverage line", () => {
  it("what the sources add up to is the Reading Coverage panel's, so the foot says only why Start is off", () => {
    expect(footModel(readyState()).lines).toEqual([]);
    expect(footModel(assessState()).lines).toEqual([
      "Acknowledge the pages that can't be read to start the assessment.",
    ]);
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
  it("nothing added: Start says why only to a reader; the foot is silent, the empty zone above says what to do", () => {
    expect(startBlock(discoverState())).toBe("Add your as-is evidence to start the assessment.");
    expect(footModel(discoverState())).toMatchObject({
      lines: [],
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
    const one = [notSupplied()];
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
      ["Assess", "current", null],
      ["Validate Findings", "upcoming", null],
      ["Approve Baseline", "upcoming", null],
    ]);
  });

  it("there is no Collect Evidence step; while nothing is added, Assess is the current one", () => {
    const steps = phaseSteps(discoverState());
    expect(steps.map((step) => [step.label, step.state, step.opens])).toEqual([
      ["Assess", "current", null],
      ["Validate Findings", "upcoming", null],
      ["Approve Baseline", "upcoming", null],
    ]);
    expect(phaseSteps(findingsState()).map((step) => step.label)).not.toContain("Collect Evidence");
  });

  it("the screen follows the state; a chosen step overrides it; a running analysis does not yield", () => {
    expect(chooseView(discoverState(), null, null)).toBe("collect");
    expect(chooseView(assessState(), null, null)).toBe("assess");
    expect(chooseView(findingsState(), null, null)).toBe("findings");
    expect(chooseView(findingsState(), "assess", null)).toBe("assess");
    expect(chooseView(runningState(), "assess", null)).toBe("run");
  });

  it("a run that ended without a result keeps its card until the person leaves it", () => {
    const failed = assessState({ run: discoverRun({ status: "failed" }) });
    expect(chooseView(failed, null, null)).toBe("run");
    expect(chooseView(failed, null, "run-0002")).toBe("assess");
    expect(chooseView(failed, "assess", null)).toBe("assess");
  });
});

describe("DIS-08, AIS-11: a note raised while the run goes on says it is still running", () => {
  it("a reply cut off at the output limit reads as pages asked about again, not as a failure", () => {
    expect(
      stillRunningText(
        "The reply for X-S1-096-100 was cut off at the output limit. Its pages are asked about again in two smaller calls.",
      ),
    ).toBe(
      "Still running. The answer for S1 pages 96 to 100 was too long and was cut off, so those pages are being asked about again in smaller parts.",
    );
    expect(
      stillRunningText("The reply for X-S2-003-003 was cut off at the output limit. x"),
    ).toMatch(/S2 page 3 was too long.*that page is being asked/);
  });

  it("a reply that failed its checks says it is asked for again, with the attempt", () => {
    expect(
      stillRunningText(
        "The reply for stages-and-lanes did not pass its checks (lane_name: 2 lane(s)). It was not repaired; the model was asked again (attempt 2 of 3).",
      ),
    ).toBe(
      "Still running. One answer did not pass its checks, so it is being asked for again (attempt 2 of 3).",
    );
  });

  it("a page that could not be read is listed and the others go on", () => {
    expect(stillRunningText("Page p. 35 of S1 could not be transcribed (truncated).")).toMatch(
      /^Still running\. Page p\. 35 of S1 could not be read and is listed as Not Read\./,
    );
  });

  it("a note it does not know is passed through, with the words in front", () => {
    expect(stillRunningText("Something else happened.")).toBe(
      "Still running. Something else happened.",
    );
  });
});
