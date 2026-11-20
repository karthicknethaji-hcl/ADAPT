import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";

// "strict" includes no-explicit-any and no-non-null-assertion (frontend rules: no `any`; no
// non-null assertion without a comment). Bare <button>, <input> and <table> rules, Prettier and
// the style check arrive with the component library in M1.
export default defineConfig([
  globalIgnores(["dist"]),
  {
    files: ["**/*.{ts,tsx}"],
    extends: [js.configs.recommended, tseslint.configs.strict, reactHooks.configs.flat.recommended],
  },
]);
