# Change request: M1 Foundation, build record, decisions taken for Nethaji, and spec issues found

**Date:** 21 Nov 2026 | **Milestone:** M1 (M1a backend, M1b frontend) | **Raised by:** Claude Code | **Specs affected:** 01 (FND-03, FND-07, FND-13, FND-14, section 5.2, 5.3, 5.5, 6), 02 (AIS-20), 03 (HOM-06), 05 (DIS-16), 08 (USR-01, USR-06), 09 (section 4.1)
**Status:** For Nethaji and the Designer. **No spec was edited.** Everything in section 2 was decided by Claude Code acting as Nethaji's digital twin, on Nethaji's standing instruction of 21 Nov ("act as my digital twin and take decision on my behalf"). Each can be reversed; section 2 says what reversing it costs.
**Branch:** `m1a-backend-foundation` (it holds M1a and M1b; the plan split them by commit, not by branch). Nothing was pushed and no remote exists.

## 1. What was built, and how it was checked

**M1a, backend.** A JSON file repository behind an interface (atomic writes, per-file locks shared by every repository object, shape-only validation with revalidation on every write, unknown fields passed through, Windows path safety). The review rules (Accept, Edit, Reject, Reset, Comment) as pure functions. The launcher (`python -m app`) and the loopback guard. `GET /api/actor` and the `local` actor.

**M1b, frontend.** Tokens (`tokens.json` to a generated `tokens.css`), the style check, ESLint rules, the component library, the shell (top bar, rail, phase bar, Help panel, account menu), the catalogue page at `/catalogue`, the manual visual checklist for the Designer.

**Checks run** (all on this branch, on the build laptop):
- `scripts/check.ps1`: every step, including a production build whose output is scanned for network addresses. Result is in the final report of the session; it is not repeated here so this file does not go stale.
- Mutation checks: for the repository, the lock tests, the path test and each new regression test were run against the code without its fix and failed (28 of the new backend tests fail on the old source). For the style check, every fault the frontend review listed has a test.
- Three independent reviews: `code-reviewer` on M1a (four Majors, all fixed), `spec-conformance` on M1b, `code-reviewer` on M1b (seven Majors, all fixed or recorded below), a second `code-reviewer` on the M1a fixes (twelve Minors, all fixed or recorded below), and `/code-review`.
- Live checks: the Origin check through the Vite proxy, the narrow-screen shell at 400 px (no sideways scroll on Home or the catalogue, rail collapsed, no toggle, Help as a drawer), the catalogue load (no focus theft, open previews stay open).

**Not checked by any automated test, and left for people:** focus ring visibility, real colour contrast on screen, fidelity to the prototype, screen readers, zoom at 200 and 400 percent in Edge, Windows High Contrast. That is `docs/checks/M1b-manual-visual-checklist.md`. **The Designer and Nethaji sign-off rows are blank.** Nothing in this record says they were done.

## 2. Decisions taken as Nethaji's digital twin (reverse any of them by saying so)

1. **Badge colours.** Reference run is purple (the AI or reference colour in the design rules), Live is blue (information), Illustrative is amber (needs attention). Spec 01 section 5.3 gives no colours for them. *Reversing:* one map in `Badge.tsx`.
2. **Other chip mappings** in `EvidenceBlock` and `ReviewActions`: Basis Stated green and Inferred amber; Confidence High green, Medium blue, Low amber; Provenance Automated purple, Edited and Manual blue; Verification verified and verified by a person green, proposed and spot-check pending amber, rejected red. The word beside the chip always carries the meaning.
3. **Chip text is the Text colour, not black.** The prototype uses black on tints. This is a **visible difference** (checklist 2.2). Reason: black is not a token and the allowed-pairs list proves the Text colour.
4. **Toast.** Six seconds, no Undo: it goes by itself, and it waits while the pointer is over it or focus is inside it. A toast with Undo never times out (WCAG 2.2.1).
5. **ConfirmDialog** starts on Cancel, so a stray Enter does not delete. Escape works wherever focus is. The page behind is inert. Focus returns to the opener, or to the page content if the opener is gone.
6. **Reset clears the reviewer stamp** (`reviewed_by`, `reviewed_at`) and keeps content and provenance, as the earlier change request item 3 decided.
7. **A person's added unit stays Manual when it is edited.** The earlier change request item 4 says an edit "sets provenance to Edited". For a unit whose provenance is Manual, the review service keeps Manual: a Manual unit has no automated original to be "edited from". It is tested and written in the commit message, but **it was not in the earlier change request and had no recorded approval** (second code review, Minor 9). *Reversing:* one line in `review.py`.
8. **A unit a verifier rejected can be neither accepted nor edited**, in the service and in `ReviewActions`. FND-10 says a failed unit is rejected, not repaired.
9. **Reject takes an optional note**, as the earlier change request item 3 settled. Restore is not built.
10. **The actor seam.** Review functions take an `actor` parameter that defaults to `local`, so a second user is a parameter, not a rewrite (USR-03, spec 08 section 5.3).
11. **Unit id pattern** `[A-Za-z0-9][A-Za-z0-9._#-]{0,127}`: spec ids are `STEP-0001`, `REQ-001`, `QA#12`. Initiative id is `ini-` and eight lowercase hex digits (spec 03 section 6). Unit kind is a lowercase slug and Windows reserved device names are refused.
12. **Guard additions beyond USR-05.** Exactly one `Host` header; an `Origin` header, when present, must equal the configured frontend origin (a page on another site is refused, which CORS alone would not do); `Sec-Fetch-Site: cross-site` is refused (a browser sends no `Origin` on a cross-site `<img>` or `<script>` GET); unknown ASGI scope types raise; `/docs`, `/redoc` and `/openapi.json` are off because the first two load scripts from a CDN. The only GET routes are `/api/health` and `/api/actor`, and a test pins that list so adding one is a decision.
13. **`FRONTEND_ORIGIN` must be written the way a browser sends it** (lowercase, no default port, no trailing slash) or the app refuses to start. Open the app at `http://localhost:5173`; `http://127.0.0.1:5173` loads but a later POST would carry the other origin and be refused.
14. **Synced-folder warning** when the data folder is under OneDrive or a similar service. It traces to approval condition 5 ("the repo is local and not OneDrive-synced").
15. **New tokens, all marked `proposed` in `tokens.json`** and shown for the Designer: amber tint, green tint, purple border (section 5.2 gaps); the spacing scale (derived from the prototype stylesheet); every size, layer and motion value that neither spec 01 nor the prototype gives (icon, avatar, content width, dialog width, card minimum, strip height, current-strip height, and so on); the `narrow` breakpoint (800 px). New allowed pairs include `white|deep-purple` and the overlay scrim (an `overlay` token carries no text, so it takes no pair).
16. **Visible differences from the prototype**, beyond chip text: the focus ring is the 2 px purple ring with a 2 px gap the spec asks for; spacing is the derived scale; the current progress-strip segment is taller than the others so it differs by more than colour; the rail's active item is bold with a purple edge. **After the first look by Nethaji (21 Nov), made to match the prototype:** the top bar is solid navy with white text and no divider (it was white); the rail toggle is icon-only under a "Navigation" heading; page titles are 22 px and navy, sections 16 px and sub-sections 14 px (titles were 26 px and dark grey); the content area and the Help panel show no focus outline when code places focus there (they are not controls and are not tab stops).
17. **Narrow screens.** At and below 800 CSS px (which is what 200 and 400 percent zoom give on a normal window) the rail stays collapsed with no toggle, and Help opens as a drawer over the page. Spec 01 says nothing about this; WCAG 1.4.10 (reflow) needs something.
18. **Route changes move focus** to the new screen's title (or the content area), so a keyboard or screen reader user is told the page changed.
19. **Account menu name.** The avatar button is named "Account menu for Local user (LU)" so its accessible name contains the visible initials (WCAG 2.5.3). Name "Local user" and initials "LU" are Nethaji's default (question 2 of the plan).
20. **Dependencies** as approved (question 3): exact versions, lockfile committed, `npm ci`, licences reviewed (lightningcss is MPL-2.0 and is a build tool only), nothing under about two weeks old, no `eslint-plugin-jsx-a11y` and no `vitest-axe`. The italic cut of DM Sans (400) was added from the same package for "Not recorded".

## 3. Coverage matrix (Full, Partial, Not covered)

"Full" means built, tested, and not waiting on a later milestone. Stories S-F3, S-F4 and S-F7 are **not claimed**: they need screens that do not exist yet.

| ID | Status | What is there, and what is not |
|---|---|---|
| FND-01 | Full | Top bar, breadcrumb, account menu as components. No initiative can be opened until M2. |
| FND-02 | Full | Rail, collapse, order. A preview names the current page. |
| FND-03 | Partial | Phase bar structure (title, status chip, strip, Download). Phase labels and the status vocabulary come from the modules (earlier change request item 6). |
| FND-04 | Partial | Help only, as decided. Refine with AI and Evidence arrive with M4 and M5. |
| FND-05 | Full | Toast with Undo, confirm dialog. |
| FND-06 | Full | `Value`, `StatTile`, `ProgressBar`, `EvidenceBlock`, `InitiativeCard`: a missing value says "Not recorded", never 0, a dash or an example. NaN counts as missing. |
| FND-07 | Partial | The badges and the card badge exist. "On every screen that shows either" is per screen, from M2. |
| FND-08 | Full | Illustrative badge; the catalogue carries it and says its content is synthetic. |
| FND-09 | Partial | The repository stores and checks the shape; `EvidenceBlock` shows the fields. The Evidence side-panel mode is M5. |
| FND-10 | Partial | The review service and `ReviewActions` refuse Accept and Edit on a verifier-rejected unit. The verifiers are M3. |
| FND-11 | Full | Accept, Edit (reason, original kept in history), Reject, Reset, Comment, and `is_counted`. Restore (DIS-16) is not built. |
| FND-12 | Full | "Not stated in source" and the reason a person gave; "Not recorded" when there is no reason. |
| FND-13 | Partial | Empty, error, rejected, approved, Reference run, Live are in the library. Loading, partial and stale belong to the screens that fetch data (M2 to M4). |
| FND-14 | Full | JSON files behind an interface, loopback only, no login. The uploads folder is created by the first upload (M5). |
| FND-15 | Full | Atomic writes, retried on Windows sharing violations, deterministic output. |
| FND-16 | Full | Fonts and icons bundled; the build output is scanned and the scan is in the gate. |
| FND-17 | Partial | Automated axe on every component and both screens, keyboard tests, focus handling. Colour contrast is proven from the tokens, not on screen. The manual checklist is unsigned and no screen reader was used. |
| FND-18 | Full | One tokens file, generated stylesheet, sync check. |
| FND-19 | Full, with limits | The style check is stricter than at first (the frontend review found twelve forms that slipped through). It cannot see a value built at run time. |
| FND-20 | Partial | A structure test refuses a screen or shell stylesheet that copies a library pattern. It is a heuristic; the Designer's catalogue review is the real check. |
| FND-21 | Partial | Every library component is in the catalogue, and a test pins the states each must show. Designer review is pending. |
| FND-22 | Full | `DataTable`: caption, header scope, row headers, a scroll box that takes focus. |
| FND-23 | Partial | The components outside section 5.5 are listed in the checklist (3b) for Designer approval. Not yet approved. |
| FND-24 | Full | Inline style only in `src/ui/layout`, and not from code. |
| FND-25 | Full | One `Icon` component. |
| USR-01 | Full | Initials, name, three disabled items each saying "Not available in this version". |
| USR-02 | Full | No such screens; the routes show "Page not found". |
| USR-03 | Full | `local` is the actor of every change; `approved_by` exists on no record until M7. |
| USR-04 | Full | Initiative `owner` is `local` and a save cannot change it. |
| USR-05 | Partial | The launcher refuses a non-loopback host and the guard refuses non-loopback requests. Under a direct `uvicorn --host 0.0.0.0` the socket still binds and only the guard answers. This is documented in four places; do not start the app that way. |
| USR-06 | Not covered | The call log and version records belong to M0 and M3. See issue 4 below. |
| HOM-06, HOM-14 (components only) | Partial | `InitiativeCard` (badge, current phase, "Next:"), the view switch and the kebab menu. The Home screen is M2. |

## 4. Spec issues for Nethaji (nothing was guessed; nothing was edited)

1. **Spec 09 section 4.1, the M1 acceptance row**, is only partly met: the Designer's review of the catalogue and the milestone's screens against the prototype has not happened.
2. **FND-07 against HOM-06.** FND-07 puts Live "on the initiative card on Home"; HOM-06 lists no badge field and no current phase on the card. The card shows both. Please say whether HOM-06 should.
3. **FND-03.** The status chip labels and the phase labels are not listed anywhere. The component takes them as props.
4. **USR-06 against AIS-20.** USR-06 says the call log names the actor `local`; AIS-20 defines the call log without an actor field. One of them should change.
5. **FND-14 against USR-03.** FND-14 says "no user table"; USR-03 says every change records an actor. Both hold here, but FND-14 does not say where the actor lives, so it is a constant.
6. **Spec 01 section 6 has no home** for the verifier's reason or a person's reason for a Manual unit. They live in pass-through fields and in history entries. Please decide where they belong before M3.
7. **Section 5.2 token gaps.** Colours for Live, Illustrative, the amber and green tints, and the purple border are missing; the spacing scale and every size are missing. All are marked `proposed`.
8. **DIS-16 Restore against FND-11.** Restore exists in DIS-16 and the prototype but not in FND-11. It is not built.
9. **Reject reason.** Nobody has specified a required reason on Reject; the service takes an optional note. If it is required, S-F5 scenario 2, DIS-16 and DIS-25 need editing first.
10. **Spec 08** should say "Local user" and "LU" (question 2 of the plan); it does not.
11. **FND-13 and the frontend rules** say every async view handles loading, partial and stale. The library cannot, because those are about data. Please confirm that the module specs own them.

## 5. Incident and open items

- **A second session merged into this branch.** Commit `3c77d68` is a merge from `m0-bootstrap` made by another session while this one worked. It was checked (no loss of M1a work, gate green after) and left in place.
- **M0 items still with Nethaji.** `CLAUDE.md` line 3 ("Status: specs drafted, code not started") and non-negotiable 9 wording are left for Nethaji to edit; the M0 change requests have decisions waiting.
- **Uncommitted files that are not mine.** The specs under `docs/specs/` and the prompt drafts under `prompts/` were already modified or untracked when the session began. They were not staged and not changed.
- **`/code-review` (high) findings left unfixed, with reasons:** (1) a confirm dialog makes the whole app root inert, so a plain toast raised while it is open is not announced (a toast with Undo stays; fixing it needs the toast region outside the root, a shell decision for M2); (2) `Rail` has a `previewActivePath` prop that only the catalogue uses (a preview cannot sit in a second router; the prop is documented as catalogue-only); (3) the lock table holds one small lock per file path for the life of the process and is never pruned. The other six findings were fixed.
- **Known limits in the build, stated so nobody assumes more:** the style check reads flat CSS and static text; the structure test is a name heuristic; the repository takes locks within one process (the launcher runs one worker); a data folder path of about 190 characters or more can fail on Windows with long paths switched off (the message says "No such file or directory"); `get_unit` then `put_unit` is not safe for a change (use `update_unit`).
- **Sign-off still needed:** the Designer and Nethaji on `docs/checks/M1b-manual-visual-checklist.md`, including the components outside section 5.5 (3b) and the proposed tokens (3.7).
