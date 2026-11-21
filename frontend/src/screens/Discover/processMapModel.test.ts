// What the Process Map derives from the stored findings (spec 05 DIS-10 to DIS-14, DIS-19, DIS-37; M5
// plan R3, R6, R10, R13). Pure functions, synthetic data: no number is made up, no variant is named.
import { describe, expect, it } from "vitest";
import {
  approvedState,
  findingsState,
  FROZEN_LIST,
  NOT_BUILT_LIST,
} from "../../test/discoverFixtures";
import {
  emptyFindings,
  flow,
  step,
  syntheticFindings,
  variantFindings,
} from "../../test/mapFixtures";
import {
  ALL_VARIANTS,
  badgesOf,
  approveWords,
  controlRows,
  frozenReason,
  frozenText,
  handoverRows,
  layoutInput,
  legendLead,
  legendTail,
  nextToReview,
  processFoot,
  startIds,
  variantOfValue,
  variantOptions,
  variantValue,
} from "./processMapModel";
import {
  confidenceText,
  controlPointText,
  historyItems,
  pageCheckWords,
  whenText,
} from "./details/detailsModel";
import { stepDetails } from "../../test/mapFixtures";

describe("DIS-11: the variant select", () => {
  it("lists All variants and each variant as recorded, and never gives a code a name", () => {
    expect(variantOptions(variantFindings())).toEqual([
      { value: "all", label: "All variants" },
      { value: "v:CW", label: "CW" },
      { value: "v:HW", label: "HW" },
    ]);
  });

  it("with no variant named there is only All variants", () => {
    expect(variantOptions(syntheticFindings())).toEqual([{ value: "all", label: "All variants" }]);
  });

  it("an option for steps with no variant appears only when others name one", () => {
    const findings = variantFindings();
    findings.steps = [...findings.steps, step("ST-09", { variant: null })];
    expect(variantOptions(findings).map((option) => option.label)).toEqual([
      "All variants",
      "CW",
      "HW",
      "Not named in source",
    ]);
  });

  it("a value stands for All variants, no variant or a named one", () => {
    expect(variantOfValue(ALL_VARIANTS)).toBeUndefined();
    expect(variantOfValue("none")).toBeNull();
    expect(variantOfValue(variantValue("CW"))).toBe("CW");
  });
});

describe("DIS-10, R10, R13: what the layout engine is fed", () => {
  it("All variants is bands, one variant is single, and backward flows are never drawn in this version", () => {
    const findings = variantFindings();
    expect(layoutInput(findings, undefined)).toMatchObject({ mode: "bands", drawBackward: false });
    expect(layoutInput(findings, "HW")).toMatchObject({
      mode: "single",
      variant: "HW",
      drawBackward: false,
    });
  });

  it("a rejected step takes no flow, a removed flow is not drawn, and a flow a person added is dashed", () => {
    const findings = syntheticFindings();
    findings.flows = [
      ...findings.flows,
      flow("ST-01", "ST-06"),
      flow("ST-02", "ST-04", { removed: true }),
    ];
    const input = layoutInput(findings, undefined);
    expect(input.flows.map((entry) => `${entry.from}>${entry.to}:${entry.kind}`)).toEqual([
      "ST-01>ST-02:stated",
      "ST-02>ST-03:stated",
      "ST-03>ST-04:stated",
      "ST-04>ST-05:added",
    ]);
  });

  it("the start of a sequence is a pill, a step a person added is its own shape", () => {
    const findings = syntheticFindings();
    expect([...startIds(findings)]).toEqual(["ST-01"]);
    const shapes = Object.fromEntries(
      layoutInput(findings, undefined).steps.map((entry) => [entry.id, entry.shape]),
    );
    expect(shapes).toMatchObject({ "ST-01": "start", "ST-02": "normal", "ST-05": "added" });
  });

  it("the badges are the open item, the handover, Review and Edited, in that order", () => {
    expect(
      badgesOf(
        step("ST-01", {
          open_item_ids: ["OI-1", "OI-2"],
          handover: "H3",
          needs_review: true,
          edited: true,
        }),
      ),
    ).toEqual([
      { kind: "open-item", id: "OI-1" },
      { kind: "handover", label: "H3" },
      { kind: "review" },
      { kind: "edited" },
    ]);
    expect(badgesOf(step("ST-02", { rejected: true, needs_review: true, edited: true }))).toEqual(
      [],
    );
  });
});

describe("DIS-19: Review Next", () => {
  it("goes to the next in the order, wraps, and starts from the first when nothing is chosen", () => {
    const order = ["ST-03", "ST-04"];
    expect(nextToReview(order, null)).toBe("ST-03");
    expect(nextToReview(order, "ST-03")).toBe("ST-04");
    expect(nextToReview(order, "ST-04")).toBe("ST-03");
    expect(nextToReview(order, "ST-01")).toBe("ST-03");
    expect(nextToReview([], "ST-01")).toBeNull();
  });
});

describe("DIS-12: the legend", () => {
  it("names the variants found, or says none is named", () => {
    expect(legendLead(variantFindings(), undefined)).toBe(
      "Showing all variants. Variants found: CW, HW.",
    );
    expect(legendLead(variantFindings(), "CW")).toBe(
      "Showing the variant CW. Variants found: CW, HW.",
    );
    expect(legendLead(syntheticFindings(), undefined)).toBe(
      "Showing all variants. No variant is named in the sources.",
    );
  });

  it("says what could not be placed, so nothing is dropped silently", () => {
    const findings = emptyFindings({ unresolved_flows: 2 });
    const tail = legendTail(findings, {
      undrawn: [{ from: "A", to: "B", kind: "stated", reason: "x" }],
    } as never);
    expect(tail).toContain("1 flow could not be placed on the map.");
    expect(tail).toContain("2 flows join steps the map cannot place together.");
  });
});

describe("DIS-14, R3, R10, R11: the tables", () => {
  it("Control Points are the steps the state lists, with role, stage and source; a variant filters", () => {
    expect(controlRows(syntheticFindings(), undefined)).toEqual([
      {
        id: "ST-03",
        label: "Approve the file",
        role: "Manager",
        stage: "Approve",
        source: "Control. S1, page 5",
        paths: [],
      },
    ]);
    const findings = syntheticFindings({
      control_points: [
        { step_id: "ST-03", variant: "CW", via: "recorded_path", path_names: ["Isolation"] },
      ],
    });
    expect(controlRows(findings, "HW")).toEqual([]);
    expect(controlRows(findings, "CW")[0]?.paths).toEqual(["Isolation"]);
  });

  it("a step with no role or no stage reads Role not stated and Stage not stated, never blank", () => {
    const findings = syntheticFindings();
    findings.steps = findings.steps.map((entry) =>
      entry.id === "ST-03" ? { ...entry, lane_id: null, stage_id: null } : entry,
    );
    expect(controlRows(findings, undefined)[0]).toMatchObject({
      role: "Role not stated",
      stage: "Stage not stated",
    });
  });

  it("Handovers name both roles and both steps, and the variant says Not named in source when none is", () => {
    expect(handoverRows(syntheticFindings(), undefined)[0]).toEqual({
      key: "|H1|ST-02|ST-03",
      id: "H1",
      variant: "Not named in source",
      fromRole: "Clerk",
      toRole: "Manager",
      steps: "ST-02 Check the identity papers, then ST-03 Approve the file",
      stepId: "ST-02",
      source: "S1, page 4",
      backward: false,
    });
  });
});

describe("DIS-37, R6: the foot", () => {
  it("while image-read steps wait it says how many, with the word Review, and Approve is off", () => {
    const foot = processFoot(findingsState());
    expect(foot).toEqual({
      hint: "1 image-read step needs a spot-check before approval. Select a step marked “Review”.",
      approveShown: true,
      approveEnabled: false,
    });
  });

  it("after approval it says what is frozen and offers nothing, and never says Discover is approved", () => {
    const foot = processFoot(approvedState());
    expect(foot).toEqual({
      hint: "Process Map baseline approved. Version 0.1 is frozen.",
      approveShown: false,
      approveEnabled: false,
    });
    expect(foot.hint).not.toMatch(/Discover is approved/);
  });

  it("the frozen note lists what is frozen and what is not built in this version, from the data", () => {
    const text = frozenText(approvedState().approval);
    expect(text).toBe(
      `Version 0.1 of the Process Map is frozen. Frozen: ${FROZEN_LIST.join("; ")}. Not built in this version: ${NOT_BUILT_LIST.join(", ")}.`,
    );
  });
});

describe("DIS-15 to DIS-17: the words of the Details", () => {
  it("names a rule as a rule", () => {
    expect(
      confidenceText(stepDetails("ST-01", { confidence: "High", confidence_source: "rule" })),
    ).toBe("High (set by a rule)");
    expect(confidenceText(stepDetails("ST-01", { confidence: "Low" }))).toBe("Low");
  });

  it("the control point line", () => {
    expect(
      controlPointText({
        value: true,
        set_by_person: true,
        reason: "It stops work.",
        path_names: [],
      }),
    ).toBe("Yes (set by you; reason: It stops work.)");
    expect(
      controlPointText({ value: false, set_by_person: true, reason: null, path_names: [] }),
    ).toBe("No (set by you)");
    expect(
      controlPointText({ value: null, set_by_person: false, reason: null, path_names: [] }),
    ).toBe("Not recorded");
  });

  it("the page check dialog names the units, the page, what is confirmed and what stays rejected", () => {
    expect(pageCheckWords("S1", 24, 4, 1)).toEqual({
      title: "Mark 4 units on page 24 of S1 as checked by you?",
      effect:
        "You are confirming the page image matches what was read. 1 unit on this page failed a check and stays rejected.",
    });
    expect(pageCheckWords("S1", 24, 1, 2).effect).toContain(
      "2 units on this page failed a check and stay rejected.",
    );
    expect(pageCheckWords("S1", 24, 3, 0).effect).toBe(
      "You are confirming the page image matches what was read.",
    );
  });
});

describe("DIS-37, O7: one frozen sentence", () => {
  it("is the backend's sentence, with the next version after the frozen one", () => {
    expect(frozenReason("0.1")).toBe(
      "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it.",
    );
    expect(frozenReason("0.2")).toBe(
      "Process Map baseline approved. Version 0.2 is frozen. Open version 0.3 to change it.",
    );
  });
});

describe("DIS-37, O6: the words before Approve", () => {
  const approval = {
    version: "0.1",
    date: null,
    frozen: ["sources and page inventory", "process steps and flows"],
    not_built: ["Roles and RACI", "Gaps and Questions"],
    not_built_text: "not built in this version",
    approved: false,
    draft: false,
    footer: null,
    versions: [],
  };

  it("names what is frozen and what is not built, and the next version", () => {
    const words = approveWords(approval);
    expect(words.title).toBe("Approve version 0.1 of the Process Map?");
    expect(words.effect).toContain("Approving freezes version 0.1 of the Process Map.");
    expect(words.effect).toContain(
      "What is frozen: sources and page inventory; process steps and flows.",
    );
    expect(words.effect).toContain(
      "Not built in this version: Roles and RACI, Gaps and Questions.",
    );
    expect(words.effect).toContain("A later change opens version 0.2");
    expect(`${words.title} ${words.effect}`).not.toMatch(/Discover is approved|validated/i);
  });

  it("leaves out a list the backend did not send rather than inventing one", () => {
    const words = approveWords({ ...approval, frozen: [], not_built: [] });
    expect(words.effect).not.toContain("What is frozen");
    expect(words.effect).not.toContain("Not built");
  });
});

describe("DIS-15, FND-11, O4: the words of the History", () => {
  it("writes a stored UTC time as a date and a time, and keeps text it cannot read as it is", () => {
    expect(whenText("2026-11-22T14:05:09.000Z")).toBe("22 Nov 2026, 14:05 UTC");
    expect(whenText("2026-01-02T03:04:00.000Z")).toBe("2 Jan 2026, 03:04 UTC");
    expect(whenText("not a time")).toBe("not a time");
  });

  it("names each stored action in plain words and shows only the fields a person can read", () => {
    const items = historyItems([
      {
        at: "2026-11-22T14:05:00.000Z",
        actor: "local",
        action: "edit",
        note: "Why",
        review_before: "not_reviewed",
        review_after: "edited",
        before: { is_control: null, stage: "A" },
        after: { is_control: true, stage: "B", stage_id: "s-2", control_by_person: true },
      },
      {
        at: "2026-11-22T14:06:00.000Z",
        actor: "local",
        action: "page_checked",
        note: null,
        review_before: "x",
        review_after: "x",
      },
      {
        at: "2026-11-22T14:07:00.000Z",
        actor: "someone",
        action: "unheard_of",
        note: null,
        review_before: "x",
        review_after: "x",
      },
    ]);
    expect(items.map((item) => item.action)).toEqual(["Edited", "Page checked", "Changed"]);
    expect(items.map((item) => item.who)).toEqual(["You", "You", "someone"]);
    expect(items[0]?.noteLabel).toBe("Reason");
    expect(items[0]?.changes).toEqual([
      { field: "Stage", before: "A", after: "B" },
      { field: "Control point", before: "Not recorded", after: "Yes" },
    ]);
    expect(items[1]?.changes).toEqual([]);
  });
});
