# M9 scale check

**Date:** 23 Nov 2026 | **Machine:** this laptop (Windows 11, the app, the Vite server and the tests all running at once) | **Data:** the two initiatives in `data/` (the SWIFT PTW reference: 90 steps, 24 roles, 111 RACI rows, 336 units; the live "Permit-to-work discovery": 568 rules, 908 units, 20 roles, 17 rows), and synthetic initiatives made by `scripts/dev/seed_scale_initiative.py` (up to three times the reference size, and 201 small ones for Home).

**Budgets are engineering budgets, labelled [P], not requirements.** They are the budgets of the M9 brief: a read route under 1 s; matrix first render under 1 s; select, filter and Review Next under 200 ms; Download All under 30 s; one tab stop through the matrix. Swimlane: measured and reported, with no budget. Timings are of this computer. They say nothing about the venue's.

How the browser numbers were taken: the built-in browser, 1440 x 960 (and 1280 x 720 where said), `javascript_tool`, timers and a `MutationObserver` (not animation frames: the pane is hidden, which throttles frames and made the first attempt read about 1 s too slow). "To layout" forces a layout after the DOM changed. The **production build** (`npm run build`, served by `vite preview`) and the **development server** (`npm run dev`, React in development mode) are both given: the dev server is slower and is what the runbook has used so far.

## 1. A budget failure found and fixed (no visible change)

Before the fix, read routes of the M8 screens were over 1 s on both initiatives. Browser `fetch` of the API, three reads, in ms:

| Route | Reference, before | Live, before |
|---|---|---|
| overview | 2035 | 1943 |
| deliverables | 2431 | 1961 |
| decide | 591 | 548 |
| deliver | 508 | 419 |
| discover/roles | 589 | 528 |
| discover/gaps | 515 | 572 |
| all others (frame, discover, design, coverage) | 109 to 265 | 154 to 417 |

Cause, measured with a profiler on a copy of the data: one Overview read made about 450 file reads and 600 path checks; on Windows each path check (`Path.resolve`) costs about a millisecond and the same file was read and parsed again and again. Three changes, none visible:

1. `repository/paths.py`: each path is resolved once, not two or three times; the answer is kept for 5 seconds (the path check is about a link inside the data folder; the identifiers are already checked).
2. `repository/json_store.py`: a parsed, validated, frozen unit list or initiative record is reused while its file has the same modified time, size and file index, and only when the file is more than 2 seconds old; a write drops the entry. 9 tests (`test_repository_cache.py`).
3. `RolesTab.tsx`: the matrix looked up each of its about 2,700 cells by searching the rows and the roles; it now uses maps built once per read. Same words, same cells.

After, the same reads on the same data (browser `fetch`, three reads, ms): reference overview 111/89/92, deliverables 101/110/111, decide 41/39/56, deliver 26/25/25, roles 47/45/49, gaps 40/41/38; live overview 316/213/231, deliverables 207/275/236, decide 77/64/67, roles 86/81/100, gaps 86/116/57; Home with 2 initiatives 41. **Every read route is under 1 s: budget met.**

## 2. Backend, on synthetic data at three times the reference size (`pytest -m scale`)

72 roles, 333 RACI rows, 1,704 rules, 1,008 evidence units, 300 requirements. Best of three reads, each route under 1 s (frame, discover, roles, coverage, gaps, design, overview, deliverables, decide, deliver): **met** (3 runs of the suite in a row passed). Home with 201 initiatives under 1 s: **met**. Download All at three times the size under 30 s: **met** (1.6 s at one times the size in the test, 1.5 s measured through the browser on the real initiatives).

## 3. Screens, production build, 1440 x 960

| What | Measured | Budget [P] | Met |
|---|---|---|---|
| Roles and RACI, tab click to 111 rows in the page (includes the read) | 462 ms | 1 s | yes |
| Select a cell, click to layout done | 57 to 106 ms | 200 ms | yes |
| Needs Review on or off | 41 to 51 ms | 200 ms | yes |
| Review Next | 60 to 86 ms | 200 ms | yes |
| Tab stops through the matrix | 1 of 2,799 buttons | 1 | yes |
| Rules and Conflicts, 568 rules (live initiative), first render | 131 ms; 568 rows in the page; scroll height 45,650 px | n/a | no windowing needed |
| Rules search | 34 ms (58 rows left) | 200 ms | yes |
| Roles tab of the live initiative, first render | 321 ms | 1 s | yes |
| Home with 202 initiatives: read / List view / search | 241 ms / 125 ms / 26 ms | 1 s / 200 ms / 200 ms | yes |
| Home DOM size | 8,802 nodes (cards), 6,999 (list) | n/a | reported |

## 4. Screens, development server, 1440 x 960

| What | Measured | Budget [P] | Met |
|---|---|---|---|
| Roles and RACI first render (includes the read) | 760 ms | 1 s | yes |
| Select a cell, click to layout done | 184 to 277 ms (commit alone 59 to 153 ms) | 200 ms | **at the edge: 2 of 4 over** |

The development build of React is several times slower than the production build; the same action takes 57 to 106 ms in production. **If the demo runs on `npm run dev`, a cell select can take about a quarter of a second on the 111 x 24 matrix.** The runbook in `README.md` says so and gives the production way (`npm run build`, then `vite preview --port 5173 --strictPort`, which keeps the origin the backend allows). I did not split the matrix rows into separately rendered parts to bring the development figure under 200 ms: that is a larger change to the component and the production figure already meets the budget.

## 5. 1280 x 720

Roles and RACI, production build: first render 222 ms; the matrix window is 983 x 247 px with no panel, and **603 x 203 px with the Details panel open** (about three rows). No horizontal page scroll in either case; Review Next stays inside the window. This is the question the M6a record left for the Designer ("the matrix window at 1280 x 720 with the panel open"). It is unchanged and still open: it is a layout question, not a speed one.

## 6. Swimlane at 90 steps (reference, 1440 x 960, production build)

The Process Map of the reference: 90 steps, 24 lanes. The scrolling canvas is 1,386 x 5,162 px in a 1,135 x 543 px window; 544 flow paths are drawn; no step card has text under 12 px. **Known limitation, carried from the M5a checkpoint and not changed here** (the brief: report it, do not change the layout algorithm): with the backward flows drawn, lines can run through step labels (M5a measured 36 of 90 cards crossed on synthetic data in one band, 5 in bands). I did not re-run the geometric label test on the real data: the C1 criterion is Nethaji's to judge from the M5a numbers. The swimlane is also where axe cannot decide colour contrast (section "Accessibility check", incomplete results): the flow lines are drawn over the cards.

## 7. What this does not show

- Another computer, the venue network, or a cold start of the backend with a large data folder.
- A synthetic initiative opened in the browser at three times the size: the generator writes the stored units and records the read routes need, but not a finished Discover analysis, so the Discover screens do not open on it. The browser numbers above are the real initiatives at their real size, and the 568-rule count is the live initiative's own.
- Two things earlier records listed for M9 and left alone because no budget failed: the chat file keeps a copy of every unit of the kind on each Apply; Home re-reads each initiative's facts per Home build. Home with 202 initiatives read in 241 ms.

## 8. After the review fixes and the rulings (final code, 23 Nov)

Changes since the measurements above: the read cache evicts the oldest entry and hands out copies (a unit's lists and dicts were shared between readers; review finding), the 5 s path memo was **removed as ruled**, which pushed the live Overview to 2.0 s (over the 1 s budget), so a **1 s memo was restored as ruled**; the Overview and Decide read the Home index entry instead of rebuilding it; Home, Overview and Deliverables use one open-item count function (the Overview now also builds it). Final numbers, in-process on a copy of the real data, three reads each (ms):

| Screen read | Reference | Live initiative |
|---|---|---|
| Overview | 302 to 553 | 719 to 763 |
| Deliverables | 410 to 465 | 673 to 728 |
| Decide | 41 to 52 | 56 to 64 |
| Deliver | 79 to 151 | 93 to 108 |

All under the 1 s budget [P]. Copies on each read cost about 20 ms for the 908 evidence units; pydantic's own deep copy was 1.7 s of one Overview read (profiled), so the containers are copied by hand.

**Path B on the production preview with the final code** (a clean folder holding only the reference initiative, `vite preview --port 5173`, 1440 x 960): Roles and RACI first render 502 ms (includes the read); select a cell 98 to 182 ms (the first of four includes warming up); reads over HTTP: Overview 396, Deliverables 503, roles 348 ms on a cold folder; 1 tab stop of 2,799 buttons. Fit-gap chips: one row (44 px) at 1440 and at 1280, two rows at 720 (200% zoom), the right-most chip inside the screen.
