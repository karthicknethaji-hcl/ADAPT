# M8 build plan v2: Overview, Deliverables, Decide and Deliver, downloads

**Status:** Approved by delegation (autopilot). Not approved by Nethaji in person. Written 22 Nov 2026 from the plan v1 given in chat, the delegated rulings in the autopilot brief, and the files named below.
**Labels:** [F] fact from a named file | [P] proposal | [U] unknown. Decisions are in `2026-11-22-m8-autopilot-decision-log.md` (M8-V1 to M8-V6 are the visual rulings; the log's D-numbers are new and do not reuse the repository's D1 to D8).

## 1. Sources [F]
CLAUDE.md and `.claude/rules/*`; `docs/specs/07`, `09`, `01` (FND-06, 07, 08, 22, 23), `03` (HOM-03, 06, 09), `00` section 3 (output labels), `02` section 4.1 (pipeline table); prototype screenshots `07-*.png` and the prototype source (Overview, Deliverables, Decide, Deliver, `delivItems`); M4 to M7 comparison and decision files; backend `app/services/{initiatives,progress}.py`, `frame/{service,workbook,pdf}.py`, `discover/*`, `design/*`; frontend `src/ui`, `screens/*`.

**Missing [U]:** a per-artefact timestamp; a merged change log; the clearance reference for BASF data use (stated in chat only); PowerPoint, PNG and PDF libraries beyond the M4 reportlab; the client-safe vs Method layer is not defined in the specs (treated as internal working draft).

## 2. Staging
| Part | Scope | Demoable when done |
|---|---|---|
| M8a | Home fix (done first, own commits); `backend/deliverables` read side; Overview, Deliverables list, Decide, Deliver; new library parts with catalogue entries | The four screens open for the reference initiative and a live one; counts, statuses and badges are real; Download is disabled with a visible reason |
| M8b | Excel and CSV builders, the Capability Map PDF (M4 builder), Download All, Download menus in the Discover and Design phase headers | Real files download from the list and from the phase headers; Download All gives one zip with a manifest |
| M8c | Word via python-docx (only if clean), cleanup, comparison file, review | Word downloads for Workshop Questions, Requirements, Target Solution Profile |

Each part ends with the full gate green and a tag `m8a-done`, `m8b-done`, `m8c-done`.

## 3. Backend (new package `backend/deliverables/`) [P]
- `catalog.py`: the 14 definitions (key, phase, name, kind, description, open target, output type, formats).
- `facts.py`: cheap store reads shared by Home and Deliverables (one derivation). `rows.py`: status, contents, ready, reason, stale per row. `overview.py`, `decisions.py`, `activity.py` (merges Frame `MapChange`, unit histories, Design target changes, version records), `previews.py` (Decide, Deliver).
- `datasets.py` (typed datasets, unit columns), `names.py`, `xlsx.py`, `csv_out.py`, `archive.py`, later `docx_out.py`.
- Routes `app/routes/deliverables.py`: overview, list, download, download-all, decide, deliver. `HomeEntry.deliverables` is the count of ready rows; `INDEX_VERSION` rises once (6 for the Home fix, 7 for the count).
- No stored state, no model call, no prompt change.

## 4. Frontend [P]
New screens `Overview`, `Deliverables`, `Decide`, `Deliver` replace the pending pages. New library parts, each with a catalogue entry in every state: `NextActionCard`, `PipelineStep`, `ActivityList`, `TemplateList`, `RoadmapColumn`, `GroupedTable` (DataTable semantics with phase group rows, a separate part so DataTable is not edited while another branch changes it), Banner variant `upcoming`.

## 5. Tests by story [P]
O1, L1, L2, L3, H as listed in the brief; axe on every new screen; catalogue tests per state; language-guard test; golden counts cited to `docs/specs/10_Reference_Data_Spec.md` (118 nodes, 336 units, 90 steps, 24 roles, 111 RACI rows, 23 rules).

## 6. Contradictions and gaps still open
1. Spec 07 5.4 file name has a date; the brief removes it (no recorded per-artefact date).
2. DLV-05 asks for a reason on a disabled Download; the prototype draws none. Ruled M8-V1: visible reason.
3. Spec 07 5.6 "Stale" has two rules today (Discover, Design); elsewhere "Not evaluated".
4. RDM-02 mapping is marked [P] in the spec; see the log for the fourth bucket.
5. Workshop Questions has no recorded state other than existence.
6. `design.fit_gap_reviewed` uses "any confirmed version" while Discover uses "frozen": left as is, logged.

## 7. Assumptions and open items
See the decision log; every [P] item is listed there and in the final report.
