import { useEffect, useRef } from "react";
import { Outlet, useLocation } from "react-router";
import { useOpenInitiative } from "../initiatives/useInitiatives";
import { AppShell } from "./AppShell";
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
    const target =
      document.querySelector<HTMLElement>("main h1") ?? document.querySelector<HTMLElement>("main");
    if (!target) return;
    if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
    target.focus();
  }, [pathname]);
  return (
    <AppShell initiative={initiative} actor={actor} onRetryActor={retry}>
      <Outlet />
    </AppShell>
  );
}
