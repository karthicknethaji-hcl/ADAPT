---
description: Run the checks, the fidelity comparison and both reviewers for a milestone, then summarise.
argument-hint: <milestone id, for example M2>
---
Close out milestone $ARGUMENTS.

1. Run `scripts/check.ps1` and report the result. If it fails, stop and list the failures.
2. **Fidelity to the prototype (you do this; no reviewer can).** Start the backend and the frontend as CLAUDE.md says (use a throwaway data folder and your own ports if mine are in use, and stop what you started). Open **every screen of this milestone** in the built-in browser at **1440 x 960**, in each state the prototype has a screenshot for, **and then in every state it has none for**: open every menu, dialog, popover, expandable row, inline form and error or empty state, in **every view** (a menu in the List view is not the menu in the Cards view), at the edge of the window as well as in the middle, with one row and with many. The prototype's screenshots are the minimum to compare against, not the whole set of things to look at. For each, compare region by region with its prototype screenshot (`docs/prototype/screens/`), and **measure** sizes from the page with JavaScript against the prototype's CSS values (type sizes, heights, widths, gaps, column ratio). Write `docs/checks/$ARGUMENTS-prototype-comparison.md`: regions, measured values, and every remaining difference with the spec ID or rule that forces it. A difference with no reason is a **Major** finding, and so is a region the prototype draws that the screen does not. If a screen cannot be opened, say so; the milestone is then not done.
3. Run the `code-reviewer` subagent on the working-tree diff.
4. Run the `spec-conformance` subagent for this milestone.
5. Summarise: checks, the fidelity result (what matched, what differs and why), review findings by severity, conformance table, open items, and anything you decided that a spec did not.
6. Do not fix anything yet. Ask me which findings to fix.
