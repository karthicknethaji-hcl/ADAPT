// All network access goes through this one module (frontend rules). A component never calls
// fetch. The browser talks only to its own origin; the dev server forwards /api to the backend,
// which listens on 127.0.0.1 and answers only this computer.

export interface Actor {
  id: string;
  name: string;
  initials: string;
}

/** A failure to get an answer, worded to name what failed and what to do. */
export class ApiError extends Error {
  readonly status: number | null;

  constructor(message: string, status: number | null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const API_BASE = "/api";

async function getJson(path: string, signal?: AbortSignal): Promise<unknown> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      signal,
      headers: { Accept: "application/json" },
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiError(
      "The backend could not be reached, so nothing was loaded. Start it with python -m app, then reload.",
      null,
    );
  }
  if (!response.ok) {
    let detail: string | null = null;
    try {
      const body: unknown = await response.json();
      if (
        typeof body === "object" &&
        body !== null &&
        "detail" in body &&
        typeof body.detail === "string"
      ) {
        detail = body.detail;
      }
    } catch {
      // The body was not JSON, so the backend did not write it.
    }
    if (detail === null && response.status >= 500) {
      // The dev server's proxy answers 500 with no detail when nothing is listening behind it.
      throw new ApiError(
        `The backend did not answer properly (HTTP ${response.status}); it may not be running. Start it with python -m app, then reload.`,
        response.status,
      );
    }
    throw new ApiError(
      `The backend refused the request (HTTP ${response.status}). ${detail ?? (response.statusText || "No detail was given")}`,
      response.status,
    );
  }
  try {
    return await response.json();
  } catch {
    throw new ApiError("The backend answered with something that is not JSON.", response.status);
  }
}

function isActor(value: unknown): value is Actor {
  if (typeof value !== "object" || value === null) return false;
  const record = value as Record<string, unknown>;
  return (
    typeof record.id === "string" &&
    typeof record.name === "string" &&
    typeof record.initials === "string"
  );
}

/** The one local user (spec 08 USR-01). */
export async function getActor(signal?: AbortSignal): Promise<Actor> {
  const data = await getJson("/actor", signal);
  if (!isActor(data)) {
    throw new ApiError(
      "The backend answered with something this version does not understand.",
      null,
    );
  }
  return data;
}
