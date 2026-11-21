# Change request: live AI on the reference data, and the spec change notes that M4 leaves for Nethaji

**Date:** 21 Nov 2026 | **Raised by:** Claude Code, during the M4 close-out | **For:** Nethaji | **Status:** Open. Specs are not edited by Claude Code; each item says what the code does now and what would change if you decide otherwise.

## 1. Live AI on the reference data (spec 10 REF-09 and R4, against the M4 plan review)

**The contradiction.** Spec 10 REF-09 and story R4 say the reference initiative can be refined by a live run: the loaded records stay as they are and a change is an edit on top. The M4 plan review (the decision on D1) says no live run on BASF data until D1 is recorded. `.env.example` set `LIVE_AI_ON_REFERENCE_DATA=true`, so a setup copied from it would have allowed the run.

**What the code does now.** When `LIVE_AI_ON_REFERENCE_DATA` is false, Refine and Generate on the reference initiative are refused with "Live AI on the reference data is switched off..." and nothing is sent. `.env.example` now says `false`, with a comment that it stays false until D1 is recorded. **Your own `.env` was not read or changed by Claude Code.** One of the reviewers saw, while checking, that the value in it on this machine is `true`: so here a live Refine or Generate on the reference initiative is allowed, and its text (BASF material) would go to the Anthropic API through the gateway, which the rules permit but the M4 plan review says to wait for D1 for. No live run on that data was made during the build, and the check of the refused state in the browser answered the request with a prepared reply instead of sending it. The loaded records are never changed by anything in M4 (R4 is proven by a digest in the golden test); the first change copies the map.

**Decision needed.** Record D1 (live AI on the BASF data: yes or no, and with what handling). Until then, set `LIVE_AI_ON_REFERENCE_DATA=false` in your `.env`. If D1 is yes, set it true; no code changes. If no, REF-09 and R4 should say the reference initiative is refined only on recorded replies.

## 2. The badge on a map that holds live content (FND-07, non-negotiable 4)

**Built.** The Refine panel carries the **Live** badge in its header, because every reply in it is made by a live model call. A supplied map shows no badge until a live Refine run has added items to it; then its header says **Live**. The reference initiative keeps **Reference run** for the loaded map, and its Refine panel still says **Live** for the replies, so both are true at once on that screen. If you would rather the reference header said both, or the panel said nothing on that screen, say so.

## 3. Spec change notes (code and comparison follow the left side; the spec says the right side)

| # | The product does | The spec says | Where |
|---|---|---|---|
| 1 | The right-hand panel's name is "Details of the selected item" | "Evidence panel" (spec 01 FND-04, FND-09; spec 04 FRM-15, F4) | M1 built and the Designer reviewed the word |
| 2 | Refine with AI is in the dock at the bottom of the screen, as the prototype draws it | In the right-hand panel (spec 01 FND-04; spec 04 5.1) | `M4b-prototype-comparison.md` |
| 3 | After a failed generation or a failed Refine the person can "Open reference data"; no replay exists | "Use Reference run" (spec 04 5.6, AIS-14) | `GenerateStage.tsx`, plan section 8 |
| 4 | A node Refine changed has status Refined and provenance Edited | Spec 02 A5 says "Edited"; spec 04 FRM-16 says "Refined" | `refine.py` follows 04 |
| 5 | The Download menu has two formats, Excel and PDF, from M4 on | Spec 07 DLV-05 and 5.3 still say Option A (Excel only) | DR-1 |
| 6 | A supplied map is exempt from the "why" and duplicate-name checks (stand-in values for the check only; nothing stored) | Silent | `tree.verifier_nodes`, decision 3 of the plan |
| 7 | Home opens an initiative with a map at the Overview, which is a stub until M8 | HOM-09 says Overview | decision 25 of the plan |

## 4. Prompts (not changed by Claude Code, rule 5a)

- `p12.refine_map` v2 should name `forbidden_terms` in its meta; the product's default list applies until it does.
- `p04` names `parent_exists_one_level_up` and `p12.refine_map` names `parents_exist_one_level_up`: one check, two names. The registry accepts both.
- `p12.refine_map` v1 is untested on a live model: its quality is unknown until D1 and a live run on synthetic input.
- `p04.generate_capability_map`: two live runs failed on the model's own slips, not on the product. One reply had `"parent_id": "1.1,"` (a stray comma) on one of 112 items; another named the excluded term "big rocks" in a note while saying it left it out. The product now asks again, up to three times, and never repairs a reply. A prompt v2 could tell the model to keep `parent_id` to digits and dots and to keep its notes free of the excluded terms; that is yours to write (rule 5a).
