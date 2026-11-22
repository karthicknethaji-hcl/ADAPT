# M8 autopilot decision log

**Run:** M8 autopilot, 22 Nov 2026. Mandate: the autopilot brief pasted in chat (delegated by Nethaji). Labels: [F] fact from a named file | [P] proposal, provisional | [U] unknown.
Each entry: decision, rationale, rejected, what reverses it, affected files.

## Run record
- Master tip at start: `a3552e0` [F: `git rev-parse master`]. `m6-discover-fixes` tip: `a3552e0`, the same commit; merge base `a3552e0`; commits ahead of master: 0 [F: git].
- The main checkout is on `m6-discover-fixes` with 19 modified and 2 untracked files, uncommitted [F: `git status`]. Another session is working there; it was only read.
- Branch `m8-deliverables` is in the worktree `../Blueprint Studio M8` (junctions to the main `.venv`, `engagements/` and `frontend/node_modules`; nothing copied).
- BASF data clearance: stated by Nethaji in chat; the reference is not in the project files [U: source].

## m6-discover-fixes completeness (start of run)
1. Uncommitted or recent changes: **fails** (19 modified, 2 untracked files; the branch has no commits ahead of master).
2. Full gate at its tip in a scratch worktree: not run, nothing committed to test; the tip equals master.
3. Its own record of being finished: none found (no new docs on the branch) [U].
4. Trial merge: nothing to merge (0 commits ahead). Files the uncommitted work touches that M8 also needs: `frontend/src/ui/DataTable/*`, `ui/FilterBar/*`, `ui/index.ts`, `ui/tokens/*`, `RaciMatrix.module.css`, Discover findings tabs.
**Result:** not complete, not merged. M8 avoids editing `DataTable`, `FilterBar` and tokens (see D-06).

## Decisions
| # | Decision | Rationale | Rejected | Reversed by | Files |
|---|---|---|---|---|---|
| D-01 [F] | Home fix: Discover reads as done when the Process Map baseline is frozen (`approve.is_frozen`). A failing test was committed first (`29b424e`), the fix after (`f8bbb20`). | Test failed with `current` instead of `done`; `findings_approved` was never set. Same test as the Discover phase chip uses. | `is_approved` (any version): a reopened draft would still read done | Using `is_approved` | `app/services/initiatives.py`, `tests/backend/test_home_discover_approved.py` |
| D-02 [F] | `INDEX_VERSION` 5 to 6 with the fix. Effect: the Home index (a cache) is rebuilt once; no stored initiative data changes. | Cached entries hold the old phases | Leaving the cache | n/a | `initiatives.py` |
| D-03 [P] | Design uses "any confirmed version" for `fit_gap_reviewed`, Discover uses "frozen". Left as is. | Out of M8 scope; a reopened Design draft still reads done | Changing it | A Designer ruling | `initiatives.py` |
| D-04 [P] | Output type label comes from spec 00 section 3 output labels and spec 02 table 4.1: map Gen AI (generated) or Deterministic (imported, reference); As-Is Sources Deterministic; steps, process map, map vs evidence, roles Augmented LLM workflow; open items and workshop questions Gen AI; target profile Gen AI when chosen from a suggestion, otherwise Deterministic; fit-gap and requirements Augmented LLM workflow when the run was live, Deterministic when made without a target document; Business Case and Roadmap "Not recorded" (no pipeline). Shown as a new column "Output type". | Brief section 2; the spec labels are [P] in spec 00 | Folding it into the Kind chip | Nethaji editing the table | `deliverables/catalog.py` |
| D-05 [P] | Layer: every M8 file and cover reads "Internal working draft, not a client deliverable". | The specs do not define client-safe vs Method (spec 00 decision D3 open) | Marking any file client-safe | A layer decision | builders |
| D-06 [P] | Table with group rows is a new library part `GroupedTable`, not an edit of `DataTable`. | Another session has uncommitted edits to `DataTable`; avoids a conflict, keeps real table semantics | Editing `DataTable` | Merging the two later | `ui/GroupedTable` |
| D-07 [P] | Workshop Questions status: "Not recorded" when questions exist; "Not Created Yet" otherwise. | "Draft" has no recorded state behind it (brief section 2) | "Draft" | A recorded question state | `rows.py` |
| D-08 [P] | File name `<initiative>_<deliverable>_v<label>.<ext>`, sanitised, no date; Frame M4 names unchanged. | No per-artefact date is recorded | A download-day date breaks DLV-09 | A recorded date | `names.py` |
| D-09 [P] | Requirements without a recorded disposition go to a fourth Deliver bucket "No disposition recorded". Standard Fit goes to Now; Configurable and Local Process Change to Next; Unsupported and Not Evidenced to Later. The page says the mapping is proposed. | RDM-02 is a proposal in spec 07 ("P: mapping") | Defaulting unplaced items to Later | A rule decision | `previews.py` |
| D-10 [P] | Disabled Download shows a short reason in the Contents cell, and an accessible description. | M8-V1 as reversed in the brief | Reason only for screen readers | n/a | Deliverables screen |

### Visual rulings (the plan v1 D1 to D6, renamed)
- **M8-V1** disabled Download: visible short reason in the Contents cell plus the accessible description (reversed from the v1 recommendation by the brief).
- **M8-V2** empty Needs Your Decision: the same box reading "Nothing needs you right now", not clickable. Accepted.
- **M8-V3** Banner gets an `upcoming` variant matching the prototype's purple banner, with a catalogue entry. Accepted.
- **M8-V4** pipeline cards stay enabled; each phase page says what it needs. Accepted.
- **M8-V5** the fifth pipeline card full width: reproduced only if free; equal cards are acceptable.
- **M8-V6** Recent Activity shows the latest five with a time. Accepted.
