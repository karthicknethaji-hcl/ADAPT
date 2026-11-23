# A.D.A.P.T. acceptance evidence report

Made 2026-11-23T19:16:45Z (UTC) from commit `3f58f43`. Counts, IDs, page keys and file names only; no document text. Nothing here was estimated and no model was called to make it. The targets are the six rows of the BASF table Nethaji pasted on 24 Nov 2026; they are the only targets used. Status rules and the assumptions behind each row are in `docs/change-requests/2026-11-24-acceptance-evidence-report.md`.

**Read this first.** Sample accuracy and Requirement precision are automated checks: a script re-ran the product's own verifiers on the stored data. They show that content is sourced and consistent, not that a reviewer agrees with it, and their status says so. Fit-gap quality needs a reviewer to read the selected sample and reads Not recorded until then.

## All live initiatives at a glance

Each is a separate analysis of the same three As-Is documents and one target document, so the columns also show how steady the product is from one run to the next.

| Criterion | BASF target | Permit to Work-04 (`ini-3b9b8a1d`) | Permit to Work-02 (`ini-4778b83c`) | Permit to Work-01 (`ini-4876e157`) | Blueprint Validation (`ini-97062c2a`) | Permit to Work-03 (`ini-b1fd5231`) |
|---|---|---|---|---|---|---|
| Source coverage | 100% covered or listed | 146 of 146 (100.0%) **Met** | 107 of 107 (100.0%) **Met** | 146 of 146 (100.0%) **Met** | 146 of 146 (100.0%) **Met** | 107 of 107 (100.0%) **Met** |
| Sample accuracy | >=90%; 100% safety-critical | 3311 of 3313 (99.9%); safety-critical 38 of 38 **Met (automated check)** | 1734 of 1734 (100.0%); safety-critical 0 of 0 **Met (automated check)** | 1739 of 1739 (100.0%); safety-critical 71 of 71 **Met (automated check)** | 1821 of 1821 (100.0%); safety-critical 96 of 96 **Met (automated check)** | 1728 of 1728 (100.0%); safety-critical 0 of 0 **Met (automated check)** |
| Requirement precision | >=90% accurate, sourced | 561 of 567 (98.9%) **Met (automated check)** | Not recorded **Not recorded** | 389 of 428 (90.8%) **Met (automated check)** | 7 of 8 (87.5%) **Partly (automated check)** | Not recorded **Not recorded** |
| Fit-gap quality | >=90% reviewer agreement | Not recorded **Not recorded** | Not recorded **Not recorded** | Not recorded **Not recorded** | Not recorded **Not recorded** | Not recorded **Not recorded** |
| Traceability | 100% Must-Haves to tests | 190 of 191 (99.4%) **Partly** | 190 of 191 (99.4%) **Partly** | 190 of 191 (99.4%) **Partly** | 190 of 191 (99.4%) **Partly** | 190 of 191 (99.4%) **Partly** |
| Transparency | 100% flagged | 4334 of 4334 (100.0%) **Met** | 1783 of 1783 (100.0%) **Met** | 2472 of 2472 (100.0%) **Met** | 1866 of 1866 (100.0%) **Met** | 1780 of 1780 (100.0%) **Met** |

## ini-3b9b8a1d: Permit to Work-04 (Live, created 2026-11-23)

| Criterion | BASF target | Result | Status |
|---|---|---|---|
| Source coverage | 100% covered or listed | 146 of 146 (100.0%) | **Met** |
| Sample accuracy | >=90%; 100% safety-critical | 3311 of 3313 (99.9%); safety-critical 38 of 38 | **Met (automated check)** |
| Requirement precision | >=90% accurate, sourced | 561 of 567 (98.9%) | **Met (automated check)** |
| Fit-gap quality | >=90% reviewer agreement | Not recorded | **Not recorded** |
| Traceability | 100% Must-Haves to tests | 190 of 191 (99.4%) | **Partly** |
| Transparency | 100% flagged | 4334 of 4334 (100.0%) | **Met** |

### Source coverage: 146 of 146 (100.0%) (Met)

Pages with at least one stored unit, or listed with a reason in a run result or by the reading stage, over all pages of all sources and target documents (A1). A page with neither is named below; it may be blank, but the record does not say so.

- Pages with a unit: 125; listed with a reason: 21

Evidence:
- `data/initiatives/ini-3b9b8a1d/units and records` (counted from the files)
- `data/initiatives/ini-3b9b8a1d/runs/run-*/run.json` (6 run records)
- `backend/ai/verifiers/coverage.py`
- `docs/checks/M5-synthetic-evaluation.md`
- `docs/checks/M9-rehearsal-record.md`
- `tests/backend/test_findings_coverage_gaps.py`

### Sample accuracy: 3311 of 3313 (99.9%); safety-critical 38 of 38 (Met (automated check))

Each stored quote is looked for on the page it cites, with the product's own quote verifier, on the page text the product kept. It shows a quote is not invented, not that it was read correctly; no reviewer has read a sample, so no reviewed accuracy exists.

- Per kind, quotes proven of checked: authority 117/117, evidence_unit 1705/1705, process_flow 58/58, process_step 58/58, raci_cell 99/99, responsibility 250/250, role 68/68, rule 565/567, signature_line 137/137, target_unit 254/254
- Units the product's verifiers had already rejected, left out: 66
- Checked on image-read pages: 1308. There the quote matches the model's transcription of the image, not the image itself; 891 units still await the image spot check
- Units a person has reviewed: 103 of 4334 (2.3%); states: accepted 103, not_reviewed 4231
- Safety-critical rule units (A2): 38; quotes proven: 38
- SCRIPT CHECK AT GENERATION: the verifiers passed 9675 of 9879 proposed units across 6 live runs and rejected 204. These totals add every live run, earlier prompt versions and retries included

Shortfall, listed:
- rule BR-0385-04: quote not proven on its cited page
- rule BR-0625-05: quote not proven on its cited page

Evidence:
- `data/initiatives/ini-3b9b8a1d/units and records` (counted from the files)
- `data/initiatives/ini-3b9b8a1d/runs/run-*/run.json` (6 run records)
- `data/reports/m5-r4-coverage.json`
- `data/reports/rules-prompt-compare-20261122T183208Z.json`
- `data/reports/rules-prompt-compare-20261122T184340Z.json`
- `docs/checks/M5-synthetic-evaluation.md`
- `tests/backend/test_eval_discover_synthetic.py`
- `tests/backend/test_verifiers_*.py` (14 files)

### Requirement precision: 561 of 567 (98.9%) (Met (automated check))

A requirement passes only if every stored check holds, from its source page to its fit-gap line (spec 06, DSV-21 and DSV-22 verifiers, re-run on stored data). It shows the requirement is sourced and consistent with its rule and the target, not that a reviewer agrees with the wording.

- Requirements that passed every check: 561 of 567 (98.9%)
- Failures by check: needed 4, quote 2
- Fit-gap lines failing a fit-gap verifier: 0 of 567
- Alignment with the process map, not part of the pass: 234 of 567 (41.2%) have their rule on a page that a process step also stands on. A rule on a page with no step (a definition, a form) is not wrong, so this is shown, not scored
- Dispositions: Local Process Change 96, Not Evidenced 388, Standard Fit 83. Not Evidenced means the target is silent: such a line cites nothing and carries a question, so it passes by that rule; only the other lines make a claim about the target
- Provenance of the requirements: Manual 567
- SCRIPT CHECK AT GENERATION: verifiers on the P-10 runs passed 1385 of 1397 proposed and rejected 12

Shortfall, listed:
- REQ-134: quote: the rule's words are not proven on its cited page
- REQ-149: needed: no restated statement stored
- REQ-150: needed: no restated statement stored
- REQ-159: needed: no restated statement stored
- REQ-231: quote: the rule's words are not proven on its cited page
- REQ-421: needed: no restated statement stored

Evidence:
- `data/initiatives/ini-3b9b8a1d/units and records` (counted from the files)
- `data/initiatives/ini-3b9b8a1d/runs/run-*/run.json` (6 run records)
- `prompts/p10.draft_requirements/v1/tests/cases.json`
- `prompts/p10.draft_requirements/v1/tests/planted_faults.json`
- `tests/backend/test_design*.py` (5 files)
- `tests/backend/test_verifiers_*.py` (14 files)

### Fit-gap quality: Not recorded (Not recorded)

Reviewer agreement is shown only after a reviewer has read the selected sample (DSV-23). None has, so it reads Not recorded.

- Fit-gap lines with a recorded disposition: 567; Local Process Change 96; Not Evidenced 388; Standard Fit 83
- Sample selected for a reviewer: 114 lines; read by a person: 0
- Script verification of the lines: verified 567
- To show agreement of at least 90% at 95% confidence, a reviewer needs to read 29 lines with none disagreeing (zero-failure rule); the sample selected is larger than that

Evidence:
- `data/initiatives/ini-3b9b8a1d/units and records` (counted from the files)
- `data/initiatives/ini-3b9b8a1d/runs/run-*/run.json` (6 run records)
- `backend/ai/verifiers/design_fitgap.py`
- `prompts/p10.classify_fit_gap/v1/tests/cases.json`
- `prompts/p10.classify_fit_gap/v1/tests/planted_faults.json`
- `tests/backend/test_design*.py` (5 files)

### Traceability: 190 of 191 (99.4%) (Partly)

Spec requirements named by at least one test file (A3). A test naming an ID shows a test is aimed at it, not that it is enough. The product keeps no test record to link a Must-Have to.

- Other reading, not used for the Status: rules with a Must-Have criterion proposed: 332; confirmed by a person: 0
- Requirements linked back to a stored rule unit: 567 of 567 (100.0%)

Shortfall, listed:
- DIS-36: Solution Options. The M6 approval moved this screen to Design as 'No, Suggest Options' (DSV-01 to DSV-04, story V1); `tests/backend/test_design_b.py` and the Design screen tests cover it under the DSV IDs. Spec 05 still carries the DIS-36 text: listed as drift.

Evidence:
- `data/initiatives/ini-3b9b8a1d/units and records` (counted from the files)
- `data/initiatives/ini-3b9b8a1d/runs/run-*/run.json` (6 run records)
- `docs/checks/M9-requirements-coverage.md`
- `docs/specs/*.md` (12 files)
- `scripts/eval/coverage_report.py`

### Transparency: 4334 of 4334 (100.0%) (Met)

Units carrying all six unit-model fields (A4): source ID, location, basis, confidence, provenance and verification status.

- Per kind, complete of all: authority 117/117, evidence_unit 1762/1762, fitgap_question 388/388, process_flow 58/58, process_step 58/58, raci_cell 100/100, requirement 567/567, responsibility 250/250, role 68/68, rule 567/567, signature_line 137/137, target_unit 262/262

Evidence:
- `data/initiatives/ini-3b9b8a1d/units and records` (counted from the files)
- `data/initiatives/ini-3b9b8a1d/runs/run-*/run.json` (6 run records)
- `data/reports/trace-ledger-latest.json`
- `docs/checks/M9-rehearsal-record.md`
- `tests/backend/test_trace_ledger.py`

## ini-4778b83c: Permit to Work-02 (Live, created 2026-11-23)

| Criterion | BASF target | Result | Status |
|---|---|---|---|
| Source coverage | 100% covered or listed | 107 of 107 (100.0%) | **Met** |
| Sample accuracy | >=90%; 100% safety-critical | 1734 of 1734 (100.0%); safety-critical 0 of 0 | **Met (automated check)** |
| Requirement precision | >=90% accurate, sourced | Not recorded | **Not recorded** |
| Fit-gap quality | >=90% reviewer agreement | Not recorded | **Not recorded** |
| Traceability | 100% Must-Haves to tests | 190 of 191 (99.4%) | **Partly** |
| Transparency | 100% flagged | 1783 of 1783 (100.0%) | **Met** |

### Source coverage: 107 of 107 (100.0%) (Met)

Pages with at least one stored unit, or listed with a reason in a run result or by the reading stage, over all pages of all sources and target documents (A1). A page with neither is named below; it may be blank, but the record does not say so.

- Pages with a unit: 97; listed with a reason: 10

Evidence:
- `data/initiatives/ini-4778b83c/units and records` (counted from the files)
- `data/initiatives/ini-4778b83c/runs/run-*/run.json` (9 run records)
- `backend/ai/verifiers/coverage.py`
- `docs/checks/M5-synthetic-evaluation.md`
- `docs/checks/M9-rehearsal-record.md`
- `tests/backend/test_findings_coverage_gaps.py`

### Sample accuracy: 1734 of 1734 (100.0%); safety-critical 0 of 0 (Met (automated check))

Each stored quote is looked for on the page it cites, with the product's own quote verifier, on the page text the product kept. It shows a quote is not invented, not that it was read correctly; no reviewer has read a sample, so no reviewed accuracy exists.

- Per kind, quotes proven of checked: evidence_unit 1578/1578, process_flow 79/79, process_step 77/77
- Units the product's verifiers had already rejected, left out: 49
- Checked on image-read pages: 827. There the quote matches the model's transcription of the image, not the image itself; 725 units still await the image spot check
- Units a person has reviewed: 1 of 1783 (0.0%); states: accepted 1, not_reviewed 1782
- Safety-critical rule units (A2): 0; quotes proven: 0
- SCRIPT CHECK AT GENERATION: the verifiers passed 3524 of 3585 proposed units across 9 live runs and rejected 61. These totals add every live run, earlier prompt versions and retries included

Evidence:
- `data/initiatives/ini-4778b83c/units and records` (counted from the files)
- `data/initiatives/ini-4778b83c/runs/run-*/run.json` (9 run records)
- `data/reports/m5-r4-coverage.json`
- `data/reports/rules-prompt-compare-20261122T183208Z.json`
- `data/reports/rules-prompt-compare-20261122T184340Z.json`
- `docs/checks/M5-synthetic-evaluation.md`
- `tests/backend/test_eval_discover_synthetic.py`
- `tests/backend/test_verifiers_*.py` (14 files)

### Requirement precision: Not recorded (Not recorded)

A requirement passes only if every stored check holds, from its source page to its fit-gap line (spec 06, DSV-21 and DSV-22 verifiers, re-run on stored data). It shows the requirement is sourced and consistent with its rule and the target, not that a reviewer agrees with the wording.

- Provenance of the requirements: none stored
- SCRIPT CHECK AT GENERATION: verifiers on the P-10 runs passed 0 of 0 proposed and rejected 0

Evidence:
- `data/initiatives/ini-4778b83c/units and records` (counted from the files)
- `data/initiatives/ini-4778b83c/runs/run-*/run.json` (9 run records)
- `prompts/p10.draft_requirements/v1/tests/cases.json`
- `prompts/p10.draft_requirements/v1/tests/planted_faults.json`
- `tests/backend/test_design*.py` (5 files)
- `tests/backend/test_verifiers_*.py` (14 files)

### Fit-gap quality: Not recorded (Not recorded)

Reviewer agreement is shown only after a reviewer has read the selected sample (DSV-23). None has, so it reads Not recorded.

- Fit-gap lines with a recorded disposition: 0
- Sample selected for a reviewer: 0 lines; read by a person: 0
- Script verification of the lines: none stored
- To show agreement of at least 90% at 95% confidence, a reviewer needs to read 29 lines with none disagreeing (zero-failure rule)

Evidence:
- `data/initiatives/ini-4778b83c/units and records` (counted from the files)
- `data/initiatives/ini-4778b83c/runs/run-*/run.json` (9 run records)
- `backend/ai/verifiers/design_fitgap.py`
- `prompts/p10.classify_fit_gap/v1/tests/cases.json`
- `prompts/p10.classify_fit_gap/v1/tests/planted_faults.json`
- `tests/backend/test_design*.py` (5 files)

### Traceability: 190 of 191 (99.4%) (Partly)

Spec requirements named by at least one test file (A3). A test naming an ID shows a test is aimed at it, not that it is enough. The product keeps no test record to link a Must-Have to.

- Other reading, not used for the Status: rules with a Must-Have criterion proposed: 0; confirmed by a person: 0
- Requirements linked back to a stored rule unit: Not recorded

Shortfall, listed:
- DIS-36: Solution Options. The M6 approval moved this screen to Design as 'No, Suggest Options' (DSV-01 to DSV-04, story V1); `tests/backend/test_design_b.py` and the Design screen tests cover it under the DSV IDs. Spec 05 still carries the DIS-36 text: listed as drift.

Evidence:
- `data/initiatives/ini-4778b83c/units and records` (counted from the files)
- `data/initiatives/ini-4778b83c/runs/run-*/run.json` (9 run records)
- `docs/checks/M9-requirements-coverage.md`
- `docs/specs/*.md` (12 files)
- `scripts/eval/coverage_report.py`

### Transparency: 1783 of 1783 (100.0%) (Met)

Units carrying all six unit-model fields (A4): source ID, location, basis, confidence, provenance and verification status.

- Per kind, complete of all: evidence_unit 1627/1627, process_flow 79/79, process_step 77/77

Evidence:
- `data/initiatives/ini-4778b83c/units and records` (counted from the files)
- `data/initiatives/ini-4778b83c/runs/run-*/run.json` (9 run records)
- `data/reports/trace-ledger-latest.json`
- `docs/checks/M9-rehearsal-record.md`
- `tests/backend/test_trace_ledger.py`

## ini-4876e157: Permit to Work-01 (Live, created 2026-11-23)

| Criterion | BASF target | Result | Status |
|---|---|---|---|
| Source coverage | 100% covered or listed | 146 of 146 (100.0%) | **Met** |
| Sample accuracy | >=90%; 100% safety-critical | 1739 of 1739 (100.0%); safety-critical 71 of 71 | **Met (automated check)** |
| Requirement precision | >=90% accurate, sourced | 389 of 428 (90.8%) | **Met (automated check)** |
| Fit-gap quality | >=90% reviewer agreement | Not recorded | **Not recorded** |
| Traceability | 100% Must-Haves to tests | 190 of 191 (99.4%) | **Partly** |
| Transparency | 100% flagged | 2472 of 2472 (100.0%) | **Met** |

### Source coverage: 146 of 146 (100.0%) (Met)

Pages with at least one stored unit, or listed with a reason in a run result or by the reading stage, over all pages of all sources and target documents (A1). A page with neither is named below; it may be blank, but the record does not say so.

- Pages with a unit: 125; listed with a reason: 21

Evidence:
- `data/initiatives/ini-4876e157/units and records` (counted from the files)
- `data/initiatives/ini-4876e157/runs/run-*/run.json` (10 run records)
- `backend/ai/verifiers/coverage.py`
- `docs/checks/M5-synthetic-evaluation.md`
- `docs/checks/M9-rehearsal-record.md`
- `tests/backend/test_findings_coverage_gaps.py`

### Sample accuracy: 1739 of 1739 (100.0%); safety-critical 71 of 71 (Met (automated check))

Each stored quote is looked for on the page it cites, with the product's own quote verifier, on the page text the product kept. It shows a quote is not invented, not that it was read correctly; no reviewer has read a sample, so no reviewed accuracy exists.

- Per kind, quotes proven of checked: authority 6/6, evidence_unit 903/903, process_flow 15/15, process_step 5/5, raci_cell 9/9, responsibility 87/87, role 31/31, rule 428/428, signature_line 39/39, target_unit 216/216
- Units the product's verifiers had already rejected, left out: 21
- Checked on image-read pages: 544. There the quote matches the model's transcription of the image, not the image itself; 553 units still await the image spot check
- Units a person has reviewed: 0 of 2472 (0.0%); states: not_reviewed 2472
- Safety-critical rule units (A2): 71; quotes proven: 71
- SCRIPT CHECK AT GENERATION: the verifiers passed 2729 of 3640 proposed units across 10 live runs and rejected 911. These totals add every live run, earlier prompt versions and retries included

Evidence:
- `data/initiatives/ini-4876e157/units and records` (counted from the files)
- `data/initiatives/ini-4876e157/runs/run-*/run.json` (10 run records)
- `data/reports/m5-r4-coverage.json`
- `data/reports/rules-prompt-compare-20261122T183208Z.json`
- `data/reports/rules-prompt-compare-20261122T184340Z.json`
- `docs/checks/M5-synthetic-evaluation.md`
- `tests/backend/test_eval_discover_synthetic.py`
- `tests/backend/test_verifiers_*.py` (14 files)

### Requirement precision: 389 of 428 (90.8%) (Met (automated check))

A requirement passes only if every stored check holds, from its source page to its fit-gap line (spec 06, DSV-21 and DSV-22 verifiers, re-run on stored data). It shows the requirement is sourced and consistent with its rule and the target, not that a reviewer agrees with the wording.

- Requirements that passed every check: 389 of 428 (90.8%)
- Failures by check: needed 39
- Fit-gap lines failing a fit-gap verifier: 0 of 428
- Alignment with the process map, not part of the pass: 39 of 428 (9.1%) have their rule on a page that a process step also stands on. A rule on a page with no step (a definition, a form) is not wrong, so this is shown, not scored
- Dispositions: Local Process Change 85, Not Evidenced 282, Standard Fit 61. Not Evidenced means the target is silent: such a line cites nothing and carries a question, so it passes by that rule; only the other lines make a claim about the target
- Provenance of the requirements: Manual 428
- SCRIPT CHECK AT GENERATION: verifiers on the P-10 runs passed 1038 of 1071 proposed and rejected 33

Shortfall, listed:
- REQ-050: needed: no restated statement stored
- REQ-051: needed: no restated statement stored
- REQ-056: needed: no restated statement stored
- REQ-058: needed: no restated statement stored
- REQ-059: needed: no restated statement stored
- REQ-103: needed: no restated statement stored
- REQ-104: needed: no restated statement stored
- REQ-134: needed: no restated statement stored
- REQ-135: needed: no restated statement stored
- REQ-137: needed: no restated statement stored
- REQ-138: needed: no restated statement stored
- REQ-139: needed: no restated statement stored
- REQ-140: needed: no restated statement stored
- REQ-141: needed: no restated statement stored
- REQ-142: needed: no restated statement stored
- REQ-143: needed: no restated statement stored
- REQ-144: needed: no restated statement stored
- REQ-145: needed: no restated statement stored
- REQ-146: needed: no restated statement stored
- REQ-147: needed: no restated statement stored
- REQ-148: needed: no restated statement stored
- REQ-149: needed: no restated statement stored
- REQ-150: needed: no restated statement stored
- REQ-152: needed: no restated statement stored
- REQ-153: needed: no restated statement stored
- and 14 more in the evidence file

Evidence:
- `data/initiatives/ini-4876e157/units and records` (counted from the files)
- `data/initiatives/ini-4876e157/runs/run-*/run.json` (10 run records)
- `prompts/p10.draft_requirements/v1/tests/cases.json`
- `prompts/p10.draft_requirements/v1/tests/planted_faults.json`
- `tests/backend/test_design*.py` (5 files)
- `tests/backend/test_verifiers_*.py` (14 files)

### Fit-gap quality: Not recorded (Not recorded)

Reviewer agreement is shown only after a reviewer has read the selected sample (DSV-23). None has, so it reads Not recorded.

- Fit-gap lines with a recorded disposition: 428; Local Process Change 85; Not Evidenced 282; Standard Fit 61
- Sample selected for a reviewer: 86 lines; read by a person: 0
- Script verification of the lines: verified 428
- To show agreement of at least 90% at 95% confidence, a reviewer needs to read 29 lines with none disagreeing (zero-failure rule); the sample selected is larger than that

Evidence:
- `data/initiatives/ini-4876e157/units and records` (counted from the files)
- `data/initiatives/ini-4876e157/runs/run-*/run.json` (10 run records)
- `backend/ai/verifiers/design_fitgap.py`
- `prompts/p10.classify_fit_gap/v1/tests/cases.json`
- `prompts/p10.classify_fit_gap/v1/tests/planted_faults.json`
- `tests/backend/test_design*.py` (5 files)

### Traceability: 190 of 191 (99.4%) (Partly)

Spec requirements named by at least one test file (A3). A test naming an ID shows a test is aimed at it, not that it is enough. The product keeps no test record to link a Must-Have to.

- Other reading, not used for the Status: rules with a Must-Have criterion proposed: 273; confirmed by a person: 0
- Requirements linked back to a stored rule unit: 428 of 428 (100.0%)

Shortfall, listed:
- DIS-36: Solution Options. The M6 approval moved this screen to Design as 'No, Suggest Options' (DSV-01 to DSV-04, story V1); `tests/backend/test_design_b.py` and the Design screen tests cover it under the DSV IDs. Spec 05 still carries the DIS-36 text: listed as drift.

Evidence:
- `data/initiatives/ini-4876e157/units and records` (counted from the files)
- `data/initiatives/ini-4876e157/runs/run-*/run.json` (10 run records)
- `docs/checks/M9-requirements-coverage.md`
- `docs/specs/*.md` (12 files)
- `scripts/eval/coverage_report.py`

### Transparency: 2472 of 2472 (100.0%) (Met)

Units carrying all six unit-model fields (A4): source ID, location, basis, confidence, provenance and verification status.

- Per kind, complete of all: authority 6/6, evidence_unit 911/911, fitgap_question 284/284, process_flow 15/15, process_step 16/16, raci_cell 9/9, requirement 428/428, responsibility 87/87, role 31/31, rule 428/428, signature_line 39/39, target_unit 218/218

Evidence:
- `data/initiatives/ini-4876e157/units and records` (counted from the files)
- `data/initiatives/ini-4876e157/runs/run-*/run.json` (10 run records)
- `data/reports/trace-ledger-latest.json`
- `docs/checks/M9-rehearsal-record.md`
- `tests/backend/test_trace_ledger.py`

## ini-97062c2a: Blueprint Validation (Live, created 2026-11-21)

| Criterion | BASF target | Result | Status |
|---|---|---|---|
| Source coverage | 100% covered or listed | 146 of 146 (100.0%) | **Met** |
| Sample accuracy | >=90%; 100% safety-critical | 1821 of 1821 (100.0%); safety-critical 96 of 96 | **Met (automated check)** |
| Requirement precision | >=90% accurate, sourced | 7 of 8 (87.5%) | **Partly (automated check)** |
| Fit-gap quality | >=90% reviewer agreement | Not recorded | **Not recorded** |
| Traceability | 100% Must-Haves to tests | 190 of 191 (99.4%) | **Partly** |
| Transparency | 100% flagged | 1866 of 1866 (100.0%) | **Met** |

### Source coverage: 146 of 146 (100.0%) (Met)

Pages with at least one stored unit, or listed with a reason in a run result or by the reading stage, over all pages of all sources and target documents (A1). A page with neither is named below; it may be blank, but the record does not say so.

- Pages with a unit: 125; listed with a reason: 21

Evidence:
- `data/initiatives/ini-97062c2a/units and records` (counted from the files)
- `data/initiatives/ini-97062c2a/runs/run-*/run.json` (26 run records)
- `backend/ai/verifiers/coverage.py`
- `docs/checks/M5-synthetic-evaluation.md`
- `docs/checks/M9-rehearsal-record.md`
- `tests/backend/test_findings_coverage_gaps.py`

### Sample accuracy: 1821 of 1821 (100.0%); safety-critical 96 of 96 (Met (automated check))

Each stored quote is looked for on the page it cites, with the product's own quote verifier, on the page text the product kept. It shows a quote is not invented, not that it was read correctly; no reviewer has read a sample, so no reviewed accuracy exists.

- Per kind, quotes proven of checked: authority 11/11, evidence_unit 892/892, process_flow 20/20, process_step 17/17, raci_cell 18/18, responsibility 57/57, role 20/20, rule 568/568, signature_line 10/10, target_unit 208/208
- Units the product's verifiers had already rejected, left out: 29
- Checked on image-read pages: 565. There the quote matches the model's transcription of the image, not the image itself; 574 units still await the image spot check
- Units a person has reviewed: 16 of 1866 (0.8%); states: accepted 15, edited 1, not_reviewed 1850
- Safety-critical rule units (A2): 96; quotes proven: 96
- SCRIPT CHECK AT GENERATION: the verifiers passed 3232 of 5312 proposed units across 26 live runs and rejected 2080. These totals add every live run, earlier prompt versions and retries included

Evidence:
- `data/initiatives/ini-97062c2a/units and records` (counted from the files)
- `data/initiatives/ini-97062c2a/runs/run-*/run.json` (26 run records)
- `data/reports/m5-r4-coverage.json`
- `data/reports/rules-prompt-compare-20261122T183208Z.json`
- `data/reports/rules-prompt-compare-20261122T184340Z.json`
- `docs/checks/M5-synthetic-evaluation.md`
- `tests/backend/test_eval_discover_synthetic.py`
- `tests/backend/test_verifiers_*.py` (14 files)

### Requirement precision: 7 of 8 (87.5%) (Partly (automated check))

A requirement passes only if every stored check holds, from its source page to its fit-gap line (spec 06, DSV-21 and DSV-22 verifiers, re-run on stored data). It shows the requirement is sourced and consistent with its rule and the target, not that a reviewer agrees with the wording.

- Requirements that passed every check: 7 of 8 (87.5%)
- Failures by check: needed 1
- Fit-gap lines failing a fit-gap verifier: 0 of 8
- Alignment with the process map, not part of the pass: 0 of 8 (0.0%) have their rule on a page that a process step also stands on. A rule on a page with no step (a definition, a form) is not wrong, so this is shown, not scored
- Dispositions: Local Process Change 1, Not Evidenced 5, Standard Fit 2. Not Evidenced means the target is silent: such a line cites nothing and carries a question, so it passes by that rule; only the other lines make a claim about the target
- Provenance of the requirements: Manual 8
- SCRIPT CHECK AT GENERATION: verifiers on the P-10 runs passed 224 of 228 proposed and rejected 4

Shortfall, listed:
- REQ-001: needed: no restated statement stored

Evidence:
- `data/initiatives/ini-97062c2a/units and records` (counted from the files)
- `data/initiatives/ini-97062c2a/runs/run-*/run.json` (26 run records)
- `prompts/p10.draft_requirements/v1/tests/cases.json`
- `prompts/p10.draft_requirements/v1/tests/planted_faults.json`
- `tests/backend/test_design*.py` (5 files)
- `tests/backend/test_verifiers_*.py` (14 files)

### Fit-gap quality: Not recorded (Not recorded)

Reviewer agreement is shown only after a reviewer has read the selected sample (DSV-23). None has, so it reads Not recorded.

- Fit-gap lines with a recorded disposition: 8; Local Process Change 1; Not Evidenced 5; Standard Fit 2
- Sample selected for a reviewer: 2 lines; read by a person: 0
- Script verification of the lines: verified 8
- To show agreement of at least 90% at 95% confidence, a reviewer needs to read 29 lines with none disagreeing (zero-failure rule)

Evidence:
- `data/initiatives/ini-97062c2a/units and records` (counted from the files)
- `data/initiatives/ini-97062c2a/runs/run-*/run.json` (26 run records)
- `backend/ai/verifiers/design_fitgap.py`
- `prompts/p10.classify_fit_gap/v1/tests/cases.json`
- `prompts/p10.classify_fit_gap/v1/tests/planted_faults.json`
- `tests/backend/test_design*.py` (5 files)

### Traceability: 190 of 191 (99.4%) (Partly)

Spec requirements named by at least one test file (A3). A test naming an ID shows a test is aimed at it, not that it is enough. The product keeps no test record to link a Must-Have to.

- Other reading, not used for the Status: rules with a Must-Have criterion proposed: 323; confirmed by a person: 0
- Requirements linked back to a stored rule unit: 8 of 8 (100.0%)

Shortfall, listed:
- DIS-36: Solution Options. The M6 approval moved this screen to Design as 'No, Suggest Options' (DSV-01 to DSV-04, story V1); `tests/backend/test_design_b.py` and the Design screen tests cover it under the DSV IDs. Spec 05 still carries the DIS-36 text: listed as drift.

Evidence:
- `data/initiatives/ini-97062c2a/units and records` (counted from the files)
- `data/initiatives/ini-97062c2a/runs/run-*/run.json` (26 run records)
- `docs/checks/M9-requirements-coverage.md`
- `docs/specs/*.md` (12 files)
- `scripts/eval/coverage_report.py`

### Transparency: 1866 of 1866 (100.0%) (Met)

Units carrying all six unit-model fields (A4): source ID, location, basis, confidence, provenance and verification status.

- Per kind, complete of all: authority 11/11, clarification 2/2, evidence_unit 908/908, fitgap_question 5/5, process_flow 20/20, process_step 27/27, raci_cell 19/19, requirement 8/8, responsibility 57/57, role 20/20, rule 568/568, signature_line 10/10, target_unit 211/211

Evidence:
- `data/initiatives/ini-97062c2a/units and records` (counted from the files)
- `data/initiatives/ini-97062c2a/runs/run-*/run.json` (26 run records)
- `data/reports/trace-ledger-latest.json`
- `docs/checks/M9-rehearsal-record.md`
- `tests/backend/test_trace_ledger.py`

## ini-b1fd5231: Permit to Work-03 (Live, created 2026-11-23)

| Criterion | BASF target | Result | Status |
|---|---|---|---|
| Source coverage | 100% covered or listed | 107 of 107 (100.0%) | **Met** |
| Sample accuracy | >=90%; 100% safety-critical | 1728 of 1728 (100.0%); safety-critical 0 of 0 | **Met (automated check)** |
| Requirement precision | >=90% accurate, sourced | Not recorded | **Not recorded** |
| Fit-gap quality | >=90% reviewer agreement | Not recorded | **Not recorded** |
| Traceability | 100% Must-Haves to tests | 190 of 191 (99.4%) | **Partly** |
| Transparency | 100% flagged | 1780 of 1780 (100.0%) | **Met** |

### Source coverage: 107 of 107 (100.0%) (Met)

Pages with at least one stored unit, or listed with a reason in a run result or by the reading stage, over all pages of all sources and target documents (A1). A page with neither is named below; it may be blank, but the record does not say so.

- Pages with a unit: 97; listed with a reason: 10

Evidence:
- `data/initiatives/ini-b1fd5231/units and records` (counted from the files)
- `data/initiatives/ini-b1fd5231/runs/run-*/run.json` (5 run records)
- `backend/ai/verifiers/coverage.py`
- `docs/checks/M5-synthetic-evaluation.md`
- `docs/checks/M9-rehearsal-record.md`
- `tests/backend/test_findings_coverage_gaps.py`

### Sample accuracy: 1728 of 1728 (100.0%); safety-critical 0 of 0 (Met (automated check))

Each stored quote is looked for on the page it cites, with the product's own quote verifier, on the page text the product kept. It shows a quote is not invented, not that it was read correctly; no reviewer has read a sample, so no reviewed accuracy exists.

- Per kind, quotes proven of checked: evidence_unit 1593/1593, process_flow 72/72, process_step 63/63
- Units the product's verifiers had already rejected, left out: 52
- Checked on image-read pages: 770. There the quote matches the model's transcription of the image, not the image itself; 717 units still await the image spot check
- Units a person has reviewed: 0 of 1780 (0.0%); states: not_reviewed 1780
- Safety-critical rule units (A2): 0; quotes proven: 0
- SCRIPT CHECK AT GENERATION: the verifiers passed 5346 of 5451 proposed units across 5 live runs and rejected 105. These totals add every live run, earlier prompt versions and retries included

Evidence:
- `data/initiatives/ini-b1fd5231/units and records` (counted from the files)
- `data/initiatives/ini-b1fd5231/runs/run-*/run.json` (5 run records)
- `data/reports/m5-r4-coverage.json`
- `data/reports/rules-prompt-compare-20261122T183208Z.json`
- `data/reports/rules-prompt-compare-20261122T184340Z.json`
- `docs/checks/M5-synthetic-evaluation.md`
- `tests/backend/test_eval_discover_synthetic.py`
- `tests/backend/test_verifiers_*.py` (14 files)

### Requirement precision: Not recorded (Not recorded)

A requirement passes only if every stored check holds, from its source page to its fit-gap line (spec 06, DSV-21 and DSV-22 verifiers, re-run on stored data). It shows the requirement is sourced and consistent with its rule and the target, not that a reviewer agrees with the wording.

- Provenance of the requirements: none stored
- SCRIPT CHECK AT GENERATION: verifiers on the P-10 runs passed 0 of 0 proposed and rejected 0

Evidence:
- `data/initiatives/ini-b1fd5231/units and records` (counted from the files)
- `data/initiatives/ini-b1fd5231/runs/run-*/run.json` (5 run records)
- `prompts/p10.draft_requirements/v1/tests/cases.json`
- `prompts/p10.draft_requirements/v1/tests/planted_faults.json`
- `tests/backend/test_design*.py` (5 files)
- `tests/backend/test_verifiers_*.py` (14 files)

### Fit-gap quality: Not recorded (Not recorded)

Reviewer agreement is shown only after a reviewer has read the selected sample (DSV-23). None has, so it reads Not recorded.

- Fit-gap lines with a recorded disposition: 0
- Sample selected for a reviewer: 0 lines; read by a person: 0
- Script verification of the lines: none stored
- To show agreement of at least 90% at 95% confidence, a reviewer needs to read 29 lines with none disagreeing (zero-failure rule)

Evidence:
- `data/initiatives/ini-b1fd5231/units and records` (counted from the files)
- `data/initiatives/ini-b1fd5231/runs/run-*/run.json` (5 run records)
- `backend/ai/verifiers/design_fitgap.py`
- `prompts/p10.classify_fit_gap/v1/tests/cases.json`
- `prompts/p10.classify_fit_gap/v1/tests/planted_faults.json`
- `tests/backend/test_design*.py` (5 files)

### Traceability: 190 of 191 (99.4%) (Partly)

Spec requirements named by at least one test file (A3). A test naming an ID shows a test is aimed at it, not that it is enough. The product keeps no test record to link a Must-Have to.

- Other reading, not used for the Status: rules with a Must-Have criterion proposed: 0; confirmed by a person: 0
- Requirements linked back to a stored rule unit: Not recorded

Shortfall, listed:
- DIS-36: Solution Options. The M6 approval moved this screen to Design as 'No, Suggest Options' (DSV-01 to DSV-04, story V1); `tests/backend/test_design_b.py` and the Design screen tests cover it under the DSV IDs. Spec 05 still carries the DIS-36 text: listed as drift.

Evidence:
- `data/initiatives/ini-b1fd5231/units and records` (counted from the files)
- `data/initiatives/ini-b1fd5231/runs/run-*/run.json` (5 run records)
- `docs/checks/M9-requirements-coverage.md`
- `docs/specs/*.md` (12 files)
- `scripts/eval/coverage_report.py`

### Transparency: 1780 of 1780 (100.0%) (Met)

Units carrying all six unit-model fields (A4): source ID, location, basis, confidence, provenance and verification status.

- Per kind, complete of all: evidence_unit 1644/1644, process_flow 72/72, process_step 64/64

Evidence:
- `data/initiatives/ini-b1fd5231/units and records` (counted from the files)
- `data/initiatives/ini-b1fd5231/runs/run-*/run.json` (5 run records)
- `data/reports/trace-ledger-latest.json`
- `docs/checks/M9-rehearsal-record.md`
- `tests/backend/test_trace_ledger.py`

## Initiatives not scored

- `ini-00000001`: Reference run: replayed content, not the product's output (A6).

## The call log

`data/logs/llm_calls.jsonl`: **996 calls**, 2026-11-20T19:51:40.292Z to 2026-11-23T19:03:59.565Z; status {'error': 151, 'ok': 845}; errors by type {'connection': 61, 'permission': 4, 'server': 3, 'timeout': 4, 'truncated': 79}.
996 calls carry an input and an output hash; 924 carry the API request ID. SHA-256 `39788cc8a8176702` (full hash in the manifest).
**Observation:** cost is Not recorded on 996 calls and the training-use confirmation is Not recorded on 996 calls. Spec 02 section 4.5 lists both fields; the report does not count them as passed.

## Prompt tests: the rubric equivalents

This project has no separate rubric file. Each prompt's expected checks are in `tests/cases.json` and the faults a verifier must catch are in `tests/planted_faults.json`. Active versions per `prompts/registry.json`.

| Prompt | Version | Cases | Planted faults | Files |
|---|---|---|---|---|
| p02.transcribe_page | v2 | 6 | Not recorded | `prompts/p02.transcribe_page/v2/tests/cases.json` |
| p03.extract_evidence_units | v2 | 9 | 6 | `prompts/p03.extract_evidence_units/v2/tests/cases.json`, `prompts/p03.extract_evidence_units/v2/tests/planted_faults.json` |
| p03.extract_steps | v3 | 12 | 8 | `prompts/p03.extract_steps/v3/tests/cases.json`, `prompts/p03.extract_steps/v3/tests/planted_faults.json` |
| p03.propose_stages_and_lanes | v3 | 8 | Not recorded | `prompts/p03.propose_stages_and_lanes/v3/tests/cases.json` |
| p04.generate_capability_map | v1 | 7 | 11 | `prompts/p04.generate_capability_map/v1/tests/cases.json`, `prompts/p04.generate_capability_map/v1/tests/planted_faults.json` |
| p06.map_units_to_capabilities | v1 | 4 | 5 | `prompts/p06.map_units_to_capabilities/v1/tests/cases.json`, `prompts/p06.map_units_to_capabilities/v1/tests/planted_faults.json` |
| p07.derive_open_items | v1 | 4 | 5 | `prompts/p07.derive_open_items/v1/tests/cases.json`, `prompts/p07.derive_open_items/v1/tests/planted_faults.json` |
| p07.draft_workshop_questions | v1 | 4 | Not recorded | `prompts/p07.draft_workshop_questions/v1/tests/cases.json` |
| p08.assign_raci | v1 | 5 | 7 | `prompts/p08.assign_raci/v1/tests/cases.json`, `prompts/p08.assign_raci/v1/tests/planted_faults.json` |
| p08.extract_roles | v1 | 4 | 6 | `prompts/p08.extract_roles/v1/tests/cases.json`, `prompts/p08.extract_roles/v1/tests/planted_faults.json` |
| p08.extract_rules | v3 | 11 | 13 | `prompts/p08.extract_rules/v3/tests/cases.json`, `prompts/p08.extract_rules/v3/tests/planted_faults.json` |
| p09.suggest_targets | v1 | 5 | 7 | `prompts/p09.suggest_targets/v1/tests/cases.json`, `prompts/p09.suggest_targets/v1/tests/planted_faults.json` |
| p10.classify_fit_gap | v1 | 6 | 10 | `prompts/p10.classify_fit_gap/v1/tests/cases.json`, `prompts/p10.classify_fit_gap/v1/tests/planted_faults.json` |
| p10.draft_requirements | v1 | 4 | 6 | `prompts/p10.draft_requirements/v1/tests/cases.json`, `prompts/p10.draft_requirements/v1/tests/planted_faults.json` |
| p12.refine_fitgap | v1 | 7 | Not recorded | `prompts/p12.refine_fitgap/v1/tests/cases.json` |
| p12.refine_map | v1 | 10 | Not recorded | `prompts/p12.refine_map/v1/tests/cases.json` |
| p12.refine_process | v1 | 6 | Not recorded | `prompts/p12.refine_process/v1/tests/cases.json` |
| p12.refine_questions | v1 | 7 | Not recorded | `prompts/p12.refine_questions/v1/tests/cases.json` |
| p12.refine_roles | v1 | 7 | Not recorded | `prompts/p12.refine_roles/v1/tests/cases.json` |

## Existing evaluations and checks

- `data/reports/trace-ledger-latest.json`
- `docs/checks/M5-synthetic-evaluation.md`
- `docs/checks/M9-accessibility-check.md`
- `docs/checks/M9-rehearsal-record.md`
- `docs/checks/M9-requirements-coverage.md`
- `docs/checks/M9-scale-check.md`
- `docs/checks/M9-state-matrix.md`

The M5 evaluation is on synthetic documents and says in its own text that nothing in it is validated; it shows how the verifiers behaved, not how accurate the model is.

## Tests run for this report

`python -m pytest -q tests/backend/test_trace_ledger.py tests/backend/test_eval_discover_synthetic.py tests/backend/test_verifiers_design_fitgap.py tests/backend...`
Exit code 1: **1 failed, 321 passed in 27.08s**.

**Failed, and not hidden:**
- `tests/backend/test_eval_discover_synthetic.py::test_V4_a_dry_run_completes_and_writes_a_report_with_every_section`

The failing test does not import this report's files. Its cause is not investigated here; run it alone on a clean checkout to see whether it fails without any local change.

## Open items for Nethaji

1. Confirm or correct assumptions A1 to A6 in the change request.
2. Name the random sample and the reviewer for Sample accuracy, Requirement precision and Fit-gap quality, and who signs the sheet. Until then those rows stay Not recorded.
3. Say what BASF means by a test in 'Must-Haves to tests'.
