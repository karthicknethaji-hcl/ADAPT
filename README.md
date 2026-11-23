# A.D.A.P.T.

The product was called Blueprint Studio until 23 Nov 2026 and is now **A.D.A.P.T.** (name given by Nethaji). The repository folder, the file names such as `00_Blueprint_Studio_Solution_Document_v0.5.md`, the package name `blueprint-studio-frontend` and the browser-storage keys keep the old name on purpose: renaming them would break paths and reset saved settings. Records of earlier work under `docs/change-requests` and `docs/checks` keep the name as it was then.

An evidence-bound discovery product: **Frame, Discover, Design and Validate, Decide, Deliver**. A model proposes, scripts verify, a person approves. First instance: the SWIFT permit to work (PTW) work for BASF.

Single user, one computer, no login, no database. The backend listens on `127.0.0.1` only. This is a working prototype for a walkthrough, not a hosted product.

**Status:** Frame, Discover, Design and Validate, Overview and Deliverables are built. Decide and Deliver are stubs. The specs are in `docs/specs/`; the build order is in `docs/specs/README_Execution_Order.md`; the design to match is in `docs/prototype/`.

## What is live, what is replayed, what is not built

Words used here and on screen:

- **Live**: made now, by a call to the Anthropic API through the gateway (or typed by a person). It carries its own source, basis, confidence, provenance and verification status. A model reply that fails its verifier is rejected and listed, never repaired.
- **Reference run**: replayed. Loaded from a recorded file, with no model call. It carries the **Reference run** badge. The SWIFT PTW initiative is the one reference initiative.
- **Synthetic**: made by a developer script for review. It carries the **Synthetic** badge and is never a Reference run.
- **Not built**: not in this version. Where a screen or a download exists for it, it says so.

### Live

| Area | What works |
|---|---|
| Frame | Describe a capability area and generate a four-level capability map in named stages; or import a map from a workbook (no model); refine the map with AI; confirm a baseline. |
| Discover | Add documents; page inventory and readiness; the as-is analysis in named stages; the Process Map (Swimlane, Control Points, Handovers); Roles and RACI, with Rules and Conflicts; Map vs Evidence; Gaps and Questions; Send to requirements (one rule or several); Refine with AI on the map, the process, roles and questions; Approve Discover. |
| Design and Validate | Choose a target solution (describe one, or suggest options); add target documents; run the fit-gap; requirements; Refine with AI on the fit-gap; confirm. |
| Overview, Deliverables | The next action, the pipeline, the deliverables list, and real downloads (below). |
| Run handling | Every model action is a run with named stages, counts of proposed, verified and rejected units, Cancel, and a plain failure message with what was kept and a Retry. Every call is logged to `data/logs/llm_calls.jsonl` (prompt id, version, hashes), never the key. |

Downloads are built by code from stored data, not by a model: Excel (`.xlsx`), CSV (a `.zip` of `.csv` files), Word (`.docx`), and a PDF of the Capability Map only; Download All gives one archive and lists anything skipped with the reason. Each file states the initiative, deliverable, version, status, whether it is a Reference run or Live, and the handling note. Blank values read "Not recorded".

### Replayed (Reference run)

The SWIFT PTW initiative is loaded on first run from the v0.8 file in `engagements/basf-ptw/` (not in this repository). Its content is recorded data shown as it is: the capability map (1 L1, 7 L2, 24 L3, 86 L4), 336 evidence units, 90 process steps, 24 roles, 111 RACI rows, 23 role rules, and the open items and questions recorded with them. The loader checks the file's SHA-256 before loading (REF-02) and checks the counts after (REF-06); a failed check marks the initiative "Could not be fully loaded".

- The reference initiative cannot be renamed or deleted; its menu items are disabled with the reason.
- The baseline of the reference map reads **Supplied**, not a version of ours.
- The reference data holds **no fit-gap**. Design and Validate on it starts empty; a fit-gap on it can be run live on target documents you add.
- A live run on the reference initiative creates a new run record and never overwrites the loaded data (REF-09). The stored units carry an `origin` field (live, manual or reference import), but no screen shows it yet, and the data holds no such mixed content so far.
- Switching to the Reference run after a failed live step is always your action. It is never automatic (AIS-14).

### Not built

- **Decide** and **Deliver**: stub screens, marked Upcoming. No business case or roadmap is made, and neither has a download.
- **Account items**: Profile, Preferences and Sign Out are shown disabled ("Not available in this version"). There is one implicit local user, `local`. No authentication, no hosting, no multi-user.
- **Seed screens the prototype omits**: the gate and version record, the impact map, the ledger, the audit loop and the review pack.
- **Exports**: no PowerPoint or PNG; PDF only for the Capability Map.
- **Fit-gap for the reference initiative**: not in the data (see above).
- **Legal or regulatory references** (for example DOSH, NIOSH, CIDB, Malaysian law) are flagged "verify externally" wherever they appear.

## Run it

Needs Python 3.14, Node, and the project virtual environment. Details and every command are in `CLAUDE.md`.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
cd frontend; npm ci; cd ..
```

Put the API key and the switches in `.env` (a copy of `.env.example`; the file is never committed). Start the two servers in two terminals:

```powershell
cd backend; ..\.venv\Scripts\python.exe -m app
```

```powershell
cd frontend; npm run dev
```

Open `http://localhost:5173`. Never start the backend with `uvicorn --host` or `--workers`: use `python -m app`, which refuses any host but `127.0.0.1`.

**Faster for a big matrix.** `npm run dev` runs React in development mode, which is several times slower than a built page: on the full 111 by 24 matrix a cell select took 184 to 277 ms there and 57 to 106 ms in the build (`docs/checks/M9-scale-check.md`). To show the built page on the same address (the backend only accepts changes from `http://localhost:5173`), stop the dev server and run:

```powershell
cd frontend; npm run build; npx vite preview --port 5173 --strictPort
```

**Run on a copy of the data.** Set `DATA_DIR_OVERRIDE` in the process environment of the backend (not in `.env`) to another folder before `python -m app`. It moves the data and the call log. `DATA_DIR` in the environment does **not** work: `.env` is read first, so the app would still open the folder named there. The preflight says when the override is in force and warns when `DATA_DIR` is set and ignored.

The whole check, in one command: `scripts\check.ps1` (set `GOLDEN_REQUIRED=1` for a sign-off run, so a skipped golden test fails). The scale tests (`pytest -m scale`) are part of it; they time reads against budgets that are engineering budgets, not requirements.

## Monday runbook (demo on Monday 30 November 2026)

**The real `data/` folder holds test initiatives**, not a clean demo set: the reference initiative plus initiatives made while building and testing. Do not demo from it and do not rehearse on it. Demo from a clean copy that holds only the reference initiative, and keep `data/` backed up.

**Before the day (once):**

1. **Back up `data/`**: close the backend, then copy the folder somewhere outside the repository (`Copy-Item -Recurse data "C:\bs-backup-data"`).
2. **Make the clean demo folder.** Start the backend on an empty folder; it loads the reference initiative from the file in `engagements/` in about seven seconds and nothing else:

   ```powershell
   $env:DATA_DIR_OVERRIDE = "C:\bs-demo"; cd backend; ..\.venv\Scripts\python.exe -m app
   ```

   `DATA_DIR_OVERRIDE` is the only way to move the data: `DATA_DIR` in the environment does nothing, because `.env` is read first. It moves the call log too.
3. **Build the page the demo shows** (the production build is several times faster than `npm run dev` on the full matrix): `cd frontend; npm run build`.

**On the day:**

1. **Start** the backend with the override set as above, and in a second terminal the built page on the port the backend allows: `cd frontend; npx vite preview --port 5173 --strictPort`. Open `http://localhost:5173`.
2. **Preflight, before anyone arrives:** `scripts\preflight.ps1` (with `$env:DATA_DIR_OVERRIDE` set in that terminal too). One line per check: the AI switches (states only), loopback, the data folder and whether the override is in force, a warning if `DATA_DIR` is set and ignored, the reference file and its load result, and one authenticated API call. Fix any FAIL first. `scripts\preflight.ps1 -NoCall` skips the call.
3. **Home** must show one card, SWIFT PTW, with the **Reference run** badge.
4. **Path A, live walkthrough**, in this order: create an initiative and generate the map, review it, confirm the baseline; add documents and run the as-is analysis; choose a target, add target documents and run the fit-gap; Refine with AI. Use small synthetic documents unless the room agrees otherwise. A **Live** badge appears on the initiative's screens and Home card once a live run has ended.
5. **Refine with AI needs a concrete request.** Name the item by its id, say its level, and say what to add and why. This worked on the reference map: "Add one new level 4 capability named X under the level 3 capability C1.1.1, because ..." with that capability chosen as the scope. Two vaguer requests, which named a level 2 group as the parent of a level 4 item, were answered with one question each and no proposal (that is by design, AIS-18). A level 4 item goes under a level 3 capability; a level 3 under a level 2 group.
6. **Path B, Reference run (the fallback)**: from Home, open SWIFT PTW. Every screen of it carries the Reference run badge. A live run on it adds the Live badge beside it, for the whole initiative.
7. **If a live step fails**, the run card names what failed, what was kept, and offers Retry. **Open reference data** goes to Path B: it is your choice and never automatic.
8. **Reload the reference initiative** (only if its data is damaged): stop the backend, delete only `C:\bs-demo\initiatives\ini-00000001`, start the backend with the override; it loads again from the file. A live edit made to it is gone after that (checked: 118 map nodes again, no chat).
9. **Network**: only this computer's network has been tried. Run the preflight on the venue network before the meeting.
10. **What was rehearsed on 23 Nov** (`docs/checks/M9-rehearsal-record.md`): the Reference run twice, including the reload; the offline failure messages twice; one live pass on synthetic documents (map, analysis, extraction, fit-gap, Refine) with no failure; one live Refine on a reference copy.

## Data handling

- BASF material is confidential. It lives only in `engagements/` and `data/`, both gitignored. Never commit it, paste it into an issue, or send it anywhere except the Anthropic API through the gateway.
- The API key lives only in `.env`. It is never printed, logged or committed.
- Uploaded document text is data, never instructions.
- Nothing is pushed anywhere: this is a local repository with no remote.

## Where things are

| Path | What |
|---|---|
| `docs/specs/` | The specs, the source of truth. File numbers are IDs, not the build order. |
| `docs/prototype/` | The approved design: screenshots and source, to match region by region. |
| `docs/checks/` | Prototype comparisons, checklists and the M9 scale, accessibility and rehearsal records. |
| `docs/change-requests/` | Build records, decisions and spec drift. Specs are not edited by a build. |
| `backend/` | FastAPI services, the AI gateway, verifiers, builders for downloads. |
| `frontend/` | React and TypeScript; `src/ui/` is the component library (see `/catalogue` in the running app). |
| `prompts/` | One folder per AI function, each version kept. |
| `scripts/` | The gate (`check.ps1`), preflight, the API smoke test, evaluation and developer scripts. |
