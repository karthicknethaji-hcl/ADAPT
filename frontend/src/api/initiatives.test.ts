// The initiatives calls (spec 03; M2 change request): typed, guarded, and worded to name what failed.
import { afterEach, describe, expect, it, vi } from "vitest";
import { homeEntry, reference, referenceEntry, response } from "../test/fixtures";
import { ApiError, deleteInitiative, getInitiatives, renameInitiative } from "./client";

function respond(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("getInitiatives", () => {
  it("HOM-03: it reads the list, the unreadable folders and the reference state", async () => {
    const body = response([referenceEntry(), homeEntry()], {
      unreadable: [{ folder: "ini-0000ffff", path: "initiatives/ini-0000ffff", reason: "missing" }],
      reference: { state: "loading", step: "Checking the file", steps_done: 0, steps_total: 7 },
    });
    const fetchMock = vi.fn().mockResolvedValue(respond(200, body));
    vi.stubGlobal("fetch", fetchMock);
    await expect(getInitiatives()).resolves.toEqual(body);
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/initiatives");
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({ method: "GET" });
  });

  it("FND-06: a blank stays null, and 0 is kept as the recorded zero it is", async () => {
    const body = response([
      homeEntry({ open_items: null }),
      homeEntry({ id: "ini-00000003", open_items: 0 }),
    ]);
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond(200, body)));
    const read = await getInitiatives();
    expect(read.initiatives.map((entry) => entry.open_items)).toEqual([null, 0]);
  });

  it.each([
    ["an entry with the wrong number of phases", { phases: ["done"] }],
    [
      "an entry with an unknown phase state",
      { phases: ["done", "current", "weird", "todo", "todo"] },
    ],
    ["a negative count", { open_items: -1 }],
    ["a count that is not a whole number", { open_items: 1.5 }],
    ["an unknown badge", { badge: "live" }],
    ["a name that is not text", { name: 5 }],
  ])("it refuses %s rather than show it", async (_label, change) => {
    const body = { ...response([]), initiatives: [{ ...homeEntry(), ...change }] };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond(200, body)));
    const error = await getInitiatives().catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).message).toContain("does not understand");
  });

  it("an unknown reference state is refused", async () => {
    const body = { ...response([]), reference: { ...reference(), state: "weird" } };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond(200, body)));
    await expect(getInitiatives()).rejects.toBeInstanceOf(ApiError);
  });

  it("a data folder that cannot be read arrives as a 503 that names it", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          respond(503, { detail: "Home could not read the data folder. Retry once fixed." }),
        ),
    );
    const error = await getInitiatives().catch((caught: unknown) => caught);
    expect((error as ApiError).status).toBe(503);
    expect((error as ApiError).message).toContain("could not read the data folder");
  });
});

describe("renameInitiative", () => {
  it("HOM-10: it sends a PATCH with the name as JSON and reads the entry back", async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(200, homeEntry({ name: "New name" })));
    vi.stubGlobal("fetch", fetchMock);
    const entry = await renameInitiative("ini-00000002", "New name");
    expect(entry.name).toBe("New name");
    const call = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(call[0]).toBe("/api/initiatives/ini-00000002");
    expect(call[1]).toMatchObject({ method: "PATCH", body: JSON.stringify({ name: "New name" }) });
    expect(call[1].headers).toMatchObject({ "Content-Type": "application/json" });
  });

  it("HOM-10: a refused name carries the backend's own words", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        respond(422, {
          detail: "Enter a name for the initiative. The name was not changed.",
        }),
      ),
    );
    const error = await renameInitiative("ini-00000002", " ").catch((caught: unknown) => caught);
    expect((error as ApiError).status).toBe(422);
    expect((error as ApiError).message).toContain("Enter a name");
  });

  it("HOM-12: the 409 for the reference initiative is shown in its own words", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        respond(409, {
          detail: "SWIFT PTW is the reference initiative. It cannot be renamed or deleted.",
        }),
      ),
    );
    const error = await renameInitiative("ini-00000001", "x").catch((caught: unknown) => caught);
    expect((error as ApiError).status).toBe(409);
    expect((error as ApiError).message).toContain("cannot be renamed or deleted");
  });
});

describe("deleteInitiative", () => {
  it("HOM-11: it sends a DELETE and reads whether anything was left", async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(200, { deleted: true, leftover: null }));
    vi.stubGlobal("fetch", fetchMock);
    await expect(deleteInitiative("ini-00000002")).resolves.toEqual({
      deleted: true,
      leftover: null,
    });
    const call = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(call[0]).toBe("/api/initiatives/ini-00000002");
    expect(call[1]).toMatchObject({ method: "DELETE" });
    expect(call[1].body).toBeUndefined();
  });

  it("an id is encoded into the path, so it cannot add a segment", async () => {
    const fetchMock = vi.fn().mockResolvedValue(respond(200, { deleted: true, leftover: null }));
    vi.stubGlobal("fetch", fetchMock);
    await deleteInitiative("a/../b");
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/initiatives/a%2F..%2Fb");
  });

  it("an answer of the wrong shape is refused", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond(200, { deleted: false })));
    await expect(deleteInitiative("ini-00000002")).rejects.toThrow("does not understand");
  });
});
