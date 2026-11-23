// The one API module (frontend rules): its errors name what failed and what to do.
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, getActor } from "./client";

function respond(status: number, body: unknown): Response {
  return new Response(typeof body === "string" ? body : JSON.stringify(body), { status });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("getActor", () => {
  it("U1: reads the local user from /api/actor", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      respond(200, {
        id: "local",
        name: "Local user",
        initials: "LU",
        role: "Discovery consultant",
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    await expect(getActor()).resolves.toEqual({
      id: "local",
      name: "Local user",
      initials: "LU",
      role: "Discovery consultant",
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/actor");
  });

  it("UIR-10: a role of null is accepted, and a missing or non-text role is refused", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(respond(200, { id: "local", name: "N", initials: "N", role: null })),
    );
    await expect(getActor()).resolves.toEqual({
      id: "local",
      name: "N",
      initials: "N",
      role: null,
    });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(respond(200, { id: "local", name: "N", initials: "N" })),
    );
    await expect(getActor()).rejects.toThrow("does not understand");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(respond(200, { id: "local", name: "N", initials: "N", role: 5 })),
    );
    await expect(getActor()).rejects.toThrow("does not understand");
  });

  it("an unreachable backend says so and says how to start it", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const error = await getActor().catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).message).toContain("could not be reached");
    expect((error as ApiError).message).toContain("python -m app");
    expect((error as ApiError).status).toBeNull();
  });

  it("a refusal carries its status and the backend's own words", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(respond(403, { detail: "Refused. This app has no authentication." })),
    );
    const error = await getActor().catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(403);
    expect((error as ApiError).message).toContain("HTTP 403");
    expect((error as ApiError).message).toContain("no authentication");
  });

  it("a refusal whose body is not JSON still names the status", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond(502, "<html>bad gateway</html>")));
    const error = await getActor().catch((caught: unknown) => caught);
    expect((error as ApiError).message).toContain("HTTP 502");
  });

  it("an answer of the wrong shape is refused, not trusted", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond(200, { id: "local" })));
    await expect(getActor()).rejects.toThrow("does not understand");
  });

  it("an aborted request is not reported as a backend failure", async () => {
    const controller = new AbortController();
    controller.abort();
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new DOMException("Aborted", "AbortError")));
    const error = await getActor(controller.signal).catch((caught: unknown) => caught);
    expect(error).not.toBeInstanceOf(ApiError);
  });

  it("a 500 with no detail (the dev proxy with nothing behind it) says the backend may not be running", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("", { status: 500 })));
    const error = await getActor().catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).message).toContain("may not be running");
    expect((error as ApiError).message).toContain("python -m app");
    expect((error as ApiError).status).toBe(500);
  });

  it("a 200 whose body is not JSON is an ApiError, not a raw SyntaxError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(respond(200, "<html>proxy page</html>")));
    const error = await getActor().catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).message).toContain("not JSON");
  });
});
