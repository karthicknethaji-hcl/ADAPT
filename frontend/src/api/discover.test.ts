// DIS-02, DIS-03, DIS-06: the Discover calls send what the backend expects and keep its words.
import { afterEach, describe, expect, it, vi } from "vitest";
import { discoverState } from "../test/discoverFixtures";
import { ApiError } from "./client";
import {
  acknowledgeUnread,
  addSource,
  getDiscover,
  pageImageUrl,
  setRole,
  startAssessment,
} from "./discover";

function respond(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the Discover calls", () => {
  it("DIS-02: a file goes up as its raw bytes, with its name in the query", async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(201, discoverState()));
    vi.stubGlobal("fetch", fetchMock);
    const file = new File(["%PDF-1.7"], "a b.pdf", { type: "application/pdf" });
    await addSource("ini-00000002", file);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/initiatives/ini-00000002/discover/sources?name=a%20b.pdf");
    expect(init.method).toBe("POST");
    expect(init.body).toBe(file);
    expect((init.headers as Record<string, string>)["Content-Type"]).toBe(
      "application/octet-stream",
    );
  });

  it("DIS-02: a refused file keeps the backend's plain reason, apart from the lead-in", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          respond(422, { detail: "Only PDF files can be added in this version." }),
        ),
    );
    const error = await addSource("ini-00000002", new File(["x"], "n.docx")).catch(
      (caught: unknown) => caught,
    );
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).detail).toBe("Only PDF files can be added in this version.");
    expect((error as ApiError).message).toContain("HTTP 422");
  });

  it("DIS-03: the role is sent as JSON to the source's own address", async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(200, discoverState()));
    vi.stubGlobal("fetch", fetchMock);
    await setRole("ini-00000002", "S1", "Target");
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/initiatives/ini-00000002/discover/sources/S1");
    expect(init.method).toBe("PATCH");
    expect(init.body).toBe(JSON.stringify({ role: "Target" }));
  });

  it("DIS-06: the acknowledgement and the start are POSTs with no body", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(respond(200, discoverState()))
      .mockResolvedValueOnce(respond(200, { run_id: "run-1" }));
    vi.stubGlobal("fetch", fetchMock);
    await acknowledgeUnread("ini-00000002");
    await startAssessment("ini-00000002");
    expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
      "/api/initiatives/ini-00000002/discover/acknowledge",
      "/api/initiatives/ini-00000002/discover/analyse",
    ]);
  });

  it("a state the screen does not understand is refused, not shown", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond(200, { screen: "collect" })));
    await expect(getDiscover("ini-00000002")).rejects.toThrow("does not understand");
  });

  it("AIS-17: a page image address names the source and the page, never a file name", () => {
    expect(pageImageUrl("ini-00000002", "S1", 6)).toBe(
      "/api/initiatives/ini-00000002/discover/pages/S1/6.png",
    );
  });
});
