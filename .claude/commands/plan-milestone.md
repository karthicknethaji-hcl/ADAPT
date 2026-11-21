---
description: Plan one milestone from the specs and the prototype. Planning only; stops for approval.
argument-hint: <milestone id, for example M2>
---
Plan milestone $ARGUMENTS for Blueprint Studio. Do not write or change code.

1. Read CLAUDE.md, `docs/specs/README_Execution_Order.md`, `docs/specs/09_Traceability_and_Build_Plan.md`, and the specs for this milestone.
2. **Read the prototype for every screen of this milestone.** Find the screens in the map in `docs/prototype/README.md` and `docs/prototype/screens/INDEX.md`. Open each screenshot as a **layout reference** (regions, order, column structure, sizes), not only for its text, and read the matching markup and CSS in `docs/prototype/Blueprint_Studio_prototype.dc.html` for values. Do not skip a screen because the spec describes it in words.
3. State the sources you used and anything missing.
4. List contradictions, gaps and unknowns in the specs that affect this milestone.
5. **Write the visual contract**, one table per screen: each region of the prototype in order, the component that will draw it (existing, or new with its catalogue entry), and every place you would differ from the prototype with the spec ID or rule that forces it (see `.claude/rules/design-system.md`). Do not plan a stand-in for anything the prototype draws. A difference with no rule behind it is not proposed; it is a question.
6. Propose: files to create or change, interfaces, data shapes, tests (naming the story IDs), risks, and what you will deliberately not build.
7. List the questions you need answered, at most three, each with a recommended default. Visual differences are never settled by a default: list them one by one in the contract.
8. Stop and wait for my approval. The visual contract is part of what I approve.
