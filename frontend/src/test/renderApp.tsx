// Render the real routes of the app inside a MemoryRouter, with the backend stubbed. Tests say what
// the initiatives call answers; nothing here reaches the network.
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";
import { AppProviders, AppRoutes } from "../App";
import * as client from "../api/client";
import type { InitiativesResponse } from "../api/client";

export const LOCAL_USER = { id: "local", name: "Local user", initials: "LU" };

/** Stub the backend calls. `initiatives` is what getInitiatives answers, or a function for several
 * answers in turn. Returns the spies so a test can ask what was called. */
export function stubBackend(
  initiatives: InitiativesResponse | (() => Promise<InitiativesResponse>),
) {
  vi.spyOn(client, "getActor").mockResolvedValue(LOCAL_USER);
  const getInitiatives = vi
    .spyOn(client, "getInitiatives")
    .mockImplementation(
      typeof initiatives === "function" ? initiatives : () => Promise.resolve(initiatives),
    );
  const renameInitiative = vi.spyOn(client, "renameInitiative");
  const deleteInitiative = vi.spyOn(client, "deleteInitiative");
  return { getInitiatives, renameInitiative, deleteInitiative };
}

export function renderApp(path = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppProviders>
        <AppRoutes />
      </AppProviders>
    </MemoryRouter>,
  );
}
