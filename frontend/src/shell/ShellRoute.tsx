import { useEffect, useRef } from "react";
import { Outlet, useLocation } from "react-router";
import { useOpenInitiative } from "../initiatives/useInitiatives";
import { AppShell } from "./AppShell";
import { focusPageTitle } from "./focusPageTitle";
import { useActor } from "./useActor";

/** The route that wraps every screen in the shell and loads the local user once. */
export function ShellRoute() {
  const { actor, retry } = useActor();
  // The initiative whose screen is open, so the rail and the breadcrumb name it (FND-01, FND-02).
  const initiative = useOpenInitiative();
  // A route change replaces the screen without reloading the page, so nothing tells a keyboard or
  // screen reader user it happened. Move focus to the new screen's title (or the content area).
  const { pathname } = useLocation();
  // Compare with the last path instead of counting runs: React's development mode runs every
  // effect twice on load, and a counter would take the second run for a navigation.
  const shown = useRef(pathname);
  useEffect(() => {
    if (shown.current === pathname) return;
    shown.current = pathname;
    focusPageTitle();
  }, [pathname]);
  // The prototype's breadcrumb on the form is "Blueprint Studio / New Initiative". No initiative is
  // open there, so the page's own name stands in its place.
  const pageName =
    pathname.replace(/\/+$/, "") === "/initiatives/new" ? "New Initiative" : undefined;
  return (
    <AppShell initiative={initiative} pageName={pageName} actor={actor} onRetryActor={retry}>
      <Outlet />
    </AppShell>
  );
}
