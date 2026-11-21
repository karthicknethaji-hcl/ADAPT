import { useContext } from "react";
import { useMatch } from "react-router";
import type { RailInitiative } from "../shell/Rail";
import { InitiativesContext, type InitiativesApi } from "./InitiativesContext";

/** The list of initiatives and the changes Home makes. Needs an InitiativesProvider above it. */
export function useInitiatives(): InitiativesApi {
  const api = useContext(InitiativesContext);
  if (api === null) throw new Error("useInitiatives needs an InitiativesProvider above it.");
  return api;
}

/**
 * The initiative whose screen is open, found from the address (/initiatives/<id>/...) in the list,
 * or null: no initiative is open, the list has not loaded, or the id is not in it. It works without
 * a provider, so the shell can be shown on its own.
 */
export function useOpenInitiative(): RailInitiative | null {
  const api = useContext(InitiativesContext);
  const match = useMatch("/initiatives/:id/*");
  const id = match?.params.id;
  if (api === null || id === undefined || api.state.status !== "ready") return null;
  const found = api.state.data.initiatives.find((entry) => entry.id === id);
  return found ? { id: found.id, name: found.name } : null;
}
