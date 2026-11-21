import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Port 5173 matches FRONTEND_ORIGIN in .env.example. Vite's env folder stays frontend/, so the
// root .env (which holds the API key) is never read by the frontend toolchain.
//
// The browser only ever talks to its own origin. /api is forwarded to the backend, which listens on
// 127.0.0.1 only and refuses any Host header that is not localhost or 127.0.0.1. The proxy keeps
// the browser's Host (localhost:5173), which the backend accepts.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: { "/api": { target: "http://127.0.0.1:8000" } },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    // The catalogue and the screens render a lot in jsdom, and the gate shares the machine with other
    // work: a test that passes alone must not fail at five seconds because the machine was busy.
    testTimeout: 30_000,
    include: ["src/**/*.test.{ts,tsx}", "scripts/**/*.test.mjs"],
    css: { modules: { classNameStrategy: "non-scoped" } },
  },
});
