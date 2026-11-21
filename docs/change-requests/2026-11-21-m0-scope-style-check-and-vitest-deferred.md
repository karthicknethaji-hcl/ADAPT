# Change request: M0 scope trimmed, style check and frontend test stack deferred to M1

**Date:** 21 Nov 2026 | **Milestone:** M0 | **Raised by:** Claude Code | **Specs affected:** 09 (section 4.1 M0 row, section 4.3), 01 (FND-19, S-F8)
**Status:** Decision given by Nethaji in chat on 21 Nov 2026 ("Option B, trimmed"). Built as stated. No spec was edited.

## Deviation from the spec 09 M0 row
The M0 row says the acceptance test includes "a raw hex colour fails the style check". **M0 does not meet that item.** The style check (`frontend/scripts/style-check.mjs` and its test) and the Vitest and Testing Library stack are deferred to M1, because they need the tokens and components that M1 builds. That reason holds for the "names the token to use" half of S-F8 and for the component lint rules. It does not hold for the M0 sentence itself: a check that fails on a raw hex colour needs no tokens. The deferral stands as decided; a hex-only check could still be built in M0 if wanted.

## Consequences

| Area | Effect |
|---|---|
| FND-19, S-F8 first scenario (raw hex fails the style check, naming the file and the token) | **Not covered in M0.** There is no style check yet. M1 builds it, with the token hint |
| Spec 09 section 4.3, item 2 (no raw hex, size or inline style; no bare button, input or table) | Not enforced in M0. `frontend/src` holds one text-only component with no CSS, so nothing violates it, but nothing checks it either |
| `.claude/rules/frontend.md` (Vitest and Testing Library "confirm in M0"; Prettier must pass) | Neither is installed. `npm test` does not exist until M1. The choice of Vitest and Testing Library is therefore still unconfirmed |
| `scripts/check.ps1` | Frontend steps are ESLint and tsc only |
| Axe-based accessibility test | M1, with the catalogue page |

## Prettier
The instruction was "tsc and ESLint only", so Prettier was not installed either, although `frontend.md` requires it to pass. **Decision needed:** keep Prettier in M1 with the style check (assumed), or add it now.

## What the frontend has instead
ESLint with typescript-eslint strict and react-hooks. Planted faults were rejected: an `any`, a non-null assertion and a conditional hook call. `tsc` runs in strict mode, with `noUncheckedIndexedAccess` and unused-code checks on.

## TypeScript version
TypeScript is pinned to 6.0.3, not the latest 7.0.2, because typescript-eslint 8.73.0 declares support for TypeScript below 6.1. A dry run shows npm would only warn ("overriding peer dependency") about 7.0.2, not refuse it, so this is a choice to stay inside the supported range, not a forced one. Revisit when typescript-eslint declares support for 7.
