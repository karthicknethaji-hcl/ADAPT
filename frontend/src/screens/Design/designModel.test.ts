// What the Design screens decide from the state (spec 06): the step that opens, the filters, the two
// counts, the gate's words, the stage keys and their times. Synthetic data.
import { describe, expect, it } from "vitest";
import {
  confirmedState,
  designLine,
  designRun,
  designState,
  documentsStepState,
  noTargetState,
  profile,
  suggestions,
  tenLines,
  timing,
} from "../../test/designFixtures";
import {
  choiceOf,
  defaultStep,
  documentsHint,
  fitgapHint,
  fitgapNote,
  linesShown,
  mustHaveChoice,
  nextVersion,
  NO_FILTERS,
  NO_REQUIREMENT_FILTERS,
  pickedOf,
  phaseSteps,
  requirementsShown,
  requirementsSummary,
  sampleText,
  stageKey,
  timingWords,
} from "./designModel";

describe("defaultStep", () => {
  it("opens on the choice with no target, on the documents with a target and no fit-gap, and on the fit-gap once made", () => {
    expect(defaultStep(noTargetState())).toBe(1);
    expect(defaultStep(documentsStepState())).toBe(2);
    expect(defaultStep(designState())).toBe(3);
  });

  it("opens on the fit-gap while a run goes on, even with no line decided yet", () => {
    expect(
      defaultStep(documentsStepState({ run_kind: "fitgap", run: designRun(), generated: null })),
    ).toBe(3);
  });
});

describe("phaseSteps", () => {
  it("marks the steps before the open one done, as buttons, and the later ones not reached", () => {
    const steps = phaseSteps(documentsStepState(), 2, () => {}, false);
    expect(steps.map((step) => step.state)).toEqual(["done", "current", "upcoming"]);
    expect(steps[0]?.onSelect).toBeDefined();
    expect(steps[2]?.onSelect).toBeUndefined();
  });

  it("makes every step a way back once the fit-gap was made", () => {
    const steps = phaseSteps(designState(), 1, () => {}, false);
    expect(steps.map((step) => step.state)).toEqual(["current", "done", "done"]);
  });
});

describe("filters", () => {
  const lines = tenLines();

  it("V4: a disposition filter shows only those lines, and Not Recorded finds the lines with none", () => {
    expect(
      linesShown(lines, { ...NO_FILTERS, dispositions: ["Unsupported"] }).map((l) => l.req_id),
    ).toEqual(["REQ-004"]);
    expect(linesShown(lines, { ...NO_FILTERS, dispositions: ["Not Recorded"] })).toHaveLength(6);
  });

  it("V4: several chips on show the lines of any of them", () => {
    expect(
      linesShown(lines, { ...NO_FILTERS, dispositions: ["Unsupported", "Configurable"] }),
    ).toHaveLength(2);
  });

  it("V4: the gap type and the search narrow the lines, and a null gap type matches Not recorded", () => {
    expect(linesShown(lines, { ...NO_FILTERS, gapType: "Process" })).toHaveLength(1);
    expect(linesShown(lines, { ...NO_FILTERS, gapType: "Not recorded" })).toHaveLength(6);
    expect(linesShown(lines, { ...NO_FILTERS, query: "fg-003" })).toHaveLength(1);
  });

  it("V5: the Must-Have select splits the requirements", () => {
    expect(requirementsShown(lines, { ...NO_REQUIREMENT_FILTERS, mustHave: "yes" })).toHaveLength(
      1,
    );
    expect(requirementsShown(lines, { ...NO_REQUIREMENT_FILTERS, mustHave: "no" })).toHaveLength(9);
  });
});

describe("the words", () => {
  it("V5: the two counts are said apart, and a filter says how many are shown", () => {
    expect(requirementsSummary(10, 10, 4)).toBe("10 requirements, 4 with a disposition");
    expect(requirementsSummary(1, 1, 0)).toBe("1 requirement, 0 with a disposition");
    expect(requirementsSummary(3, 10, 4)).toBe("3 of 10 requirements, 4 with a disposition");
  });

  it("the note names the target and never claims more than the spec does", () => {
    expect(fitgapNote(designState())).toBe(
      "Fit-gap for Example Vendor Example Permit Product. Where the target documents are silent the line reads “Not Evidenced”. “Unsupported” appears only with a quote.",
    );
  });

  it("V6: the foot names the requirement that blocks the gate", () => {
    expect(fitgapHint(designState())).toBe(
      "Fit-gap drafted: 10 lines. REQ-004 is a Must-Have with no recorded disposition.",
    );
    expect(fitgapHint(confirmedState())).toBe("Fit-gap confirmed. Version 0.1 is frozen.");
  });

  it("DSV-23: the sampled review line reads Not recorded for the agreement", () => {
    const state = designState({
      sample: {
        line_ids: ["FG-001", "FG-002"],
        selected_at: "2026-11-22T10:00:00Z",
        rule: "every fifth line",
        agreement: "Not recorded",
        read: 0,
      },
    });
    expect(sampleText(state)).toBe(
      "Sampled review: 0 of 2 lines read. Reviewer agreement: Not recorded.",
    );
    expect(sampleText(designState())).toBeNull();
  });

  it("V2: the documents hint says every line will read Not Evidenced with none, and counts them otherwise", () => {
    expect(documentsHint(documentsStepState())).toBe(
      "No target documents added. Every line will read “Not Evidenced”.",
    );
    expect(documentsHint(designState())).toBe("1 target document added.");
    expect(documentsHint(documentsStepState({ cannot_run_reason: "A run is going." }))).toBe(
      "A run is going.",
    );
  });

  it("the next version follows the confirmed one", () => {
    expect(nextVersion("0.1")).toBe("0.2");
    expect(nextVersion("1.9")).toBe("1.10");
  });

  it("the Must-Have select reads the stored word", () => {
    expect(mustHaveChoice(designLine(1, { must_have: "proposed_yes" }))).toBe("yes");
    expect(mustHaveChoice(designLine(1, { must_have: "proposed_no" }))).toBe("no");
    expect(mustHaveChoice(designLine(1, { must_have: null }))).toBe("not_recorded");
  });
});

describe("the target", () => {
  it("knows which choice a saved target came from, and which suggestion", () => {
    expect(choiceOf(null)).toBeNull();
    expect(choiceOf(profile())).toBe("have");
    const suggested = profile({
      vendor: "Example Vendor One",
      product: "Example Permit Suite",
      chosen_from: "suggestion",
      category: "Permit-to-work platforms",
    });
    expect(choiceOf(suggested)).toBe("suggest");
    expect(pickedOf(designState({ target: suggested, suggestions: suggestions() }))).toBe("0.0");
    expect(pickedOf(designState({ target: profile(), suggestions: suggestions() }))).toBeNull();
  });
});

describe("stages", () => {
  it("V3: the three stages are told to the backend by their place, reading, drafting, classifying", () => {
    const run = designRun();
    expect([0, 1, 2].map((index) => stageKey(run, index))).toEqual([
      "reading",
      "drafting",
      "classifying",
    ]);
  });

  it("V3: a stage named as a key is told by its name, and a run of another shape has no key", () => {
    const named = designRun({
      stages: [{ name: "Classifying", status: "failed" }],
    });
    expect(stageKey(named, 0)).toBe("classifying");
    expect(stageKey(designRun({ stages: [{ name: "Suggesting", status: "done" }] }), 0)).toBeNull();
  });

  it("V3: the time of a stage is measured seconds, and Not recorded when it was not measured", () => {
    const run = designRun();
    const timings = [timing("reading", 12.34), timing("drafting", 3, "failed")];
    expect(timingWords(run, 0, timings)).toBe("12.3 s");
    expect(timingWords(run, 1, timings)).toBe("3.0 s, failed");
    expect(timingWords(run, 2, timings)).toBe("Not recorded");
  });
});
