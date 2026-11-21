import { createContext } from "react";
import type { DeleteResult, HomeEntry, InitiativesResponse } from "../api/client";

export type InitiativesState =
  | { status: "loading" }
  | { status: "ready"; data: InitiativesResponse }
  | { status: "error"; message: string };

export interface InitiativesApi {
  state: InitiativesState;
  /** Loading has gone on for more than 400 ms, so a screen shows that it is waiting (spec 03 5.4). */
  slow: boolean;
  /** Load again after a failure, showing the waiting state. */
  reload: () => void;
  /** Save a new name. Resolves with the initiative as it now stands; rejects with an ApiError. */
  rename: (id: string, name: string) => Promise<HomeEntry>;
  /** Delete an initiative and its uploads. Rejects with an ApiError. */
  remove: (id: string) => Promise<DeleteResult>;
  /** Add an initiative the screen has just made, or replace one that changed (Frame, M4). */
  upsert: (entry: HomeEntry) => void;
  /** Read the list again without showing a waiting state, so a screen that changed an initiative
   * keeps Home, the rail and the open path right. A failed read leaves the list as it was. */
  refresh: () => Promise<void>;
}

/** Null where no provider is above, so a screen that works without the list can ask for it. */
export const InitiativesContext = createContext<InitiativesApi | null>(null);
