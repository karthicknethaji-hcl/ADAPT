# Build process: what M4 taught us, and what to do from M5

**Date:** 21 Nov 2026 | **For:** Nethaji (planning M5) | **Status:** Proposal. Nothing here changes CLAUDE.md or a rule until you approve it; each item says what it would change.

**Why this exists.** M4 took far longer than M1 to M3. The causes are in the record of the work, not in guesswork. This file lists them, then the practices that would have saved the time, in order of how much time each saves.

## 1. Where the time went

| Cause | What happened in M4 | Rough share |
|---|---|---|
| Too big for one run | M4a and M4b (the Refine pipeline, the PDF, about 25 interface parts) were built in one session | high |
| Review loop | Three rounds of a code reviewer and a conformance checker; each reviewer took 15 to 50 minutes; each round found 15 to 50 items, each with a fix, a test and a doc change | highest |
| Late design changes | The counts row, the notes box, the toast position, the Live chips, the resize control (two designs), the sub-capability indent and the title size were all changed after the screens were built; each change touched code, tests, the comparison and the decision log | high |
| The full gate | 5 to 10 minutes a run, about nine runs, slower when reviewers shared the machine; several failures were the environment (path length, line endings, timeouts under load), not the product | medium |
| Failures found only by a live run | A stray comma in one of 112 items, and an excluded term in a note, failed real generations; they were found by you, after the build | medium |
| Parallel builders | Three agents built the Refine backend, the PDF and the dock at the same time; they shared files and had to be reconciled | medium |
| Record keeping | Four documents carried overlapping facts and were edited every round | medium |
| A long session | One context compaction; some files were read again | low |

## 2. Practices, most valuable first

### 2.1 Cut milestones to one reviewable slice
- A milestone is built and closed in one sitting only if it has one user-visible result and no more than about 10 requirement IDs. M5 is already split (DIS-01 to 19, then DIS-20 to 37); keep each part to its own session and branch, as M4a and M4b should have been.
- The plan lists slices up front, each with its own definition of done. A slice is committed when its checks pass; it is not held open for the next one.
- Cost saved: the review loop gets smaller because each round reads less.

### 2.2 Settle the design before the code, with Nethaji's eyes on it once
- Before building, compose the three or four screens that carry the milestone (including their empty, error and busy states) in the browser from library parts, and show them to you. Seven of the post-build changes in M4 were visual preferences that a one-hour look would have caught.
- The plan's visual contract lists, for each screen, the questions with a recommended answer. Put the likely ones in it: titles and counts rows, where messages appear, whether a panel can be resized, what a nested row looks like, what is dismissible, what the model's notes are used for.
- Cost saved: the largest part of the rework.

### 2.3 Review once per slice, against a standing checklist
- Keep one review at the end of each slice (code reviewer and conformance), not after every fix round. Fix everything it finds, then run the gate; do not review the fixes again unless a finding was a Blocker.
- Give the reviewers the checklist below, built from what M4's reviewers kept finding. Most findings were the same eight kinds:
  1. A claim on screen or in a record that stops being true after a change (a count, a badge, "imported as given").
  2. A write that is not atomic (a map and its log, a record and its marker).
  3. Focus left on a control that disappeared; a dialog's key events reaching the page.
  4. A second press or a stale answer that acts twice or overwrites.
  5. Unbounded input (a stray cell, a large file, a very long name).
  6. A model reply that fails a check and nothing says why, or is silently dropped.
  7. A test with no story ID, or a test that proves nothing (it asserts a fixture).
  8. A document that says "all opened" or "fixed" without the evidence.
- Put the eight into `.claude/rules/` as a short "Common faults" section, so the builder avoids them the first time and the reviewer has a list to check.
- Cost saved: two of the three M4 review rounds.

### 2.4 Make the gate fast and the environment boring
- Two modes: `scripts/check.ps1 -Quick` (lint, types, the tests of the files touched) while working, and the full gate only when a slice closes. The full gate should not run beside a reviewer.
- Run pytest in parallel (`pytest-xdist`, `-n auto`) and vitest with its default parallelism; the backend suite is about 1,600 tests and takes 5 to 10 minutes serially.
- One script, `scripts/gate-clean.ps1`, that makes the clean worktree at a short path with directory junctions (not copies), runs the full gate with `GOLDEN_REQUIRED=1`, and removes it. In M4 this was rebuilt by hand several times, and once the large folders were copied instead of linked, which took minutes.
- Already done in M4 and worth keeping: `.gitattributes` with LF everywhere, a 30 s default test timeout, a five-second Testing Library wait.
- Cost saved: tens of minutes of waiting per milestone, and the environment failures.

### 2.5 Find the model's slips before the review, not after
- For each AI function a milestone adds, run one live call on synthetic input as part of the slice (the plan already allows one live check outside the gate), and read the run record. Both M4 generation failures were visible in the first run.
- Build every pipeline with the M4 pattern from the start: a reply that fails its own checks is thrown away (never repaired) and the model is asked again, up to three times, with each failed ask on the run record. Put it in the pipeline template so M5's functions get it free.
- Cost saved: the live-run failures you found yourself, which cost you a retry each and cost me a round.

### 2.6 Delegate in vertical slices, not in layers
- Use a subagent for a piece that has its own files and its own tests (the PDF was a good one). Do not run two builders in the same file (the service, the routes and the API module were shared in M4 and had to be reconciled).
- Give each builder a brief with: the files it owns, the files it must not touch, the exact public shape it must expose, and the checks it must pass. Merge one at a time.
- Do the integration that touches the shared files yourself, once.

### 2.7 One living record per milestone
- Keep three documents and no more: the plan (with the visual contract and the decision log), the comparison (differences with reasons), and the build record (findings and what became of them). Do not repeat a fact in two of them; link to it.
- Write the decision log as it happens in one line (what, why), and keep the open questions for Nethaji in one list at the top of the build record, not at the bottom of three files.
- Update the comparison when the code changes, in the same commit.

### 2.8 Check the screens at the sizes you use
- Your laptop shows the app at about 125 percent zoom, which is about 1525 x 792, not 1440 x 960. The double scroll bar only appeared there. Add 1525 x 792 and 1280 x 720 to the fidelity check, next to 1440 x 960.
- Keep the measuring snippets (scrollers, overflow, focus, button sizes) in `scripts/dev/` so they are one paste, not rewritten each time.

### 2.9 Decision policy for when you are away
- If you want me to decide as you while you are away again, say which kinds of decision are mine (wording, spacing, an extra confirmation) and which stop the work (a rule in CLAUDE.md, a spec change, a prompt, anything that sends BASF text out). That keeps the log short and the risky choices yours.
- Anything that overrides a non-negotiable (as removing the Live chips did) is listed at the top of the build record for your confirmation, not in the middle of the log.

## 3. What I would change, if you approve

| # | Change | Where | Effort |
|---|---|---|---|
| 1 | Add a "Common faults" section with the eight items above | `.claude/rules/` | small |
| 2 | Add `-Quick` to the check script, and `gate-clean.ps1` | `scripts/` | small |
| 3 | Run pytest in parallel (adds `pytest-xdist`; dependency, licence and age check first) | `backend/requirements-dev.txt` | small |
| 4 | Add 1525 x 792 and 1280 x 720 to the fidelity step, and the measuring snippets | `CLAUDE.md` (Definition of done 6), `scripts/dev/` | small |
| 5 | Plan each milestone as slices with their own done; one review at the end of a slice | `CLAUDE.md` (How to work), the `plan-milestone` skill | small |
| 6 | Add the "first look at composed screens" step to planning, with a list of the usual design questions | the `plan-milestone` skill | small |
| 7 | Add the "re-ask, never repair" pattern and the one live synthetic run to the AI function template | `.claude/rules/ai-and-prompts.md` | small |

## 4. For the M5 plan in particular

- Reuse, do not rebuild: the run card, the Refine dock and its resize grip, the message banner, the dismissible note, `ScrollBox`, the capability tree and the Details panel all exist and are in the catalogue.
- Slice it as two parts (DIS-01 to 19, DIS-20 to 37), each with its own branch, review and gate.
- List the AI functions of each part (p02, p03 and so on) with the live synthetic run for each, and the visual contract questions to settle with you before the build.
- Decide before the build whether Home opens an initiative at its phase or at the Overview stub (the open question of decision 25), since M5 adds the next phase.
- D1 (live AI on the BASF reference data) matters for M5: Discover works on documents, so record it before the plan is approved.
