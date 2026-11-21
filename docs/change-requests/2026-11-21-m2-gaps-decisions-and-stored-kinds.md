# Change request: M2 Home and reference data. Gaps 1 to 14, the decisions applied, the stored kinds, and what reading the unread files changed

**Date:** 21 Nov 2026 | **Revision:** 2, after Nethaji's rulings of 21 Nov (industry, D, B, H) | **Milestone:** M2 | **Raised by:** Claude Code
**Specs affected:** 00 (section 8), 01 (FND-03, 06, 07, 09, 13; section 6), 02 (sections 4.1, 4.2, 4.3), 03 (HOM-03, 04, 06, 12; sections 5.2, 5.4, 6), 04 (FRM-02, 08; section 5.2), 05 (DIS-09, 17, 31; sections 5.2), 06 (section 5.2), 07 (OVW-03), 10 (REF-02, 04, 05, 08, 09; sections 4, 5.4, 5.5)
**Status:** **Approved by Nethaji on 21 Nov 2026 ("Approve defaults"): decisions A, C, E, F, G, I, J, K and L are accepted as their defaults in section 7.2** [F: Nethaji, chat]. No spec was edited by this document [F: this session]. Written on branch `m1a-backend-foundation` at HEAD `c0416d9`, and committed on `m2-home-reference-data` [F: `git log`]. Sections 0 to 8 are the text Nethaji approved, unchanged except for this line.

**How every statement is labelled.**
- `[F: file]` is a fact and names the file or event it comes from. `[P]` is a proposal, not agreed. `[U]` is unknown.
- **"v0.8 file"** is `engagements/basf-ptw/WS1_AsIsProcessMap_RoleMatrix.html`, read by script on 21 Nov 2026. Only field names, types and counts are used, and no BASF text appears in this file [F: CLAUDE.md non-negotiable 9].
- **Spec line numbers** are those of the working-tree files, because the specs have uncommitted edits [F: `git status`].
- **"Nethaji, approval"** is his approval of the M2 plan. **"Nethaji, rulings"** is his later message with the industry, D, B and H rulings. Both are 21 Nov [F: chat].
- **"This session"** means something I read or ran during this work [F: this session].
- Each sentence in sections 0 to 4 and 6 to 8 carries its own label. In section 5, a column header carries the label for the whole column, and each cell in a Difference or Proposed column carries its own.

## 0. What was read, and where M1 stands

**Read** [F: this session]:
- Specs 00, 02, 05, 06, 07 and 08 in full, and the parts of 01, 03, 04, 09 and 10 named in this file.
- The shell (`ShellRoute`, `AppShell`, `Rail`, `PhaseBar`, `TopBar`) and the components `Menu`, `KebabMenu`, `DataTable`, `Select`, `TextInput`, `ProgressBar`, `ProgressStrip`, `StatTile`, `Badge`, `Banner`, `ConfirmDialog`, `Value`, `SegmentedControl`, `EmptyState`, `InitiativeCard`.
- `loopback_guard.py`, `paths.py`, `json_store.py`, `atomic.py`, `errors.py`, `test_main.py`, the route-pin test and `scripts/check.ps1`.
- Seven Home screenshots, and the output schema of the 14 prompts for M4 to M7 that return entities. The five `p12.refine_*` prompts return proposals, not entities, and are not compared.
- The seed record `WS1_Explorer_v08_Version_Record.md`, the checklist `M1b-manual-visual-checklist.md`, and both Designer-review commits.

**Hash reconciled.**
- The seed record's SHA-256 is `dbd69db9c995ca27222c331680fc5945c1983842701d9931f0537797249836e7` and its size is 9,631,373 bytes. Both equal the v0.8 file and spec 10 [F: seed record line 4; v0.8 file, computed; spec 10 line 14].
- The record names the file `BASF_PTW_AsIs_Process_Explorer_v0.8.html`; the file on disk is `WS1_AsIsProcessMap_RoleMatrix.html` [F: seed record line 4; directory listing]. They are the same bytes under two names [F: hash match].
- The manifest records the on-disk name, the hash, the size, and the record's name as an attribute [P]. The seed record is readable, so this reconciliation is not [U] [F: this session].

**M1 is not signed off.**
- The Designer and Nethaji sign-off rows are empty [F: `docs/checks/M1b-manual-visual-checklist.md` lines 91 and 92].
- Every Result cell in sections 1 to 5 of the checklist is empty [F: checklist lines 17 to 85].
- The "Approved" column for the components outside spec 01 section 5.5 is empty, including Badge (3b.1) [F: checklist lines 63 to 69].
- A Designer review did take place on 21 Nov, and two commits applied it: `f17f856` (navy top bar, icon-only rail toggle, heading sizes, no outline on the content area) and `c0416d9` (navy page titles). The checklist rows record "changed after the first review", and 3.8 records "Navy chosen by Nethaji on 21 Nov" [F: `git log`; checklist lines 48, 51, 54].
- So a review has begun and no decision is recorded [F: the same lines].

**What the two Designer commits change in the M2 plan.**

| Change in the commits | Effect on M2 | Label |
|---|---|---|
| `InitiativeCard`, `KebabMenu`, `DataTable`, `ConfirmDialog`, `Banner`, `ProgressStrip`, `ShellRoute` and `AppShell` are not in either commit's file list. | The components M2 consumes keep the API I planned against. | [F: `git show --stat f17f856`, `c0416d9`] |
| `Menu` gained an optional `triggerTone`. `Button` gained a `inverse` variant and an `iconOnly` prop. `Rail` gained a "Navigation" header with an icon-only toggle. | These are additive. M2 uses none of them except the rail as it now is. | [F: `git show f17f856`] |
| Page titles are 22 px and navy through `Heading`; sections are 16 and sub-sections 14. | Home and the placeholders get the navy 22 px title from `PageHeader` and must not restyle it. | [F: `Heading.module.css`; `frontend/scripts/look.test.mjs`] |
| `main:focus-visible, aside:focus-visible` now show no outline. The page title keeps its ring. `ShellRoute` moves focus to `main h1` after a route change. | Every M2 route must render an `h1`, or a keyboard user's focus lands on an area with no visible ring. I will test this on Home and on every placeholder. | [F: `global.css`; `ShellRoute.tsx` lines 18 to 22; commit `f17f856` message] [P: the test] |
| `look.test.mjs` is a new gate test. It reads `shell/TopBar.module.css`, `ui/Heading/Heading.module.css`, `ui/tokens/tokens.json` and `ui/global.css`. | M2 changes none of those four files except possibly `tokens.json`. It reads only `global.css` for outline removal, so M2 module sheets are not checked by it. | [F: `look.test.mjs`] [P: M2 removes no outline anywhere] |
| M1 is unsigned and the Designer's findings land on `m1a-backend-foundation`. | Cut `m2-home-reference-data` from `c0416d9` and merge later M1 fixes into it before the M2 review, as `3c77d68` did for M0. A merge step is added to the plan. | [F: `git log` shows `3c77d68`] [P] |
| The Badge approval (3b.1) is empty. | The `synthetic` kind and the `supplied` strip state added by M2 join the Designer's list for approval. | [F: checklist line 63] [P] |

## 1. Decisions applied

| # | Decision | Label |
|---|---|---|
| D1 | `Basis`, `Confidence` and `Provenance` each gain the value "Not recorded". | [F: Nethaji, approval] |
| | The `Unit` validator accepts it only for a unit whose origin is a reference import. | [F: Nethaji, approval] |
| | A unit from the live pipeline carrying it is rejected, not repaired, and a test covers both cases. | [F: Nethaji, approval] |
| D2 | Structural records are stored verbatim under `records/`. | [F: Nethaji, approval] |
| | Section 5 lists every kind and field beside the output schema of the matching prompt and proposes one shape where they differ. | [F: Nethaji, approval] |
| | Nethaji approves or rejects each before M4 uses it. | [F: Nethaji, approval] |
| D3 | Home values are shown in section 4, each labelled by how it is obtained. | [F: Nethaji, approval] |
| | The attention rule and the Next chain of spec 03 are applied as written. Nothing is adjusted. | [F: Nethaji, rulings: "Do not change the attention rule or the Next chain"] |
| D4 | The reference card's industry is **"Chemicals" if that value is in the Frame industry pick list in the specs or the prototype, and "Manufacturing" if not**. | [F: Nethaji, rulings] |
| | "Chemicals" is not in the prototype's 15-option list, and the specs hold no list. So the value is **"Manufacturing"**, spelled as the prototype spells it. | [F: prototype `datalist id="inds"`; spec 04 lines 53 and 248; spec 09 line 90] |
| | The "Chemicals" in the screenshot index was typed by the person who captured the screens, not chosen from the list. | [F: `docs/prototype/screens/INDEX.md` line 3] |
| D5 | Deliverables is "Not recorded" until M8. The baseline label (spec 10 section 5.4) stays open and is listed in section 8. | [F: Nethaji, approval] |
| D6 | Placeholders and stored counts stand in for later screens. H1 scenario 2, H4, R1 scenario 3 and H5 are recorded Partial until M4 to M8. | [F: Nethaji, approval] |
| D7 | A dev-only synthetic script writes only to a separate folder and refuses to run if the target is `data/`. Every synthetic initiative is badged "Synthetic", never "Reference run". The script is excluded from the shipped build. | [F: Nethaji, approval] |
| D8 | **Ruling H.** Two tests of the script stay inside the gate: (1) the script refuses to write into `data/`; (2) every synthetic initiative carries the Synthetic badge. All other behaviour of the script stays outside the gate. | [F: Nethaji, rulings] |
| D9 | The reference initiative's id is fixed in the manifest and the hash is stored as an attribute. The "derived from the hash" statement is withdrawn. | [F: Nethaji, approval] |
| D10 | Gap 3: every unit's source must resolve to a source record, and an unresolved one fails the load check. Gap 4: extract all 75 images and record 71 against 75 as a spec 10 correction. Gap 9: staging then rename, retry for Windows handles, delete orphaned staging folders at startup, guard a double start under reload. Gap 11: skeleton and unreadable cards go to the catalogue and wait for the Designer; until then the existing Banner and text states. Gap 13: update the pin test on purpose, PATCH and DELETE only from the app origin, the loopback and origin guard stays on DELETE. Gap 14: its own commit. | [F: Nethaji, approval] |
| D11 | `check.ps1` prints the number of skipped golden tests. Milestone sign-off needs one recorded run where the goldens ran, not skipped. | [F: Nethaji, approval] |
| D12 | **Ruling D.** The attention rule and the Next chain are unchanged. The Frame phase state of the reference initiative is **"Supplied (imported), not confirmed"**. Next stays "Confirm the baseline". The card appears in Needs Your Attention by the first clause. Section 4 proposes changing only the Frame phase-state vocabulary and the matching spec line. | [F: Nethaji, rulings] |
| D13 | **Ruling B.** I do not choose an L4 for the 21 multi-L4 units and I do not edit the data. Imported units are exempt from the one-L4 verifier rule through `origin`. They are flagged "multi-L4", and the count is shown on the load record. The live pipeline keeps the one-L4 rule. "Should one statement be allowed more than one capability" becomes an open item for M5 and spec 02. | [F: Nethaji, rulings] |

## 2. Gaps 1 to 14

| # | Gap | Resolution | Effect on the build |
|---|---|---|---|
| 1 | The data holds basis, confidence and provenance for steps and RACI cells only. [F: v0.8 file] Units, roles, nodes, rules and conflicts hold none. [F: v0.8 file] `Unit` requires Stated or Inferred, High, Medium or Low, and Automated, Edited or Manual. [F: `backend/repository/models.py`] | D1. [F: Nethaji, approval] A new required field `origin` (`reference_import`, `live`, `manual`) tells the validator when "Not recorded" is allowed. [P: the decision names "origin = reference import" and `Unit` has no such field] | `models.py` gains the three enum values and `origin`, and a model validator refuses "Not recorded" unless `origin` is `reference_import`. [P] The M1 fixtures and `review.py` get `origin`. [P] Tests: a reference import accepts it; live and manual are rejected, through `Unit` and through a write, which revalidates. [P: `_revalidated` in `json_store.py` runs on every write] |
| 2 | No stored shape or kind list exists for most loaded entities. [F: spec 01 section 6; spec 04 section 5.2; spec 05] | D2. [F: Nethaji, approval] | Eleven unit kinds and the `records/` files in section 5. [P] Nothing is renamed: the whole recorded entry is kept as `recorded`. [P] |
| 3 | The source IDs are in three spaces: unit `src` (1A, 1B-CW, 1B-HW, 1C), source records (1A, CW, HW, CS, QA, SWIFT, BRIEF, 1C), and target-sample quotes `cm.so` (SWIFT-CW, SWIFT-HW). [F: v0.8 file] File names in `reg.sources` use spaces where the disk uses underscores, and 6 of the 8 records match no file on disk by name (CS names no file of its own). [F: v0.8 file; `engagements/basf-ptw/inputs/` listing] CS has no file of its own (1A slides 78 to 79) and SWIFT is two PDFs. [F: v0.8 file `reg.sources`; `inputs/` listing] | D10. [F: Nethaji, approval] An explicit mapping table in the manifest: 1B-CW to CW, 1B-HW to HW, SWIFT-CW and SWIFT-HW to SWIFT. [P] With that table every source resolves: 336 of 336 units, 90 of 90 steps by their first reference, and every evidence entry of every cell, rule, conflict, duty, authority and signature line. [F: v0.8 file, computed 21 Nov] | A load check "every source resolves". An unresolved source fails the load and creates no initiative. [F: Nethaji, approval] A test plants one. [P] |
| 4 | Spec 10 REF-08 says 71 embedded images. [F: spec 10 REF-08] The file holds 71 in `slides` and 4 in `rmslides`, which is 75 distinct JPEG data URIs with no overlap. [F: v0.8 file, computed] Spec 00 already says "71 slide images plus 4 role-matrix images", and the record says the four are slides 16, 17, 43 and 98. [F: spec 00 section 8; seed record line 28] | D10. [F: Nethaji, approval] Extract all 75. **Spec 10 correction for Nethaji:** REF-08 and section 0 should say 75 (71 + 4). [P] | Golden count 75. [P] |
| 5 | Home facts for the reference initiative are unspecified. [F: specs 03 and 10] | D3, D4 and D12; section 4. [F: Nethaji] | `progress.py` rules and tests. [P] |
| 6 | Open Items: spec 03 counts `open_item` units "not closed" and defines "closed" nowhere. [F: spec 03 line 166] The data holds status "Candidate" on the 27 differences and none on the 22 not-supplied items, which carry a disposition (Needed 8, Decide 11, Needed if CSE in scope 2, Low 1). [F: v0.8 file `cm.flags`, `cm.rns`] | "Closed" is not defined. [F: Nethaji, approval: "Do not define closed"] The count is the number of `open_item` units, which is 49 (27 + 22). [P] It will change in M5 and M6, when the code-computed items (Not Read, Not Evidenced, Role Gap, Role Conflict, Outside the Map) arrive. [F: spec 05 DIS-42; Nethaji, approval] | One pure function; a test pins 49 and a comment names M5 and M6. [P] |
| 7 | Spec 10 section 5.5 says an empty Home appears only if the file is missing, and also says a missing file is named with where to put it. [F: spec 10 section 5.5] | Show the empty state and a Banner naming the path and the expected file name. [P] | A Home test for both. [P] |
| 8 | H1 scenario 2 needs the New Initiative form (M4). H4 needs the form (M4) and Overview (M8). R1 scenario 3 names the map, steps and RACI screens (M4 to M6). H5 needs a user-created initiative, which M4 creates. [F: specs 03, 04, 10; spec 09 section 4.1] | D6. [F: Nethaji, approval] Routes go to placeholder pages that name the milestone that builds them, and counts are proved from storage. [P] | The coverage matrix marks the four Partial. [F: Nethaji, approval] |
| 9 | REF-06 keeps an initiative whose counts fail. R1 creates nothing on a hash mismatch. A crash mid-load is covered by neither. [F: spec 10 REF-06, R1] | D10. [F: Nethaji, approval] Build in `<data>/staging/`, outside `initiatives/`, because the repository lists any folder under `initiatives/`, including one with a non-id name, as unreadable. [F: `json_store.py` `_load_listed`] Rename into place with retry on Windows sharing errors, and delete orphaned staging folders at startup. [F: Nethaji, approval] One loader at a time: an OS file lock on `staging/.loader.lock` (`msvcrt.locking` on Windows, `fcntl.flock` elsewhere), released when the process ends, so no stale lock exists. [P] Not `os.kill(pid, 0)`: on Windows a signal other than the console-control ones terminates the process. [P: from the Python `os.kill` documentation, which I did not re-read here] | Tests: a crash between write and rename leaves nothing visible; a second start while locked skips; an orphan is removed. [P] |
| 10 | The "recorded" hash has no stated location. [F: spec 10 REF-02] | A committed constant in `backend/loaders/reference_manifest.py` with the size, the on-disk name and the record's name. [P] It is reconciled in section 0. [F: seed record line 4] | A manifest test compares it to the file when the file is present. [P] |
| 11 | Home needs four things not in the inventory. [F: spec 01 section 5.5; `frontend/src/ui` listing] (a) A skeleton card and (b) an unreadable-initiative card, both required by spec 03 section 5.4. [F: spec 03 section 5.4] (c) A stacked "Where They Are" bar, which the prototype draws and `ProgressBar` (a single `<progress>`) cannot. [F: `03-home-cards.png`; `ProgressBar.tsx`] (d) A `synthetic` badge kind and (e) a fourth phase-strip state `supplied`; `Badge` has three kinds and `StepState` has three values. [F: `Badge.tsx`; `ProgressStrip.tsx`] | D10 for (a) to (c). [F: Nethaji, approval] **Until the Designer approves:** loading shows a `Banner`; an unreadable folder shows a `Banner` with the folder and reason; "Where They Are" shows five counts as text. [P] **(d) and (e) are variants of existing components, built in M2 with a catalogue state each, marked proposed, and put to the Designer with 3b.1.** [P] Because (d) is needed for D8 test 2, the script is not used for any review until the Designer approves the Synthetic badge. [P] | Catalogue proposals; no new component is used before approval (FND-23). [F: spec 01 FND-23] |
| 12 | REF-05 says every screen of the reference initiative shows Reference run. REF-09 allows live runs on it. FND-07 says live content shows Live and the two are never mixed. [F: spec 10 REF-05, REF-09; spec 01 FND-07] | This is not a conflict in M2, because nothing live exists. [P] The badge goes on the loaded content only. [P] For M3: a live result inside the reference initiative must show Live, so the badge belongs to the content, not the initiative. [P] | Noted for the M3 plan. [P] |
| 13 | A test pins the GET routes to `/api/actor` and `/api/health`. [F: `tests/backend/test_loopback_guard.py` line 229] CORS allows GET only. [F: `backend/app/main.py`] | D10. [F: Nethaji, approval] The pin becomes `/api/actor`, `/api/health`, `/api/initiatives` on purpose. [P] CORS allows GET, PATCH, DELETE and the `Content-Type` header. [P] **Added guard rule:** a request with any method other than GET, HEAD or OPTIONS is refused unless it carries exactly one `Origin` header equal to the configured origin, and a missing `Origin` is refused. [P] The current guard lets a request with no `Origin` through, so a local tool could send DELETE. [F: `loopback_guard.py` check 3] The other four checks stay on every method. [F: Nethaji, approval] | Tests: wrong Origin, missing Origin, two Origins, cross-site fetch, non-loopback client, each refused on PATCH and DELETE; the allowed case passes. [P] |
| 14 | A confirm dialog makes the app root inert, so a plain toast raised while it is open is not announced. [F: `docs/change-requests/2026-11-21-m1-build-record-and-decisions.md`, section 5, `/code-review` finding 1] The delete flow is the first place it matters. [P] | D10. [F: Nethaji, approval] Move the toast region outside the inert root, in its own commit, first on the M2 branch. [F: Nethaji, approval] | Test: a toast raised under an open dialog is announced. [P] |

## 3. Further gaps found while reading (15 to 27)

| # | Gap | Resolution | Label |
|---|---|---|---|
| 15 | HOM-03 shows Initiatives, Deliverables Generated and Open Items as totals. [F: spec 03 HOM-03] H2 says a blank is "Not recorded", not 0. [F: spec 03 H2] A total that skips an unrecorded initiative would understate. | Show the sum of the recorded counts with "from N of M initiatives" when any is unrecorded, and "Not recorded" when none is. Deliverables Generated is therefore "Not recorded" in M2. | [P] |
| 16 | The prototype card shows Capabilities, Open Items and Deliverables, with "None" for blanks, and its List view says "No open items". [F: `03-home-cards.png`; `03-home-list.png`] HOM-06 lists only the open item count, and FND-06 forbids a worded zero. [F: spec 03 HOM-06; spec 01 FND-06] | The spec wins over the prototype, so cards show open items only. [F: `docs/prototype/README.md`: "Where the prototype and a spec disagree, the spec wins"] Whether HOM-06 should add the other two counts is decision E. | [P] |
| 17 | `PhaseBar` requires `badge` (reference or live, never neither), and the mapping from stored state to its status words is undecided. [F: `PhaseBar.tsx`; M1 change request item 6] A placeholder shows no content. | Placeholders use `PageHeader`, a `Badge` when the initiative is the reference, and a `Banner` naming the milestone. `PhaseBar` waits for M4. | [P] |
| 18 | `EvidenceBlock` and `ReviewActions` map chips for Stated, Inferred and the other values. [F: M1 build record, section 2 item 2] They will meet "Not recorded". | A neutral chip reading "Not recorded" for the three fields, a catalogue state, and Designer review. | [P] |
| 19 | Spec 06 stores a missing disposition as `null`. [F: spec 06 section 5.2] `Unit` will store the string "Not recorded" for the three enum fields. [F: D1] | Enum-valued fields on a `Unit` use the string, and free fields use `null`. Spec 06's `null` disposition stays as written. Flagged so M7 does not mix them. | [P] |
| 20 | D1 covers three fields; `verification` has no "Not recorded". [F: Nethaji, approval] Steps, cells, roles, rules and conflicts carry no per-unit verification. [F: v0.8 file] The seed record says the register was verified by its own scripts. [F: seed record "Verification"] | They enter as `proposed`, meaning not verified by this product. Units use the recorded value: 288 `verified` and 48 `vision_spot_check_pending`. M3's `quote_ok` run is what can move them. | [P] |
| 21 | A recorded step's `refs` are 253 three-element lists (source, location, quote), not unit IDs. [F: v0.8 file, computed] The prompt's steps cite `unit_ids`, and DIS-39 says steps cite units. [F: `p03.extract_steps` schema; spec 05 DIS-39] In 3 of the 253 the elements are in a different order. [F: v0.8 file, computed] | Loaded steps keep `refs` verbatim and `unit_ids` is "Not recorded". No link is made by matching text. The first reference supplies the source and location. | [P] |
| 22 | **Resolved by ruling B.** Recorded units carry an L4 list: 286 hold one, 19 hold two, 2 hold three, 29 hold none. [F: v0.8 file, computed] P-06 and `one_parent` allow at most one L4 child. [F: spec 02 lines 102, 147, 175; `p06` schema `l4_id`] Applied to the reference data, that rule would reject 21 units. [F: v0.8 file, computed] | Do not choose an L4 and do not edit the data. [F: Nethaji, rulings] The 21 units carry the flag "multi-L4" in `flags`, and the count 21 is on the load record. [F: Nethaji, rulings] The M3 verifier `one_parent` reads `origin` and skips `reference_import` units; the live pipeline keeps the rule. [F: Nethaji, rulings] M2 builds no verifier, so the exemption is an M3 acceptance test: a live unit with two L4s is rejected, an imported one is accepted and flagged. [P: the verifier library belongs to M3 per spec 09 section 4.1] The loader does not reject a multi-L4 unit. [P] Open item for M5 and spec 02 in section 8. [F: Nethaji, rulings] | See left |
| 23 | All 336 units have an L3, and the record's 307 "placed" equals those with an L4; 29 have none. [F: v0.8 file `cm.units`, `cm.meta.counts`, computed] DIS-17 says steps with no home in the map are "Outside the Map". [F: spec 05 DIS-17] | Noted for M5 and M6 and not interpreted in M2. | [P] |
| 24 | RACI cells have no ID, and M6 edits cells. [F: v0.8 file `rm.rows[].cells[]`; spec 05 DIS-25] Of 111 rows, 93 are step rows covering all 90 steps (six with a sub-row) and 18 are control-path rows (kind `cp`). [F: v0.8 file, computed] | A cell's id is `<row id>.<role id>`, for example `RC-CW-01.R-04`, which `UNIT_ID_PATTERN` allows. It is checked unique at load, and a duplicate fails the load. [F: `paths.py` `UNIT_ID_PATTERN`] | [P] |
| 25 | The Q log has four priorities (Blocking 2, High 5, Medium 11, Low 6); OQ and RQ use High, Medium, Low. [F: v0.8 file, computed] DIS-33 has three chips and `p07.draft_workshop_questions` has priority plus a separate `blocking` flag. [F: spec 05 DIS-33; schema] | Keep the recorded word in `recorded`, set `blocking` true for the two, and set `priority` to "Not recorded" for those two rather than choose High. | [P] |
| 26 | Spec 05 D2 names `p06.map_steps_to_capabilities`; spec 02 and the registry name `p06.map_units_to_capabilities`. [F: spec 05 line 144; spec 02 line 147; `prompts/registry.json`] | Not an M2 item. Listed so the spec is corrected. | [P] |
| 27 | Spec 10 maps duties (56) and authority (20) "under the role" and does not mention the 52 signature lines. [F: spec 10 section 4; v0.8 file `rm.sigs`] They are the trigger for RACI cells of kind `signature_line`. [F: `p08.assign_raci` schema] | Load them as a `signature_line` unit kind so cells can cite them. Spec 10 should list them. | [P] |

## 4. Home values for the reference card, and the Frame phase-state change

### 4.1 The values

| Value on the card | What is shown | How it is obtained | Label |
|---|---|---|---|
| Name | SWIFT PTW | Fixed in the manifest. | [F: spec 03 H6; spec 10 R1] |
| Industry | Manufacturing | Taken from the prototype's own pick list, because "Chemicals" is not in it (D4). The v0.8 file holds no industry. | [F: Nethaji, rulings; prototype `datalist id="inds"`; v0.8 file, computed] Not derived from the data. |
| Badge | Reference run | `reference: true` in the manifest. | [F: spec 10 REF-05] |
| Frame | **Supplied (imported), not confirmed** | Derived: a capability map of 119 nodes is loaded, and no baseline version record is loaded. | [F: v0.8 file; spec 10 section 5.4] derivation [P] |
| Discover | Current | Derived: 336 evidence units are loaded and Discover is not approved. | [F: v0.8 file] derivation [P] |
| Design and Validate, Decide, Deliver | To do | Derived: no fit-gap, requirement or Decide or Deliver content is loaded. | [F: spec 10 section 0, "No fit-gap exists"] |
| Open items | 49 (27 Differences and 22 Not Supplied) | Count of loaded `open_item` units. "Closed" is not defined. | derived from loaded data [F: v0.8 file `cm.flags`, `cm.rns`] |
| Deliverables | Not recorded | There is no deliverable logic until M8. | [F: Nethaji, approval] |
| Updated | The time of the load, worded "Updated just now", "Updated 2 days ago" and so on | `updated_at` is set by the load. The wording ladder is mine because spec 03 gives none and the prototype's strings are typed text, not a rule. | [P] |
| Next | **Confirm the baseline** | The chain of spec 03 line 162 read on the stored state: a map exists, no baseline confirmation is stored, so the first unmet step is "Confirm the baseline". | derived from loaded data [F: spec 03 lines 161 to 162] reading [P] |

### 4.2 The attention rule, applied as written

- The rule is "show an initiative when its next action is one the user decides or starts (Confirm the baseline, Review the findings, Choose a target solution, Review the fit-gap), and name that action" [F: spec 03 line 164].
- The reference card's next action is "Confirm the baseline" [F: section 4.1].
- **That is the first of the four listed clauses, so the card appears in Needs Your Attention, and it names "Confirm the baseline"** [F: spec 03 line 164 applied to section 4.1].
- No clause was changed, no data was adjusted, and the Next chain is untouched [F: Nethaji, rulings].

### 4.3 The Frame phase-state vocabulary: what I propose to change, and only that

- The change adds one stored phase state, `supplied`, shown as **"Supplied (imported), not confirmed"**. It is used when a phase's artefact was imported or supplied and has no confirmation [P].
- The vocabulary becomes done, current, supplied, todo [P]. Today it is done, current, todo [F: spec 03 line 157].
- The state agrees with the Next action, because both say the baseline is not confirmed [F: section 4.1].
- It is not shown as "done", which would say a baseline was confirmed when none is recorded [F: spec 10 section 5.4].
- **Spec lines I propose to change** (the exact lines, working-tree numbers):

| Spec line | What it says now | Proposed change | Label |
|---|---|---|---|
| 03, line 157 (section 5.2, "Phase status") | "Each initiative stores a status per phase: done, current, todo." | Add `supplied`, with its display text "Supplied (imported), not confirmed" and when it is used. | [F: spec 03 line 157] change [P] |
| 03, line 205 (section 6, the index example) | `"phases": ["done", "current", "todo", "todo", "todo"]` | Allow `supplied` as a value of an entry in `phases`; the example may stay. | [F: spec 03 line 205] change [P] |
| 10, line 108 (section 5.4) | "Until you decide, the map shows its status as 'Supplied' with the date from the record and no version number." | **The matching line:** add that the Frame phase state is "Supplied (imported), not confirmed", so the map status and the phase state use one wording. | [F: spec 10 line 108] change [P] |
| 10, line 205 (section 10, decision 2) | "The baseline shows 'Supplied' with the record date until a label is decided." | Same wording as line 108, if Nethaji wants the decision list to match. | [F: spec 10 line 205] change [P] |

- **Spec lines that read the vocabulary and need no text change from me** (listed so nothing is missed):

| Spec line | Why it is listed | Label |
|---|---|---|
| 03, line 48 (HOM-03) | "How many initiatives are currently in" each phase. The reference initiative is in Discover, because Discover is current. | [F: spec 03 line 48] |
| 03, line 51 (HOM-06) | A "five-segment progress indicator". It gains a fourth state value. | [F: spec 03 line 51] |
| 03, line 159 (section 5.2, "Current phase") | The first phase marked current, else the furthest done. A phase that is `supplied` with nothing current gives no current phase. **I do not propose a rule for that case: it cannot arise on the reference card and belongs to spec 04 and spec 05.** | [F: spec 03 line 159] [U: the rule for that case] |
| 03, line 170 (section 5.2, "Sort") | Furthest Along sorts by phase index, which a `supplied` state does not change. | [F: spec 03 line 170] |
| 07, line 50 (OVW-03) | The Pipeline panel "with each phase's state". M8 will show the new state. | [F: spec 07 line 50] |
| 01, line 58 (FND-03) | The phase bar's status chip. Its words (Not Started, In Progress, Approved) have no word for `supplied`. | [F: spec 01 line 58; M1 change request item 6] [U: the PhaseBar word, M4] |

- **Spec lines I do not touch, by your ruling:** 03 line 161 to 162 (the Next chain) and 03 line 164 (the attention rule) [F: Nethaji, rulings].
- **Code consequence** [P]:
  - `ProgressStrip.StepState` gains `supplied` with the screen-reader and tooltip text "Supplied (imported), not confirmed", and `InitiativeCard.PhaseStates` follows.
  - The provisional look is a hollow segment with a **solid** teal border at the height of a done segment, so it differs from done (solid fill), current (taller, solid purple) and todo (hollow, dashed) by fill and border style, not by colour alone.
  - It is marked proposed in the catalogue and is the Designer's to confirm or change (M1 checklist row 2.6 covers the same strip).
- A test pins that the reference card shows Frame as "Supplied (imported), not confirmed", Discover as current, the Next line as "Confirm the baseline", and the card in Needs Your Attention by that clause [P].

## 5. Stored kinds, side by side with the prompt schemas

### 5.1 Rules for every loaded unit

- `origin` is `reference_import` [P: D1]. `id` is the recorded id [P]. `phase` is `discover` [P]. `version` is 1 [P]. `review` is `not_reviewed`, `reviewed_by` and `reviewed_at` are null, and `history` is empty [P].
- `created_by` is `reference_import:v0.8` [P]. Spec 01 section 6 and the M1 change request say an Automated unit carries a prompt reference, and no prompt made these [F: spec 01 section 6; M1 foundation-gaps change request item 2].
- `basis`, `confidence` and `provenance` take the recorded value when the data holds one and "Not recorded" otherwise [P: D1]. `verification` follows gap 20 [P].
- `source_id`, `location` and `excerpt` come from the record's own source, location and quote fields [P]. Where a record holds several evidence entries, the first fills the base fields and all are kept in `evidence` [P].
- **`recorded` holds the whole original entry verbatim**, so nothing is renamed or lost and a golden test can compare it to the file entry by entry [P].
- Units are stored one kind per file at `units/<kind>.json`, and kind names are lowercase slugs [F: `paths.py`].
- A field the data does not hold is "Not recorded" for the enum fields and `null` for free fields [P: gap 19].
- **A unit with more than one recorded L4 carries the flag "multi-L4" in `flags`** [F: Nethaji, rulings]. The 21 are those with two or three [F: v0.8 file, computed].
- **The load record** (in `initiative.json`) holds the load state, the file's hash, size and name, the expected and actual count of each entity, the image count (75), and `multi_l4_units: 21` [P: the count is Nethaji's ruling; the other fields are mine].

### 5.2 Unit kinds

Columns: "Recorded" is [F: v0.8 file]; "Prompt" is [F: that prompt's `schema.json`]; "Difference or proposed" sentences carry their own label.

**K1 `evidence_unit`: 336** (`cm.units`). Prompt `p03.extract_evidence_units`, `units[]`.

| Proposed field | Recorded | Prompt | Difference or proposed |
|---|---|---|---|
| id | `id` (form EU-1A-004-01) | `temp_id` (u-N) | Live ids are specified nowhere. [F: spec 02, spec 05] Recorded ids are kept. [P] |
| source_id | `src` | `source_id` | Through gap 3's table. [P] |
| location, page | `loc`; `pg` (digits as text) | `location` | `pg` has no prompt field and is kept as `page`. [P] |
| excerpt | `q` | `quote` | The names differ. [F: both] The base name is `excerpt`. [F: spec 01 section 6] |
| statement_kind | not filled | `kind` (10 values) | Recorded `ty` has 9 values, and only step, field and definition match by name. [F: v0.8 file; schema] The prompt's `kind` also clashes with the base `kind`. [F: `models.py`] Not filled until a mapping is approved. [P] |
| variant | `va` | `variant` | Recorded codes are ALL, CW, HW, CSE, CW+HW and TOOL, and rows use CS where units use CSE. [F: v0.8 file] |
| mode | `mo` | `mode` | Same values (text, vision). [F: v0.8 file; schema] |
| verification | `vf` | none | 288 become `verified` and 48 `vision_spot_check_pending`. [P: mapping of recorded text to the enum] |
| flags | `fl` (DF ids) | none | Plus "multi-L4" for the 21. [F: Nethaji, rulings] |
| placement | `l3`, `l4` (list), `tc` | p06 `l3_id`, `l3_confidence`, `l3_reason`, `l4_id`, `l4_confidence`, `unplaced_reason` | The recorded `l4` is a list and the prompt's `l4_id` is single. [F: v0.8 file; `p06` schema] Stored as `l4_ids`, unchanged. [P] `tc` is one character with three values plus empty (empty on 29), and its meaning is in no file I read. [F: v0.8 file, computed] [U: meaning] |
| note | `nt` | none | 212 are empty. [F: v0.8 file, computed] |
| legal_reference, subject | not recorded | `legal_reference`, `subject` | "Not recorded". [P] |

**K2 `process_step`: 90** (`reg.cw_steps` 29, `hw_steps` 31, `cs_steps` 30). Prompt `p03.extract_steps`, `steps[]`.

| Proposed field | Recorded | Prompt | Difference or proposed |
|---|---|---|---|
| id | `id` (CW-01, HW-01, CS-01) | `temp_id` (t-N) | Spec 01 section 6 shows STEP-0001. [F: spec 01 section 6] Recorded ids are unique across variants. [F: v0.8 file, computed] |
| label | `label` | `label` | Same. [F: both] |
| excerpt, source_id, location | `quote`; first of `refs` | none | `refs` are triples (gap 21). [F: v0.8 file] |
| unit_ids | not recorded | `unit_ids` | Gap 21. [P] |
| variant | the array the step is in | `variant` | The prompt allows a string or null. [F: schema] |
| lane, stage | `lane`, `stage` (S1 to S6), `role` | `lane`, `stage` | Same names. [F: both] |
| basis, confidence | `basis` (all Stated), `conf` (all High) | `basis`, `confidence` | Same enums. [F: both] |
| provenance | `mode` ("Automated - pending review") | none | Maps to Automated, and review stays not_reviewed. [P] |
| order | `next` (successor ids) | `order_from` (predecessors with the citing unit) | Recorded holds successors and no citing unit. [F: both] Kept verbatim. [P] |
| position | `col`, `view`, `shape`, `unplaced` (on some) | `position` placed or floated | Different vocabularies. [F: both] Kept verbatim. [P] |
| control | not on the step | `is_control`, `control_unit_id` | Control paths are in `records/`. [P] |
| questions | `qs` (Q ids) | `question_hint` (text) | A list of ids against a text hint. [F: both] |
| other | `anchor`, `cond`, `exit`, `fields`, `docs`, `rc`, `note` | `dispute_note` | Not interpreted, and kept in `recorded`. [P] |

**K3 `role`: 24** (`rm.roles`). Prompt `p08.extract_roles`, `roles[]`.

| Proposed field | Recorded | Prompt | Difference or proposed |
|---|---|---|---|
| id, label | `id` (R-01), `name` | `temp_id` (r-N), `name` | |
| tier | `tier` (Core 13, Supporting 11) | `tier` (core, supporting) | The case differs. [F: v0.8 file; schema] Spec 05 DIS-26 says Core or Supporting, so store that form. [F: spec 05 DIS-26] [P] |
| aliases | `aliases` (lists of text) | `aliases` ([{text, unit_id}]) | Recorded has no unit per alias. [F: both] |
| qualification | `qual` ({CW, HW, CS}, each {src, status, text}; 5 have `merged`) | `qualification_unit_ids` | Recorded is per variant and text, and the prompt cites units. [F: both] |
| mapping | `map_re` (text) | none | Kept in `recorded`. [P] |
| other | `note` | `absent_items`, `question_hint`, `variants`, `tier_unit_ids`, `authority_unit_ids`, `responsibilities` | Prompt fields the data does not hold are "Not recorded". [P] |

**K4 `responsibility`: 63** (`rm.resp`: id, role, num, heading, letter (a to o), slide, text, applic, cat). Prompt `p08.extract_roles`, `responsibilities[]` {heading, unit_id}. The recorded item is a lettered statement under a heading with its slide, and the prompt holds only a heading and a unit id. [F: v0.8 file; schema] Proposed: the unit carries `role_id`, `heading`, `letter` (the item letter, not a RACI letter), `slide` and `applicability`. [P]

**K5 `raci_cell`: 234** (`rm.rows[].cells[]`). Prompt `p08.assign_raci`, `rows[].cells[]`.

| Proposed field | Recorded | Prompt | Difference or proposed |
|---|---|---|---|
| id | none | none | `<row id>.<role id>` (gap 24). [P] |
| role_id, letter | `role` (a role id), `letter` | `role` (a string), `letter` | Recorded uses role ids and the prompt uses a role string. [F: both] |
| basis, confidence | `tag` (200 Stated, 34 Inferred), `conf` | `tag`, `confidence` | `tag` against `basis`. [F: both] The base name is `basis`. [F: spec 01 section 6] |
| evidence | `ev` ([{doc, key, loc, quote}], at least one per cell) | `trigger_kind`, `trigger_unit_id`, `verb` | Recorded cites a source, location and quote and a `key`. The prompt cites a unit and a trigger kind. [F: both] |
| note, row | `note` | `row_note` is on the row | Kept in `recorded`. [P] |

**K6 `raci_row`** is not a unit; it is `records/raci_rows.json`: 111 (`rm.rows`: id, pt, step, kind (step 93, cp 18), stage, label, sub (6), anchor, lane, map_role, qs, flags (no-A 49, no-role 7, joint-A 3), trigger (18)). Prompt `rows[]` {step_id, cells, row_note, question_hint}. Recorded rows are per permit type and carry review flags; prompt rows have neither. [F: v0.8 file; schema] The product computes the flags (DIS-22), so the recorded flags are only a cross-check. [F: spec 05 DIS-22] [P]

**K7 `rule`: 23** (`rm.rules`). Prompt `p08.extract_rules`, `rules[]`.

| Proposed field | Recorded | Prompt | Difference or proposed |
|---|---|---|---|
| id, label, excerpt | `id` (SD-01, PC-01 and so on), `text` | `temp_id` (br-N), `statement` | |
| rule_type | `type` (8, 3, 3, 4, 5) | `type` (free string) | Recorded has 5 of the 15 types in DIS-27. [F: v0.8 file; spec 05 DIS-27] |
| actors | `roles` | `actors` | |
| variants | `pts` | `variant` (one string) | A list against one string. [F: both] |
| must_have | `must` (all 23 are "Y") | `must_have` {value, criteria, trigger_words, reason} | Recorded holds the flag only, so value "Yes" is proposed and criteria and trigger words are "Not recorded". [P] Must-Have stays proposed. [F: spec 05 DIS-43] |
| verify_externally | `verify` (5) | `verify_externally`, `legal_reference` | The recorded 5 equal the five legal or audit rules. [F: v0.8 file `rm.rules`, computed] |
| evidence | `ev` ([{doc, loc, quote, table, where}]) | `unit_ids` | Quote and location against units. [F: both] |
| other | `rc`, `q`, `note`, `gap`, `overlay` | `condition`, `other_reason`, `split_group`, `question_hint` | Not interpreted. [P] |

**K8 `role_conflict`: 15** (`rm.anom`: id (A-01 to A-15), topic, pts, roles, q, stmts, overlay, interp, rq). No prompt produces this shape. Role conflicts are found by `p07.derive_open_items`, and that prompt returns only `not_supplied` and `differences`. [F: spec 02 section 4.2; `p07.derive_open_items` schema] Spec 05 DIS-42 says Role Conflict items are computed by code. [F: spec 05 DIS-42] Proposed: kept as recorded, with `interp` as the proposed interpretation (Inferred). [P: spec 05 DIS-29]

**K9 `open_item`: 49** (`cm.flags` 27, `cm.rns` 22). Prompt `p07.derive_open_items`.

| Type | Recorded | Prompt | Difference or proposed |
|---|---|---|---|
| Difference (27) | `cm.flags`: id (DF-01 to DF-27), cls, l3, diff, what, impact, sev (High 13, Medium 10, Low 4), reading, status ("Candidate" 27), oq, eu, euA, euB, bs, ba | `differences[]`: topic, unit_a, unit_b, what_differs, current_per_precedence, precedence_note, severity_proposal, severity_criteria, interpretation, existing_item_id | Recorded has unit lists and a class `cls` (DD1 to DD9), and the prompt has exactly two units and no class. [F: both] Recorded has `impact` and `l3`, and the prompt does not. [F: both] |
| Not Supplied (22) | `cm.rns`: id, item, eu, disp | `not_supplied[]`: name_as_referred, unit_ids, disposition_proposal, why, existing_item_id | Recorded `disp` has 4 values (Needed 8, Decide 11, Needed if CSE in scope 2, Low 1) and the prompt has 2. [F: v0.8 file; schema] Recorded has no `why`. [F: v0.8 file] |

Proposed one shape: `open_type` (Difference or Not Supplied), `severity` or `disposition` as recorded, `unit_ids` (every cited unit, as a list), and `status` as recorded or "Not recorded". [P] The prompt's two-unit limit for a difference is a prompt matter for Nethaji. [P]

**K10 `clarification`: 55** (`reg.questions` 24 as namespace Q, `cm.oq` 21 as OQ, `rm.rq` 10 as RQ). Prompt `p07.draft_workshop_questions`, `questions[]`.

| Recorded | Prompt | Difference or proposed |
|---|---|---|
| Q: id, priority, category, ptype, question, source, says, rationale, helps, interpretation, links, raised, session, answer, answer_source, minutes, regen, status (all "Open"), pts. [F: v0.8 file] | `question`, `why_it_matters`, `how_answer_helps`, `proposed_interpretation`, `priority_proposal`, `blocking`, `open_item_ids`, `unit_ids`, `batch_group`, `coverage`, `duplicate_of` [F: schema] | Recorded has answer and session fields the prompt does not, and the prompt has `open_item_ids` and `batch_group` the data does not. [F: both] |
| OQ: id, pri, topic, reading, q, flags, bs, ba. [F: v0.8 file] | as above | `flags` link to differences, and `ba` lists BASF answer numbers. [F: v0.8 file] |
| RQ: id, prio, cat, pts, roles, q, src, says, interp. [F: v0.8 file] | as above | `roles` link to roles. [F: v0.8 file] |

Proposed: one record with `namespace` (Q, OQ, RQ), the id as recorded, `question`, `priority` (gap 25), `blocking`, `status` as recorded and links as recorded. [P: spec 01 section 6 and DIS-35] BASF answers (`cm.ans` 17, `cm.unm` 10) go to `records/answers.json` and each answer lists the questions it addresses. [P: spec 10 section 4]

**K11 `signature_line`: 52** (gap 27; `rm.sigs`: id, pt, section, role (some null), line, doc, loc, row). Prompt `p08.extract_roles`, `signature_lines[]` {unit_id, role_name, basis, note}. Recorded has a role id, a text line and its row, and no basis. [F: v0.8 file; schema]

**Also units, optional (gap 27): `duty` (56) and `authority` (20)**, loaded under their role as the spec says. [F: spec 10 section 4] Duties: id, roles, ptypes, doc, loc, quote, section. Authority: role, pts, kind, doc, loc, quote, with no id. [F: v0.8 file] No prompt returns them separately: `p08.extract_roles` carries `authority_unit_ids` and `qualification_unit_ids`. [F: schema] Proposed authority id: `<role id>.AUTH-<n>` in file order. [P]

### 5.3 Records, verbatim under `records/` (not units)

| File | Count | Recorded [F: v0.8 file] | Prompt [F: schema] | Difference or proposed |
|---|---|---|---|---|
| `capability_nodes.json` | 119 (1 L0, 1 L1, 7 L2, 24 L3, 86 L4) | `cm.nodes`: id (C0, C1, C1.1), lv (0 to 4), name, p (parent), ch (children), agg, dir | `p04.generate_capability_map` `nodes[]`: id (1, 1.1), level (1 to 4), name, parent_id, why. Spec 04 section 5.2: id, level, name, parent, why, status, basis, provenance, version | **Parent is spelled `p`, `parent` and `parent_id`, and level `lv` and `level`.** [F: all three] Ids are C-prefixed (BASF) against 1.2.3 (generated). [F: v0.8 file; schema; spec 04 line 184] The data has an L0 wrapper and the prompt starts at L1 with a null parent. [F: both] The data has no `why`. [F: v0.8 file] Proposed one shape: `id`, `level`, `name`, `parent_id`, `why`, `status`, `basis`, `provenance`, `version`. [P] M2 stores `recorded` verbatim and the L0 as the initiative's top label, and M4 reads the mapping. [P: spec 10 section 4] FRM-08 says an imported node is basis Stated and provenance Manual, and spec 10 says "as recorded, else Not recorded". [F: spec 04 line 61; spec 10 REF-04] Which applies to the reference map is decision C. |
| `sources.json` | 8 (and `rm.sources` 6) | `reg.sources`: id, file, desc, issue, pages, status, use | none (P-01 is deterministic) | Gap 3. [P] |
| `page_coverage.json` | 103 | `reg.coverage_1a`: rows of 3 text cells | none | Not interpreted. [P] |
| `stages.json`, `lanes.json` | 6; 6, 7, 7 | `reg.stages`: id (S1 to S6), n, name, anchor, refs, label, oneliner, anchors; `reg.lanes`, `hw_lanes`, `cs_lanes`: id, name, refs, hcl | `p03.propose_stages_and_lanes`: stages {temp_id, name, name_origin, basis, confidence, why, unit_ids}; lanes {temp_id, name, name_as_in_source, unit_ids} | Recorded `label` is the HCLTech label and `hcl` flags lanes, where the prompt has `name_origin`. [F: both] Lane ids repeat across variants, so the file keeps a `variant` per lane. [F: v0.8 file; P] |
| `handovers.json`, `crossovers.json`, `connections.json`, `control_paths.json` | 14, 15, 14; 8, 7, 6; 16, 13, 11; 6, 6, 6 | handovers: id, from, to, at, what, refs, qs; crossovers: id, name, steps, refs; connections: id, name, steps, refs; control paths: id, name, trigger, ordered, steps, lines, limits, limits_ref, refs, qs | none | Per variant, with `variant` kept. [P] |
| `answers.json` | 17 + 10 | `cm.ans`: no, topic, q, a, type, nodes, fx, note; `cm.unm`: no, why | none | BASF's answers. [F: v0.8 file] |
| `raci_rows.json` | 111 | K6 | `p08.assign_raci` `rows[]` | K6. |
| `other_permit_types.json` | 6 | `rm.other`: name, ev, says | none | |
| `role_question_links.json` | 16 + 6 | `rm.qx`: id, prio, question, relevance; `rm.rqmap`: rq, rel, oq, ext | none | |

### 5.4 In the data and not stored in M2

- Spec 10 section 4 maps none of these, and its open items ask whether they get a screen [F: spec 10 section 4 and section 9].
- They are read only where the load check needs them and are not stored [P].
- **Registry blocks:** `reg.l0_cards` 32, `rc_audit` 15, `crosswalk` 18, `summary_cards` 29, `summary_glossary` 6, `*_form_coverage` 19, 21 and 17, `*_dependencies` 17, 17 and 23, `*_deltas` 11 and 13 [F: v0.8 file].
- **Capability blocks:** `cm.so` 4, `neigh` 7, `checks` 14, `items` 119, `links` 119, `mx`, `qmap` 15 [F: v0.8 file].
- **Roles blocks:** `rm.ov` 5, `recon_map` 49, `presence`, `summary` 24, `heads` 9, `img_slides` 8, `short`, `stages`, `step_counts`, `cp_counts`, `caprole` 13, `rules_applied` 8, `checks` 25, `counts` [F: v0.8 file].
- `cm.items` and `cm.links` are used only as the cross-check spec 10 names for Map vs Evidence [F: spec 10 section 4].

## 6. What changes in the plan

1. **Order of work** [P]:
   - (a) Cut `m2-home-reference-data` from `c0416d9`.
   - (b) Gap 14 as its own commit.
   - (c) Approval of this change request.
   - (d) The `Unit` change (D1, gap 1) with its tests and the M1 fixture updates.
   - (e) The loader.
   - (f) The service, the API and the guard change.
   - (g) Home.
   - (h) The placeholders, the shell context and the Synthetic script.
   - (i) Merge the Designer's later M1 fixes into the branch.
   - (j) Review.
2. **Routes.** The rail already links `/initiatives/:id/overview`, `/frame`, `/discover`, `/design`, `/decide`, `/deliver` and `/deliverables`, and the placeholders cover those seven [F: `Rail.tsx` `initiativeItems`]. The route of the New Initiative form is not in spec 04 as far as I read FRM-01 to FRM-21 [U]. Proposed: `/initiatives/new` for creation, and an initiative with no generated map opens `/initiatives/:id/frame` [P].
3. **Shell.** `AppShell` already takes an `initiative`, and the breadcrumb and rail already show it, while `ShellRoute` passes none [F: `AppShell.tsx` header comment; `ShellRoute.tsx`]. M2 makes `ShellRoute` resolve the open initiative from the path and read it from one provider shared with Home. No new GET route is needed for that [P].
4. **`Menu` needs no change.** A disabled item stays in the arrow-key order, shows its reason as text and announces as unavailable, which is HOM-12 and HOM-14 [F: `Menu.tsx`; spec 03 HOM-12, HOM-14].
5. **`ConfirmDialog` needs no change.** Its text "This removes ... This cannot be undone." and the name in its title are HOM-11 [F: `ConfirmDialog.tsx`; spec 03 HOM-11].
6. **`InitiativeCard`** gains the `synthetic` badge value and the `supplied` phase state, both provisional (gap 11), and keeps open items only (gap 16) [P]. The prototype says "Phase 3 of 5, Design and Validate" and the card says "Phase: ...", which I list for the Designer [F: `03-home-cards.png`; `InitiativeCard.tsx`].
7. **Repository.** `paths.py` gains `records/`, `uploads/` and `staging/` with the same safety checks. The interface gains `delete_initiative` and a read and write of a records file. The loader creates through `JsonFileRepository(staging, new_id=...)`, which already takes an id factory [F: `json_store.py` constructor]. A random id equal to the fixed id is ignored as negligible, about 1 in 4.3 billion [P].
8. **Guard and CORS** follow gap 13, and the pin test is updated on purpose [P].
9. **The dev script** is `scripts/dev/seed_synthetic_initiatives.py` [P].
   - It refuses when the resolved target is `data/` or inside it, or the configured `DATA_DIR`. It writes `synthetic: true`, never sets `reference`, and treats both true as invalid [P].
   - **Exactly two of its behaviours are tested inside the gate** [F: Nethaji, rulings]:
     - Test 1: the target check refuses `data/`, a path inside it, and the configured data folder, and accepts a separate folder [P].
     - Test 2: for every initiative the script writes into a temporary folder, the Home entry carries the Synthetic badge and never Reference run [P].
   - Nothing else about the script is run by `check.ps1` [F: Nethaji, rulings]. It sits outside `backend/` and `frontend/`, so neither build includes it [P].
10. **`check.ps1`** has one `pytest -q` step today [F: `scripts/check.ps1` line 21]. Goldens get the marker `golden`, and a step runs `pytest -m golden -rs` and prints "Golden tests: N ran, M skipped" [P]. `GOLDEN_REQUIRED=1` turns a skip into a failure, and the sign-off run uses it [P]. The sign-off run is recorded in the M2 build record [F: Nethaji, approval: D11].
11. **Tests that read the real file** carry the `golden` marker and skip with a stated reason if `engagements/basf-ptw/` is absent. Tests of logic use a synthetic file with the same block names [F: `.claude/rules/data-and-security.md`; spec 09 section 4.1].
12. **Home totals** follow gap 15, and "Where They Are" shows five counts until the Designer approves a bar (gap 11) [P].
13. **Stories recorded Partial** (D6): H1 scenario 2, H4, R1 scenario 3 and H5, plus the Reference run badge on "every screen" in H6, which covers only the screens that exist [F: Nethaji, approval] [P: the H6 clause].
14. **The loader does not reject a multi-L4 unit**, and a test pins that the load record shows `multi_l4_units: 21` [F: Nethaji, rulings] [P: the test].
15. **Nothing changes in `prompts/`.** I read the schemas and propose; I wrote and changed no prompt [F: CLAUDE.md non-negotiable 5a; this session].

## 7. Decisions

### 7.1 Settled by your rulings (no action)

| Ruling | Outcome | Label |
|---|---|---|
| Industry | "Manufacturing", spelled as in the prototype list. | [F: Nethaji, rulings; prototype `datalist id="inds"`] |
| B | The 21 are flagged "multi-L4", the count is on the load record, imported units are exempt through `origin`, and the live rule stays. | [F: Nethaji, rulings] |
| D | The Frame phase state becomes "Supplied (imported), not confirmed"; the rule and chain are unchanged. | [F: Nethaji, rulings] |
| H | Two script tests stay inside the gate. | [F: Nethaji, rulings] |

### 7.2 Needing your approval, with defaults

| # | Decision | Default | Label |
|---|---|---|---|
| A | Section 5: approve or reject each kind and field, in particular the `recorded` copy, the `origin` field, `statement_kind` left unfilled, `l4_ids` as a list, the step citation handling and the cell id form. | As proposed. | [P] |
| C | Reference map nodes: use FRM-08's values (basis Stated, provenance Manual), or "Not recorded"? | FRM-08's values. | [P] |
| E | Should HOM-06 add Capabilities and Deliverables counts to the card (gap 16)? | No. | [P] |
| F | Load signature lines, duties and authority (gap 27). | Yes. | [P] |
| G | The guard refuses a state-changing request with no Origin (gap 13). | Yes. | [P] |
| I | The fixed initiative id. | `ini-00000001`. | [P] |
| J | The industry text. | "Manufacturing", fixed by the prototype's spelling. | [F: prototype `datalist id="inds"`] |
| K | New. The provisional look of the `supplied` strip state (section 4.3) and of the `synthetic` badge, to be confirmed by the Designer. | Hollow segment with a solid teal border; amber like Illustrative. | [P] |
| L | New. Cut M2 from `c0416d9` and merge later M1 fixes into it, because M1 is unsigned (section 0). | Yes. | [P] |

## 8. Open items

| Item | Owner | Label |
|---|---|---|
| **Should one statement be allowed more than one capability?** For M5 and spec 02. Lines: spec 02 line 102 (P-06 "one L3 per unit"), line 147 (`p06` "at most one level 4 child"), line 175 (`one_parent`); spec 05 line 229 (coverage counts units placed on a capability, so a unit with two L4s would count under both) and line 90 (DIS-31, "the count of evidence units behind it"). The reference data has 21 such units. | Nethaji | [F: spec 02, spec 05 lines; v0.8 file] |
| Baseline label for the map (spec 10 section 5.4). Until then the map shows "Supplied", dated 20 Nov 2026. | Nethaji | [F: `cm.meta.date`, v0.8 file; spec 10 line 108] |
| **Spec 10 corrections:** REF-08 and section 0, 71 to 75 images; section 4, the signature lines (52) and the unmapped blocks in 5.4; section 5.5, the empty and error states. | Nethaji | [F: spec 10] |
| Spec 05 line 144, `p06.map_steps_to_capabilities`, against `p06.map_units_to_capabilities`. | Nethaji | [F: spec 05 line 144; spec 02 line 147] |
| Whether summary cards, RC audit comments and the crosswalk get a screen. | Nethaji | [F: spec 10 section 9] |
| What `tc` on a unit means. | Nethaji, Vijay | [U] |
| M1 Designer and PM sign-off, and the 3b approvals. | Designer, Nethaji | [F: M1 checklist lines 63 to 69, 91, 92] |
| Catalogue entries for the skeleton card, the unreadable card, the "Where They Are" bar, the Synthetic badge and the `supplied` strip state. | Designer | [P] |
| The rule for "current phase" when a phase is `supplied` and none is current. | Nethaji, in spec 04 and 05 | [U] |
| A recorded run where the goldens ran, not skipped. | Engineer, at sign-off | [F: Nethaji, approval: D11] |

## Sources used, what is missing, assumptions, open items

**Sources used** [F: this session]. CLAUDE.md and its rules; the README order; specs 00 to 10; the M1 change requests; the seed record; the M1 checklist; both Designer commits; the code files in section 0; the v0.8 file (structure and counts only); the prototype's pick list and screenshots; the prompt output schemas; Nethaji's approval and rulings of 21 Nov.
**Missing.** The meaning of `tc`; BASF's Must-Have definition [F: spec 06 section 0]; spec 04's route for the New Initiative form [U]; any M1 sign-off; a run of the goldens as a gate step.
**Assumptions** [P]. The M1 `Unit` model may gain a required field. The loader may add a lock file under `data/staging/`. The fixed id is `ini-00000001`.
**Open items.** Sections 7.2 and 8.
