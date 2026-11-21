// Test setup: jest-dom matchers, cleanup after each test, and the few browser APIs jsdom lacks.
import "@testing-library/jest-dom/vitest";
import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";

// A screen test renders the whole app and waits for it with findBy and waitFor. Under load (the gate
// runs beside reviewers, and a screen with a long tree is slow to draw in jsdom) the library's
// one-second default has failed a test that passes alone; five seconds only changes how long a
// real failure takes to be reported.
configure({ asyncUtilTimeout: 5000 });

afterEach(() => {
  cleanup();
});

if (typeof window.matchMedia !== "function") {
  window.matchMedia = (query: string): MediaQueryList => ({
    matches: false,
    media: query,
    onchange: null,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
    addListener: () => undefined,
    removeListener: () => undefined,
    dispatchEvent: () => false,
  });
}
