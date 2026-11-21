// DIS-13 to DIS-18, DIS-37: the Process Map calls send what the backend expects, keep its words and
// refuse an answer they do not understand.
import { afterEach, describe, expect, it, vi } from "vitest";
import { approvedState, discoverState, findingsState } from "../test/discoverFixtures";
import { stepDetails, syntheticFindings } from "../test/mapFixtures";
import { ApiError } from "./client";
import { approveBaseline, getDiscover, openNextVersion } from "./discover";
import {
  addStep,
  checkPage,
  commentOnStep,
  connectSteps,
  disconnectSteps,
  editStep,
  getStepDetails,
  isFindings,
  reviewStep,
} from "./discoverMap";

function respond(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

function call(body: unknown, status = 200) {
  const fetchMock = vi.fn().mockResolvedValue(respond(status, body));
  vi.stubGlobal("fetch", fetchMock);
  return () => fetchMock.mock.calls[0] as [string, RequestInit];
}

const base = "/api/initiatives/ini-00000002/discover";

describe("the Process Map calls", () => {
  it("DIS-15: the Details of a step are read from the step's own address", async () => {
    const sent = call(stepDetails("ST-04"));
    const details = await getStepDetails("ini-00000002", "ST-04");
    const [url, init] = sent();
    expect(url).toBe(`${base}/steps/ST-04`);
    expect(init.method).toBe("GET");
    expect(details.id).toBe("ST-04");
  });

  it("DIS-16: a review sends the action, and a note only when there is one", async () => {
    let sent = call(stepDetails("ST-04"));
    await reviewStep("ini-00000002", "ST-04", "accept");
    expect(sent()[0]).toBe(`${base}/steps/ST-04/review`);
    expect(JSON.parse(sent()[1].body as string)).toEqual({ action: "accept" });
    sent = call(stepDetails("ST-04"));
    await reviewStep("ini-00000002", "ST-04", "reject", "Not a step");
    expect(JSON.parse(sent()[1].body as string)).toEqual({ action: "reject", note: "Not a step" });
  });

  it("DIS-16: an edit is a PATCH with the changed fields and the reason", async () => {
    const sent = call(stepDetails("ST-04"));
    await editStep("ini-00000002", "ST-04", { label: "New", lane: null, reason: "Because" });
    const [url, init] = sent();
    expect(url).toBe(`${base}/steps/ST-04`);
    expect(init.method).toBe("PATCH");
    expect(JSON.parse(init.body as string)).toEqual({
      label: "New",
      lane: null,
      reason: "Because",
    });
  });

  it("DIS-18: a comment is posted to the step", async () => {
    const sent = call(stepDetails("ST-04"));
    await commentOnStep("ini-00000002", "ST-04", "Look again");
    expect(sent()[0]).toBe(`${base}/steps/ST-04/comments`);
    expect(JSON.parse(sent()[1].body as string)).toEqual({ text: "Look again" });
  });

  it("DIS-13: a new step is posted with its description, role, stage, connections and reason", async () => {
    const sent = call(stepDetails("ST-07"), 201);
    await addStep("ini-00000002", {
      label: "Stamp",
      lane: "l-1",
      stage: "s-1",
      comes_after: "ST-01",
      reason: "Missing",
    });
    expect(sent()[0]).toBe(`${base}/steps`);
    expect(JSON.parse(sent()[1].body as string)).toEqual({
      label: "Stamp",
      lane: "l-1",
      stage: "s-1",
      comes_after: "ST-01",
      reason: "Missing",
    });
  });

  it("DIS-13, DIS-14: connecting and removing a flow name both ends; a reason goes only when given", async () => {
    let sent = call([]);
    await connectSteps("ini-00000002", "ST-01", "ST-03");
    expect(sent()[0]).toBe(`${base}/flows`);
    expect(JSON.parse(sent()[1].body as string)).toEqual({ from_step: "ST-01", to_step: "ST-03" });
    sent = call([]);
    await disconnectSteps("ini-00000002", "ST-01", "ST-03");
    expect(sent()[0]).toBe(`${base}/flows/remove`);
    expect(JSON.parse(sent()[1].body as string)).toEqual({ from_step: "ST-01", to_step: "ST-03" });
    sent = call([]);
    await disconnectSteps("ini-00000002", "ST-01", "ST-03", "Wrong order");
    expect(JSON.parse(sent()[1].body as string)).toEqual({
      from_step: "ST-01",
      to_step: "ST-03",
      reason: "Wrong order",
    });
  });

  it("R2: Mark This Page as Checked sends confirm false to count and true to apply", async () => {
    let sent = call({ units_affected: 4, units_rejected_on_page: 1, applied: false });
    const counted = await checkPage("ini-00000002", "S1", 24, false);
    expect(sent()[0]).toBe(`${base}/pages/S1/24/check`);
    expect(JSON.parse(sent()[1].body as string)).toEqual({ confirm: false });
    expect(counted).toEqual({ units_affected: 4, units_rejected_on_page: 1, applied: false });
    sent = call({ units_affected: 4, units_rejected_on_page: 1, applied: true });
    await checkPage("ini-00000002", "S1", 24, true);
    expect(JSON.parse(sent()[1].body as string)).toEqual({ confirm: true });
  });

  it("DIS-37: approve and open the next version are posted with no body and answer with the state", async () => {
    let sent = call(approvedState());
    const approved = await approveBaseline("ini-00000002");
    expect(sent()[0]).toBe(`${base}/approve`);
    expect(sent()[1].method).toBe("POST");
    expect(approved.phase.approved).toBe(true);
    sent = call(findingsState());
    await openNextVersion("ini-00000002");
    expect(sent()[0]).toBe(`${base}/versions`);
  });

  it("a refusal keeps the backend's plain reason", async () => {
    call({ detail: "Flows run left to right. Nothing was connected." }, 422);
    const error = await connectSteps("ini-00000002", "ST-03", "ST-01").catch(
      (caught: unknown) => caught,
    );
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).detail).toBe("Flows run left to right. Nothing was connected.");
  });
});

describe("the guards", () => {
  it("the state with findings is understood, and one that lacks the approval is not", async () => {
    call(findingsState());
    expect((await getDiscover("ini-00000002")).findings?.steps).toHaveLength(6);
    const partial: Record<string, unknown> = { ...discoverState() };
    delete partial.approval;
    call(partial);
    await expect(getDiscover("ini-00000002")).rejects.toThrow(/does not understand/);
  });

  it("a step with a field of the wrong kind is not a finding", () => {
    const findings = syntheticFindings();
    expect(isFindings(findings)).toBe(true);
    const broken = { ...findings, steps: [{ ...findings.steps[0], review: "maybe" }] };
    expect(isFindings(broken)).toBe(false);
  });

  it("Details that carry a roles value are refused until roles are built", async () => {
    call({ ...stepDetails("ST-01"), roles: { a: 1 } });
    await expect(getStepDetails("ini-00000002", "ST-01")).rejects.toThrow(/does not understand/);
  });
});
