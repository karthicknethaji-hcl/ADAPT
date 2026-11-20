---
paths:
  - "frontend/**"
---
# Frontend standards (React and TypeScript)

- TypeScript strict. No `any`; no non-null assertions without a comment saying why.
- Function components and hooks. One component per file, named like the file. Props are typed and minimal; shared patterns come from `src/ui/`, not from a screen folder.
- All network access goes through one API module. Components never call `fetch` directly.
- State stays as local as possible; lift only when two components need it. Derived values are computed, not stored.
- No inline `style` except layout values passed as component props. No raw hex, pixel sizes or radii; use tokens.
- Accessibility: real `<button>`, `<a>`, `<input>` with `<label>`; tabular data uses the DataTable component with table or grid semantics; focus is visible; meaning is never colour alone; dialogs trap and restore focus; live status is announced.
- Never use `dangerouslySetInnerHTML`. Render document text as text.
- Every async view handles empty, loading, partial, error, stale and approved states (spec 01, 5.4).
- Tests with Vitest and Testing Library (confirm the choice in M0); accessibility checks with an axe-based test on the catalogue page and each screen. Tests name the story ID they cover.
- Lint and format with the project's ESLint and Prettier config; they must pass.
