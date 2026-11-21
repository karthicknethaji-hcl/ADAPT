import js from "@eslint/js";
import prettier from "eslint-config-prettier";
import reactHooks from "eslint-plugin-react-hooks";
import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";

// "strict" includes no-explicit-any and no-non-null-assertion (frontend rules: no `any`; no
// non-null assertion without a comment).
//
// eslint-plugin-jsx-a11y is not used: it declares support for ESLint 9 and below, and this project
// is on ESLint 10. The bare-element rules below and the axe tests (src/test/axe.ts) do the job.
const BARE_ELEMENTS = "button|input|select|textarea|table";

export default defineConfig([
  globalIgnores(["dist"]),
  {
    files: ["**/*.{ts,tsx}"],
    extends: [js.configs.recommended, tseslint.configs.strict, reactHooks.configs.flat.recommended],
  },
  {
    // Never render document text as HTML (frontend rules).
    files: ["src/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']",
          message: "Render document text as text. Never use dangerouslySetInnerHTML.",
        },
      ],
    },
  },
  {
    // Feature code composes the library. Bare controls live only inside src/ui (FND-20, FND-22).
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/ui/**", "src/**/*.test.{ts,tsx}", "src/test/**"],
    rules: {
      "no-restricted-syntax": [
        "error",
        {
          selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']",
          message: "Render document text as text. Never use dangerouslySetInnerHTML.",
        },
        {
          selector: `JSXOpeningElement[name.name=/^(${BARE_ELEMENTS})$/]`,
          message:
            "Use Button, TextInput, Select or DataTable from src/ui instead of a bare control (FND-20, FND-22).",
        },
      ],
    },
  },
  {
    // All network access goes through the one API module (frontend rules).
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/api/**", "src/**/*.test.{ts,tsx}", "src/test/**"],
    rules: {
      "no-restricted-globals": [
        "error",
        { name: "fetch", message: "Call the backend through src/api only." },
        { name: "XMLHttpRequest", message: "Call the backend through src/api only." },
        { name: "WebSocket", message: "Call the backend through src/api only." },
        { name: "EventSource", message: "Call the backend through src/api only." },
      ],
      "no-restricted-properties": [
        "error",
        { object: "window", property: "fetch", message: "Call the backend through src/api only." },
        {
          object: "globalThis",
          property: "fetch",
          message: "Call the backend through src/api only.",
        },
      ],
    },
  },
  {
    // The build scripts run in Node.
    files: ["scripts/**/*.mjs"],
    extends: [js.configs.recommended],
    languageOptions: {
      globals: { process: "readonly", console: "readonly" },
    },
  },
  prettier,
]);
