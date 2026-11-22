# M6 Discover fixes: build record, decisions and open items

Branch `m6-discover-fixes` (from master), 23 Nov 2026. Raised by Nethaji on 22 Nov 2026 from four screenshots. He delegated product decisions for this run ("choose the most conservative, reversible option, and log it") and confirmed BASF data use for it. Every decision below is one of those.

## What was asked, and what was done

| # | Ask | Done | IDs |
|---|---|---|---|
| 1 | The "not extracted" note on Gaps and Questions is a toast that can be dismissed, hides after 10 s, and is not brought back | A warning toast through the existing Toast; remembered per initiative in the browser | FND-05, DIS-34 |
| 2 | Roles and RACI, Matrix: the Step column does not stay frozen | The corner "Step" cell sat on the same layer as the fixed Step cells, which come later in the page and painted over it. The corner is now one layer higher (token `--z-sticky-corner`) | DIS-21, FND-22 |
| 3 | Rules and Conflicts: wasted space; the filters in one line; the count next to the heading | Filters in the card header with the view switch and search; "n of N rules" beside the Rules heading; the table starts 315 px from the top | DIS-44 |
| 4 | Send rules to Fit-Gap in bulk; show whether a rule was sent | A tick column, select-all over the shown rules, "Send Selected to Requirements" with a confirm, a Requirement column ("Sent: REQ-n" or "Not sent"); a backend route that sends many rules in one save | DIS-28, DSV-16 |
| 5 | Rule quality: fragments are not rules; improve the prompt and use a live call | `p08.extract_rules` v2 (active), a new check `statement_is_complete_rule`, joined-unit support in two checks; a dev comparison script; a live comparison on 192 units | AIS-07, AIS-08, AIS-13, DIS-27, DIS-43 |

"Send to Fit-Gap" in the product is **Send to Requirements** (DIS-28): it makes one requirement per rule, and the Design Fit-Gap run reads those requirements. Sending does not start a Fit-Gap run.

## The live comparison (rule extraction)

Same units, same checks, the real gateway. Scratch script `scripts/dev/compare_rules_prompt.py`; full replies in `data/reports/` (gitignored, holds client words). 12 of the 54 batches of 16 units, every fourth batch (192 of 856 As-Is units). Cost shows "Not recorded" (no price table). The stored 568 rules were not touched.

| | v1 | v2 |
|---|---|---|
| Rules proposed | 138 | 97 |
| Units listed as not a rule | 62 | 88 |
| Rejected by the checks | 21 (15 fragments, 6 actor) | 4 (actor) |
| Flagged for review (starts in lower case) | 25 | 5 |
| Kept with a crude fault (no obligation word, lower case, under 5 words) | 63 of 117 (54%) | 34 of 93 (37%) |
| Kept rules built from more than one unit | 2 | 4 |
| Units left unaccounted | 0 | 0 |

The fault count is a crude word test: most of what v2 still shows is a short imperative that is a real rule ("Declare his fitness in writing …"). The clear fragments are the difference: v1 kept lead-ins with no list items, labels such as "Valid on Date", and statements cut with an ellipsis; v2 kept none, and joined each lead-in to its list items.

A first run (6 batches) found a flaw in my own check: v2 joined a lead-in to each list item exactly as asked, and `condition_in_unit` rejected all six because the condition ran across two units. That is why a condition may now run across neighbouring joined units.

What the diagnosis of the 568 stored rules showed (counts only): 386 had a crude fault; 446 were exactly one evidence unit; of the faulty ones about 293 came from a unit that was itself a fragment (headings, field labels, half sentences) and about 93 were the model clipping a longer clean unit.

## Decisions taken (each reversible)

| # | Decision | Why it is the conservative choice |
|---|---|---|
| D1 | The toast is amber (warning), and once shown it is remembered per initiative in this browser's local storage, with an in-memory fallback | The note is a caution, not a confirmation; "once" is what was asked |
| D2 | A new token `--z-sticky-corner` (3) rather than a raw number | The style check forbids raw z-indexes; the token is marked proposed like the others |
| D3 | The embedded filter bar uses the compact select width and a search box that gives way; with the Details panel open the header is two rows | One more row there is what the screen did before; no attempt to hide it |
| D4 | The send always asks for a confirm (even for one rule); ticks survive a change of filter and the confirm and the count say how many are hidden; ticked rules are sent in table order; a rule already sent is skipped, not an error | A send makes records and is not undone from this screen |
| D5 | The bulk route saves everything in one write; an unknown rule id refuses the whole request (404) and sends nothing; at most 5000 ids | No half-done send |
| D6 | `statement_is_complete_rule` rejects: a leading or trailing ellipsis (also in brackets), a trailing colon or comma, a statement under 3 words, a statement that ends on a connecting word such as "whenever" (read as written, so "Annex A" is fine); a statement that starts in lower case is only flagged for review. It runs on every extraction, whichever prompt version made the reply | Rejected, not repaired (non-negotiable 3); doubtful shapes go to a person. `MIN_RULE_WORDS` is one constant if "No smoking" style two-word rules matter |
| D7 | A statement may be several whole cited units joined in order, with no ellipsis, only when they are neighbours in one source and at most four; the stored evidence quote of such a rule is the quotes of all its units; its source and location are the first unit's | No sentence is accepted that the source did not write |
| D8 | `p08.extract_rules` v2 is active in `prompts/registry.json`; v1 stays on disk; the schema is unchanged | One line to go back. v2 changes the text only |
| D9 | The 568 stored rules are left as they are | Nethaji's instruction. Re-extraction would also give new rule ids (they come from the batch position) and orphan the requirement ids already sent |
| D10 | CLAUDE.md rule 5a now lets Claude write prompts as new versions | Nethaji's instruction; to be committed on its own |
| D11 | The running backend was not restarted; it still lacks the bulk route | It is his process; the bulk-send screen needs a restart to work end to end |

## Differences from the prototype

See `docs/checks/M6-discover-fixes-prototype-comparison.md`. Not opened live: the toast, the confirm dialog and the sent state after a send (backend restart); they are covered by tests.

## Open items for Nethaji

1. **Restart the backend** (`..\.venv\Scripts\python.exe -m app` in `backend/`) so the bulk route exists; then open the Rules view and send two rules once.
2. **Specs to amend (I do not edit specs):**
   - DIS-28 names a bulk action "Send all Must-Have" [P]; what was built is "Send Selected" with select-all over the filtered rows. The D5 definition of ready still says "Not ready".
   - DIS-44 says the filters are in the Fit-Gap style; Rules and Conflicts now has none of its own.
   - Spec 05 section 5.1 "no new component is proposed" is no longer true (tick column, embedded filter bar, one token).
   - Spec 05 section 5.4 says the filters are limited to Stated Only and Needs Review.
   - Spec 02 section 4.3: the verifier list lacks `statement_is_complete_rule`, and the quote check now also accepts whole neighbouring units joined without an ellipsis.
3. **Designer approval** for the tick column, the Requirement column and the embedded filter bar (differences 2, 5, 6 in the comparison).
4. **Missing-role explanation.** Once the toast has gone, nothing on screen says why no Role Gap or Role Conflict item is listed. Asked for as a one-time toast, so left. A quiet standing line beside the filter would fix it; your call.
5. **Re-extract rules** when you want the v2 result in the product: it replaces the 568 and orphans their requirement ids. A bad batch boundary can still lose a sentence (batches are 16 units with no overlap); overlapping by two units would fix that.
6. Whether two-word rules ("No smoking") should be allowed (D6).

## Sources used, what is missing, assumptions

- **Sources:** Nethaji's four screenshots and notes (22 Nov); `BASF_PTW_WS1_Prompt_Library_v0.1.md` (P5 rules definition; v1 was already adapted from it, and it has no completeness rule, so it did not fix the problem); specs 01, 02, 05; the stored initiative (read-only); the live model through the gateway.
- **Missing:** a live look at the toast, confirm dialog and post-send state; Designer review; any run on a second initiative; a price table (cost "Not recorded").
- **Assumptions:** "send to Fit-Gap" means Send to Requirements; the ticks the screenshot marked were where checkboxes should go.
