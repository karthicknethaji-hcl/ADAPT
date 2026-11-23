# Module-by-state matrix (M9, generated)

Spec 01 section 5.4 asks every module to define: Empty, Loading, Partial, Error, Rejected, Stale, Approved, and the Reference run or Live badge. Each cell is the number of mentions of the state, by plain words, in that module's screen tests; **0** means no test text names it (then it is a gap to fill or to explain). **n/a** is a state the module does not have, with the reason below. The last columns are the axe checks and the test files. Words are matched, so a count shows a test is aimed at a state, not that it is covered.

| Module | Empty | Loading | Partial | Error | Rejected | Stale | Approved | Badge | axe checks | Test files |
|---|---|---|---|---|---|---|---|---|---|---|
| Home | 36 | 24 | 5 | 50 | 4 | n/a | 14 | 11 | 5 | 3 |
| Initiative | 8 | 5 | n/a | 22 | 2 | n/a | n/a | 17 | 6 | 2 |
| Frame | 50 | 41 | 37 | 129 | 4 | 11 | 166 | 48 | 7 | 4 |
| Discover | 87 | 101 | 37 | 180 | 47 | 12 | 248 | 78 | 26 | 10 |
| Design | 33 | 42 | 30 | 81 | 11 | 6 | 54 | 23 | 10 | 3 |
| Overview | 3 | 3 | 2 | 6 | 1 | n/a | 5 | 3 | 1 | 1 |
| Deliverables | 5 | 1 | 9 | 2 | n/a | 7 | 4 | 13 | 1 | 1 |
| Decide and Deliver | 3 | n/a | n/a | n/a | n/a | n/a | n/a | 7 | 2 | 1 |

**n/a**, with the reason:

- Decide and Deliver / Rejected: a stub screen: it holds no units and starts no run
- Decide and Deliver / Stale: a stub screen: it holds no units and starts no run
- Decide and Deliver / Partial: a stub screen: it holds no units and starts no run
- Decide and Deliver / Approved: a stub screen: it holds no units and starts no run
- Decide and Deliver / Loading: a stub screen: it holds no units and starts no run
- Decide and Deliver / Error: a stub screen: it reads the initiative like every screen
- Home / Rejected: Home holds initiatives, not units
- Home / Stale: Home holds initiatives, not units
- Home / Partial: an initiative that could not be fully loaded is its partial state
- Initiative / Rejected: the route holds no units
- Initiative / Stale: the route holds no units
- Initiative / Approved: the route holds no units
- Initiative / Partial: the route only resolves an initiative and opens a screen
- Overview / Rejected: the Overview shows counts and the next action, not units
- Overview / Stale: the Overview reads each phase's state; staleness shows where it is held
- Deliverables / Rejected: a row is a deliverable, not a unit

**Cells with no test text naming the state and no note:** 
none.
