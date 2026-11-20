import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Port 5173 matches FRONTEND_ORIGIN in .env.example. Vite's env folder stays frontend/, so the
// root .env (which holds the API key) is never read by the frontend toolchain.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true },
});
