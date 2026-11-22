# The Process Map: the v0.8 reference against the first live run of the product

**Date:** 22 Nov 2026 | **Compared:** the reference initiative (the v0.8 file, shown as recorded) and the live initiative "Permit-to-work discovery" (the 1A deck, S1, and two 1B forms, run 0012, prompt `p03.extract_steps` version 2, model claude-haiku-5-5). Counts, ids and page numbers only: this file is committed and holds no BASF text.

## 1. The two maps side by side

| | v0.8 reference | Live run |
|---|---|---|
| Steps | 90 (CW 29, HW 31, CS 30) | 31 (10 with no variant, 7 per variant) |
| Flows | 77, as recorded | 27 (all Inferred, from page order) |
| Lanes | 6 to 7 per variant, from the workflow slide | 3 kept of 8 proposed (5 rejected) |
| Steps with a role | 84 of 90 | 3 of 31 |
| Stages | 6, named in the workflow slide | 6, named by the model (HCLTech labels, Inferred) |
| Handovers | 25 | 0 (no roles to change between) |
| Steps that start Stage 1 of a variant | 5 per variant | 0 |
| Source pages of the steps | 1A slide 24 gives 45 of 90; slide 78 gives 9; 13 other slides and the two permit forms give 36 | steps come from pages 10, 19, 26, 47 to 49, 67 to 69, 87 to 89 |

## 2. Why the live map differs

1. **Slide 24 and the other diagram slides are never read.** Slide 24 ("the general process flow") has 107 characters of text (the slide banner and its title) and the flow itself is a picture. The product classifies a page as "text" when its text layer has 20 or more characters (rule R4), so slide 24 was read as text and produced **0 units**. 45 of the 90 reference steps, and the whole of Stage 1 ("Work request"), exist only on that slide. The same holds for the picture slides 78, 79 and 97 to 102 (little text, a large picture) and for form slides such as 35 to 37 and 57 and 58. The reading summary says "103 as text, 0 from images", which is wrong for these pages. This is the open item R4 / V9 that was reported on 21 Nov.
2. **Five of eight lanes were rejected by a check.** The stages-and-lanes reply named Receiving Authority, Permit Issuing Supervisor, Job Coordinator, Stand-by Person and Fire Watcher. The check `lane_name_is_substring_of_a_cited_unit` rejected them because the units the model cited do not contain the role's name (they describe an action; the role is implied by the slide). So the steps call received 3 lanes and put 28 of 31 steps in "Role not stated in source". The same call kept Receiving Authority in the earlier run (run 0011), so the outcome is not stable from run to run.
3. **Few steps were made from the units.** 852 verified units, of which 48 are of kind step, gave 31 steps. The earlier run on the old prompt gave 44. The model listed a few units it did not place; it did not account for the rest.
4. **Variants appear only on the form pages.** Steps carry a variant only on pages 47 to 49, 67 to 69 and 87 to 89. The shared process (pages 10 to 26) has no variant, so a variant's map starts at "Receive and brief the work" (Stage 4). In v0.8 each variant has the shared Stage 1 to 3 steps.
5. **The inferred flows follow page order.** Version 2 of the step prompt did what it was asked: all 27 order entries are Inferred, within one page or from one stage to the next. Page order is not process order for a cycle or a loose list of actions (for example a re-evaluate step listed first), so these flows are guesses and are marked "Order inferred".

## 3. Did the prompt change cause it?

No. The missing Stage 1 and the missing requester step come from point 1 (no units from slide 24), which is independent of the step prompt. The lane loss is point 2 (stages-and-lanes prompt and its check). The prompt update added flows that did not exist before (1 flow became 27); it did not remove steps. The step count (44, then 31) varies with the model's answer, which was a smaller model on both runs; the Sonnet run never got as far as steps on this deck, so the two models cannot be compared on it.

## 4. Proposed fixes, in order of effect

1. **Read picture slides from the image.** A page whose text layer is sparse and that carries a large picture beyond the slide background is read from its image (prompt `p02.transcribe_page`, already built). A rule that fits this deck: fewer than 350 characters of text and pictures beyond the background covering at least 0.4 of the page. It selects 24, 35 to 37, 57, 58, 78, 79, 83, 97 to 102 and a few title or divider pages (1, 52, 95), about 20 pages. This needs Nethaji's decision on R4 (the threshold is now 20 characters and was not tuned).
2. **Lane rule.** Make the lane check ask again, with the reason, instead of silently rejecting, and tighten the stages-and-lanes prompt (a new version) so a lane cites units whose quote names the role (there are 72 role_statement units) and uses the words the source writes. Or accept a lane named by the form's own heading.
3. **Coverage of step units.** Ask the step call to account for every unit of kind step (version 2 asks; nothing checks it). A verifier could list unplaced step units on screen.
4. **Handle a cycle.** Do not infer an order for steps of a loop diagram; leave them unplaced for a person.

Nothing in section 4 is built.
