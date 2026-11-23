# Change request: acceptance evidence report (24 Nov 2026)

**Status:** built on Nethaji's instruction in chat ("yes go ahead to build and run and generate the report", 24 Nov 2026), after the plan was put to him in chat. No spec is edited. **Requirement IDs:** FND-06, AIS-11 to AIS-13, DIS-04, DSV-23, REF-01 (the report reads what these store; it adds no behaviour to the product).

## What was asked

A table in the style of a BASF acceptance table: six criteria (Source coverage, Sample accuracy, Requirement precision, Fit-gap quality, Traceability, Transparency), each with a BASF target, a Result and a Status, made for the code we generated, and backed by the logs, evals and tests that already exist.

## What was built

`scripts/eval/acceptance_report.py`. Report only, outside the gate and both builds, standard library only. It reads stored files (initiative records and units, run records, the call log, the prompts' test files, the spec and test files). It makes **no model call**, changes no stored file, and writes counts, IDs, page keys and file names only, never document text.

## Sources used [F]

- The six criteria and the six targets: the table Nethaji pasted in chat on 24 Nov 2026. The targets are copied from it and nowhere else. No spec or file in the repository states them.
- Stored shapes: `data/initiatives/<id>/records` and `units`, `runs/*/run.json`, `data/logs/llm_calls.jsonl`.
- Existing evidence: `docs/checks/M5-synthetic-evaluation.md`, `M9-requirements-coverage.md`, `M9-rehearsal-record.md`, `M9-scale-check.md`, `scripts/eval/trace_ledger.py`, `prompts/<id>/v<N>/tests/cases.json` and `planted_faults.json`, `tests/backend/test_verifiers_*.py`.

## Assumptions to confirm (each changes a figure if it is wrong) [P]

| # | Assumption | Used for |
|---|---|---|
| A1 | A page is "covered or listed" when it has at least one stored unit, or the record gives a reason for no unit (page unreadable, or a call reason). | Source coverage |
| A2 | "Safety-critical" means a rule unit whose stored Must-Have criteria include `safety_critical`. | Sample accuracy |
| A3 | "Must-Haves to tests" is read as spec requirements named by at least one test file (the coverage report's own measure). The product has no test record to link a Must-Have to. The other reading, Must-Have rules and requirements traced back to a source unit, is printed beside it, not used for the Status. | Traceability |
| A4 | "Flagged" means the unit carries all six unit-model fields: source ID, location, basis, confidence, provenance and verification status (non-negotiable 2). | Transparency |
| A5 | Status: **Met** = at or above the target. **Partly** = below the target and every shortfall is listed by ID with a reason from the record. **Not met** = below the target with a shortfall that has no listed reason. **Not recorded** = the proof does not exist yet. No band such as "within 5%" is used, because none was given. | All rows |
| A6 | Only live-analysed initiatives are scored. The reference initiative is replayed content (non-negotiable 4), so its output is not the product's output and it is listed, not scored. | All rows |

## What the report cannot show, and says so

- **Sample accuracy, Requirement precision (the accurate part) and Fit-gap quality** need a person to read a sample. The product records review states and a fit-gap sample selection (DSV-23). The stored review states are almost all `not_reviewed`, so these three read "Not recorded". The report prints the verifier pass rates beside them as **script checks, not accuracy**, and says so on the line.
- Cost, user and training-use confirmation read "Not recorded" in the call log for every call; the report prints that as an observation, not as a pass.

## Open items for Nethaji

1. Confirm or correct A1 to A6.
2. Name the random sample and the reviewer for the three accuracy rows, and who signs the sheet. Until then those rows stay "Not recorded".
3. Say what BASF means by a "test" in "Must-Haves to tests".
