import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as client from "../api/client";
import { useActor } from "./useActor";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("useActor", () => {
  it("starts loading, then is ready with the local user", async () => {
    vi.spyOn(client, "getActor").mockResolvedValue({
      id: "local",
      name: "Local user",
      initials: "LU",
      role: "Discovery consultant",
    });
    const { result } = renderHook(() => useActor());
    expect(result.current.actor).toEqual({ status: "loading" });
    await waitFor(() => expect(result.current.actor.status).toBe("ready"));
    expect(result.current.actor).toEqual({
      status: "ready",
      actor: { id: "local", name: "Local user", initials: "LU", role: "Discovery consultant" },
    });
  });

  it("FND-13: a failure is an error state that carries the message, never a made-up user", async () => {
    vi.spyOn(client, "getActor").mockRejectedValue(
      new client.ApiError("The backend could not be reached.", null),
    );
    const { result } = renderHook(() => useActor());
    await waitFor(() => expect(result.current.actor.status).toBe("error"));
    expect(result.current.actor).toEqual({
      status: "error",
      message: "The backend could not be reached.",
    });
  });

  it("FND-13: retry goes back to loading and asks again", async () => {
    const spy = vi
      .spyOn(client, "getActor")
      .mockRejectedValueOnce(new client.ApiError("The backend could not be reached.", null))
      .mockResolvedValue({
        id: "local",
        name: "Local user",
        initials: "LU",
        role: "Discovery consultant",
      });
    const { result } = renderHook(() => useActor());
    await waitFor(() => expect(result.current.actor.status).toBe("error"));
    act(() => result.current.retry());
    expect(result.current.actor.status).toBe("loading");
    await waitFor(() => expect(result.current.actor.status).toBe("ready"));
    expect(spy).toHaveBeenCalledTimes(2);
  });

  it("an answer to an old request never replaces the answer to the newer one", async () => {
    const resolvers: ((actor: client.Actor) => void)[] = [];
    vi.spyOn(client, "getActor").mockImplementation(
      () => new Promise<client.Actor>((done) => resolvers.push(done)),
    );
    const { result } = renderHook(() => useActor());
    act(() => result.current.retry()); // the first request is now stale
    await waitFor(() => expect(resolvers).toHaveLength(2));
    await act(async () => {
      resolvers[1]?.({ id: "local", name: "Newer answer", initials: "NA", role: null });
    });
    await waitFor(() => expect(result.current.actor.status).toBe("ready"));
    await act(async () => {
      resolvers[0]?.({ id: "local", name: "Stale answer", initials: "SA", role: null });
    });
    expect(result.current.actor).toEqual({
      status: "ready",
      actor: { id: "local", name: "Newer answer", initials: "NA", role: null },
    });
  });
});
