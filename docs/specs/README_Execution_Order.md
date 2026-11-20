# Blueprint Studio: Spec Pack, Read and Build Order

**Date:** 20 Nov 2026 | **Status:** All specs are first drafts and not approved unless a spec says its decisions were accepted.

**Labels used in every file:** [F] fact from a named source | [P] proposal, not agreed | [U] unknown.

## The rule
**The file number is an ID, not the order of work.** Specs refer to each other by number, so the numbers stay fixed. The order to read and build in is the one below. If a spec's number and this table disagree about order, this table wins.

## Order to read (for the planning session)
1. `00_Blueprint_Studio_Solution_Document_v0.5.md`: what we are building, scope, decisions made.
2. `09_Traceability_and_Build_Plan.md`: contradictions, decisions waiting, build plan.
3. `01_Foundation_Spec.md`: rules every screen follows.
4. Then the specs for each milestone, in the order in the next table.

## Order to build

| Step | Milestone | Specs to use | What is built | Depends on |
|---|---|---|---|---|
| 1 | M0 Bootstrap | 00, 02 (smoke test only) | Repo, environment file, authenticated API test, style check | none |
| 2 | M1 Foundation | **01**, **08** | Tokens, component library, shell, JSON store, actor `local`, disabled account items | M0 |
| 3 | M2 Home and reference data | **03**, **10** | Home screen; loader for the SWIFT PTW reference initiative | M1 |
| 4 | M3 AI service | **02** | Gateway, verifiers, run records, progress, failure handling, call log, prompt loader | M1 |
| 5 | M4 Frame | **04** | New Initiative, import, generation, map review, baseline | M2, M3 |
| 6 | M5 Discover, part 1 | **05** (DIS-01 to 19) | Evidence upload, readiness, analysis, Process Map | M4 |
| 7 | M6 Discover, part 2 | **05** (DIS-20 to 37) | Roles and RACI, Map vs Evidence, Gaps and Questions, Solution Options, rules to requirements | M5 |
| 8 | M7 Design and validate | **06** | Target, target documents, fit-gap, requirements, gate | M6 |
| 9 | M8 Overview, Deliverables, stubs | **07** | Overview, deliverables list, real downloads, Decide and Deliver stubs | M2, and the artefacts from M4 to M7 |
| 10 | M9 Hardening | all, and 09 | Scale test, accessibility, rehearsal of live and fallback paths | all |

Notes:
- M2 comes before M3 so the fallback initiative exists early.
- 08 is a skeleton: only the visible-but-disabled account items and the `local` actor are built.
- 09 is not built; it is the plan and the traceability.
- The Monday cut line (which milestones come first by demo value) is in 09, section 4.2. It is a ranking, not an estimate.

## Files

| ID | File | Covers |
|---|---|---|
| 00 | `00_Blueprint_Studio_Solution_Document_v0.5.md` | Problem, scope, decisions, architecture, demo plan |
| 01 | `01_Foundation_Spec.md` | Shell, tokens, component inventory, unit model, states |
| 02 | `02_AI_Service_Spec.md` | Gateway, 17 prompts, verifiers, runs, failure handling |
| 03 | `03_Home_Spec.md` | Home and initiatives |
| 04 | `04_Frame_Spec.md` | Capability map: generate, import, baseline |
| 05 | `05_Discover_Spec.md` | Evidence, process map, Roles and RACI, coverage, gaps, options |
| 06 | `06_Design_and_Validate_Spec.md` | Target, fit-gap, requirements |
| 07 | `07_Overview_Deliverables_Decide_Deliver_Spec.md` | Overview, deliverables, downloads, stubs |
| 08 | `08_User_Management_Skeleton_Spec.md` | Not implemented; skeleton only |
| 09 | `09_Traceability_and_Build_Plan.md` | Register, issues, build plan, Claude Code rules |
| 10 | `10_Reference_Data_Spec.md` | SWIFT PTW reference initiative from the v0.8 file |

## Handling
BASF material is confidential. The specs use IDs and counts, not BASF text. The reference data file and the BASF source files stay in the gitignored `engagements/` and `data/` folders and are not part of this pack.
