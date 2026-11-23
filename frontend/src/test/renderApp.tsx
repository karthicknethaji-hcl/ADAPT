// Render the real routes of the app inside a MemoryRouter, with the backend stubbed. Tests say what
// the initiatives call answers; nothing here reaches the network.
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { vi } from "vitest";
import { AppProviders, AppRoutes } from "../App";
import * as client from "../api/client";
import type { InitiativesResponse } from "../api/client";
import * as deliverablesApi from "../api/deliverables";
import { stubDeliverables } from "./deliverablesFixtures";

export const LOCAL_USER = {
  id: "local",
  name: "Local user",
  initials: "LU",
  role: "Discovery consultant",
};

/** Stub the backend calls. `initiatives` is what getInitiatives answers, or a function for several
 * answers in turn. Returns the spies so a test can ask what was called. */
export function stubBackend(
  initiatives: InitiativesResponse | (() => Promise<InitiativesResponse>),
) {
  vi.spyOn(client, "getActor").mockResolvedValue(LOCAL_USER);
  // The Overview, Deliverables, Decide and Deliver reads answer a plain state unless a test says more.
  // A test that stubbed them first keeps its own answers.
  if (!vi.isMockFunction(deliverablesApi.getOverview)) stubDeliverables();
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
