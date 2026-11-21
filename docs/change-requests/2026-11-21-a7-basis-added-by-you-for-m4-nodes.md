# Change request: stored basis "Added by you" and what it means for M4 nodes

**Date:** 21 Nov 2026 | **Raised by:** Claude Code, from Nethaji's M5 revision 2 instruction A7 | **Status:** Proposal for the M4 part. The M5 part is approved.

## What is approved (M5)
- `Basis` gains a stored value, "Added by you", allowed only on a unit whose `origin` is `manual` (the same pattern as M2 decision D1, which allowed "Not recorded" only on `reference_import` units). It is shown as "Added by You" (spec 05 DIS-25). It amends principle 6, as Nethaji names it, and he records that.
- It applies to flows and steps a person adds in M5. Confidence stays labelled rule-derived (`confidence_source: "rule"`).
- Built in M5a slice 2 with the `Unit` validator change and tests: accepted on a manual unit, refused on a live or imported unit, refused by a write that revalidates.

## What is proposed (M4 nodes), not yet done
- M4 decision 3 gave a person-added map node "basis Stated, provenance Manual". No spec defines "Stated, meaning stated by the person"; the evidence rules define Stated as "the source says it". Decision 3 was taken in Nethaji's absence and is unconfirmed (A8, row 3).
- Proposal: a person-added node gets basis "Added by you", with the Details wording it already has ("Added by you. Not from your documents."). Nodes are structural records, not `Unit`s (DR-2), so the change is to the node model, the Details panel, the Excel and PDF "Basis" cell, and the stored-record migration for maps already written (a read-time mapping, with no rewrite of stored files).
- Tests to add with it: a node added by a person reads "Added by you" on screen and in both downloads; a generated or supplied node never carries it; an old stored map with "Stated" on an added node still reads correctly.
- Nothing of M4's behaviour changes until Nethaji approves this part.
