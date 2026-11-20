---
description: Run the checks and both reviewers for a milestone, then summarise.
argument-hint: <milestone id, for example M2>
---
Close out milestone $ARGUMENTS.

1. Run `scripts/check.ps1` and report the result. If it fails, stop and list the failures.
2. Run the `code-reviewer` subagent on the working-tree diff.
3. Run the `spec-conformance` subagent for this milestone.
4. Summarise: checks, review findings by severity, conformance table, open items, and anything you decided that a spec did not.
5. Do not fix anything yet. Ask me which findings to fix.
