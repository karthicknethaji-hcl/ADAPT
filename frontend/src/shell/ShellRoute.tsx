import { Outlet } from "react-router";
import { AppShell } from "./AppShell";
import { useActor } from "./useActor";

/** The route that wraps every screen in the shell and loads the local user once. */
export function ShellRoute() {
  const actor = useActor();
  return (
    <AppShell actor={actor}>
      <Outlet />
    </AppShell>
  );
}
