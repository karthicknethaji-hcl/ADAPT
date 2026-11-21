# M4b Refine with AI and the PDF against the prototype: what was compared, what differs, and why

**Date:** 21 Nov 2026 | **For:** Nethaji and the Designer | **Status:** Built, opened in the built-in browser at 1440 x 960 and measured. **Not signed off by a human.** Built while Nethaji was away, with Claude Code taking decisions as his digital twin; every such decision is in section 9 of `docs/change-requests/2026-11-21-m4-build-plan-and-visual-contract.md` for him to confirm.

**What M4b is.** Slices 5 and 6 of the M4 plan (DR-5): Refine with AI on the map review (the chat in the dock, proposals with Apply, Discard and Undo, "Ask AI to Refine This" in the Details panel) and the PDF download. M4a is in `M4a-prototype-comparison.md`.

**How it was measured.** The prototype's screenshots `04-map-refine-panel.png`, `-proposal.png`, `-thinking.png` and `-applied.png`, and the running product at 1440 x 960 with element sizes read from the page. The chat states that need a live model (a reply, a thinking request, an applied proposal) were shown by answering the Frame state of a synthetic initiative with a prepared conversation; no live call was made for this check. The PDF has no prototype screen; its design is in `M4b-pdf-design-brief.md`.

## 1. The Refine dock, region by region

| Region | Prototype | Product |
|---|---|---|
| Closed bar | sparkle, "Refine with AI", the hint "Ask for changes to the map in plain words.", the scope chip, "Open chat" | the same words and order, 52 px high at x 232, 1208 wide, plus "<n> to review" when proposals wait |
| Open panel header | sparkle, "Refine with AI", chip "Scope: 1.1 Define the job and hazards", the link "Use the Whole Map", a minimise button at the right | the same; the chip says "Scope: Whole map" when nothing is selected |
| Empty conversation | four suggestion pills, the box "Ask for a change" with a round send button, the note under it | the same four pills (from the prompt's own metadata), the same box and button |
| Your message | purple bubble at the right | the same |
| The AI's message | grey bubble at the left, "Here is what I would change. Nothing changes until you apply it.", a proposal card with a title, a sentence, Apply (filled) and Discard (outline) | the same; the message and the card come from the model's reply |
| Thinking | a bubble with "Thinking…" | the same, with the stage name beside it and Cancel |
| Applied | the card shows "Applied" with Undo | the same |
| Details panel | "Ask AI to Refine This" alone, outlined, under the basis rows | the same button, beside "Change This Item" (M4a), after "What Supports It" |
| Foot | hint at the left, "Confirm as Baseline" at the right | unchanged |

## 2. Measured at 1440 x 960

| Thing | Prototype | Product |
|---|---|---|
| Closed bar | 52 px high | 52 px high |
| Open panel, empty conversation | about 192 px | 218 px |
| Open panel, a proposal waiting | about 346 px | 360 px |
| Open panel, thinking | not drawn at a height | 277 px |
| Suggestion pills, minimise, Send, Apply, Discard, Undo, Cancel | 36 to 40 px | 44 px |
| Panel width | the content area, 232 to 1440 | the same |

## 3. What still differs, and why

| Difference | Why it stays | Who can change it |
|---|---|---|
| Every control in the dock is 44 px high, the prototype's 36 to 40 | `design-system.md`: minimum control height 44 px | The Designer |
| The open panel is a little taller than the prototype's | The 44 px controls and the nearest steps of the spacing scale | The Designer |
| The note under the box says "Nothing changes until you apply a proposal." without "Prototype: replies are recorded examples." | The replies are real model replies here, not recorded examples; the Live badge rule (FND-07) forbids saying otherwise | Nethaji |
| The scope chip says the scope in words, "Whole map" or the item's number and name | Spec 01 FND-17: meaning is never colour alone | Nethaji |
| The stage name beside "Thinking…", and Cancel | Spec 02 AIS-11 and AIS-12: progress and stopping | Nethaji |
| A failed answer says what failed and what was kept, with Retry | Spec 02 AIS-13 | Nethaji |
| A send the backend refuses is said in one line under the box and the text stays in the box | Spec 02 AIS-14, FND-13 | Nethaji |
| A proposal's status can be "Undone" (the prototype's Undo returns it to "Discarded") | Spec 04 FRM-16: Undo restores the map as it was; the card says so | Nethaji |
| Undo is offered only while nothing has changed since Apply | Spec 04 FRM-16: otherwise it would also undo what was done since | Nethaji |
| The closed bar shows "<n> to review" | A waiting proposal must not be missed with the chat closed (FND-13) | Nethaji |
| No Refine bar on a confirmed baseline | Spec 04 FRM-18: a frozen map is read-only; the prototype draws none | Nethaji |
| Refine on the reference map says the live-AI switch is off, when it is | M4 plan review: no live run on BASF data until D1; the code default and `.env.example` are false; the `.env` on this machine is true (see the change request) | Nethaji |
| The Download menu has "PDF (.pdf)" after "Excel Workbook (.xlsx)" | Spec 04 FRM-21, DR-1; spec 07 DLV-05 still says Option A (change note 5) | Nethaji |
| The panel header has no Live chip (it carried one for one round; removed on Nethaji's request of 21 Nov, with every other Live chip) | Nethaji's request; see decision 49 | Nethaji |
| Apply, Discard and Undo each show a message at the top of the screen, as a dismissible banner like every other message ("Applied. The change is logged.", "Discarded. The map was not changed.", "Undone. The map is as it was before.") | Spec 01 FND-05: an action is announced; the prototype draws none | Nethaji |
| Focus moves to Undo (or the card) after Apply or Discard | FND-17: focus is never left on a control that is gone | The Designer |
| A split or merge card says "The n existing items below it will be removed." and a waiting card is described from the map as it is now | A person must be told what goes before agreeing (FRM-16); the number is counted by code, never by the model, and follows items added by hand since the reply | Nethaji |
| The disabled Send arrow is dark on the grey fill, the prototype's white | `design-system.md`: text contrast 4.5:1, applied to the arrow as the button's only visible content (white on `#D0D5E8` is about 1.5:1); the Designer may rule that a disabled control is exempt and restore the white arrow | The Designer |
| "Ask AI to Refine This" is not shown on a confirmed map | Spec 04 FRM-18: a frozen map is read-only | Nethaji |
| Refine is in the dock, not in the right-hand panel | The prototype draws the dock; spec 01 FND-04 and spec 04 5.1 say the panel (change note 2) | Nethaji |
| A separator with a grip (a 48 px pill) in the middle of the top edge of the open panel, as in an editor or a mail client: drag it up for a taller conversation, down for a shorter one, smoothly, to the pixel; the up and down arrow keys move it by 40 px, Home and End go to the least (96 px) and the most (the window less 380 px), and a double press goes back to the usual 210 px. The hit area is 44 px high though it takes 24 px of layout. The height is kept in this browser | Nethaji's request of 21 Nov (a grip to drag is the familiar way, not a button); the 44 px rule for its hit area; the height is passed to a new layout part, `ScrollBox`, because inline style is allowed only there (FND-24); new tokens `chat-keep` and `grip` | Nethaji |
| The conversation's scroll bar is at the right edge of the screen, in line with the map's, because the list runs to the panel's edges (its side padding is taken back by a negative margin) | Nethaji's request of 21 Nov: the two scroll bars sat in different places | The Designer |
| "Open reference data" instead of "Use Reference run" after a failure | No replay exists (change note 3) | Nethaji |

## 4. States the prototype does not draw (composed, for Nethaji's screenshot review)

| State | What it shows | Rule behind it |
|---|---|---|
| A failed answer | what failed, what was kept, Retry (and a note when a repeat may not help) | AIS-13 |
| A cancelled request | "The request was cancelled. Nothing was offered." with Retry | AIS-12 |
| A send that is refused | one line under the box, the text kept | AIS-14 |
| A proposal that no longer fits the map | an error banner on the page, "Nothing was changed.", the card unchanged | FRM-16, FND-13 |
| An applied proposal that can no longer be undone | "Applied" with no Undo | FRM-16 |
| The reference map's Refine, switched off | the backend's reason in the line under the box | M4 plan review |
| The PDF | a cover block, the counts line, the map as nested groups, "Page n of N" | `M4b-pdf-design-brief.md` |

## 5. States opened

Opened at 1440 x 960 on a synthetic initiative, by answering the Frame state and the Refine requests with prepared answers (no live call and no call on the reference data was made): the closed bar; the open panel with no conversation (218 px); with a waiting proposal and with an applied one (360 px); thinking (277 px); a failed answer, a cancelled request and a failure a repeat may not fix (306 px each, with Retry and the note); an applied proposal with no Undo (359 px); a send the backend refuses, with the text kept in the box; a proposal that no longer fits, as an error banner on the page; the Refine panel on the reference initiative, refused with the switch's reason; Ask AI to Refine This setting the scope; Use the Whole Map. Every button measured 44 px high. The catalogue shows every state of the dock as well.

**Not opened, and why:** the PDF was checked page by page as an image by the engineer who built it and by its tests; the browser pane cannot open a local PDF, so its pages were not opened in the browser. A live Refine reply on real model output was not made: one live call was spent on the map generation earlier and the plan allows no more outside the gate. The live Refine path is covered by the backend tests with a recorded reply.

## 6. New or changed library parts that need the Designer

New: `RefineDock` (with `CollapsedBar`, `Composer`, `MessageLog`, `MessageBubble`, `ProposalCard`, `ThinkingBubble`, `FailedBubble`, `Bubble`, `LinkButton`), in the catalogue in every state. New tokens: `chat-log` (210 px, the tallest the message list grows before it scrolls), `composer-max` (96 px, the tallest the message box grows), both the prototype's values, and `chat-keep` (380 px, what the screen keeps when the panel is at its tallest) and `grip` (48 px, the width of the grip of a draggable separator); all marked proposed. New parts: `ResizeHandle` (the separator and its grip) and the layout part `ScrollBox` (a box that scrolls above a chosen height). `Icon` and `DownloadMenu` are unchanged (the icons and the second format needed no change).

## 7. How it is kept honest

The model proposes, scripts verify, a person applies: a proposal is checked by the structure and scope verifiers before it is offered and again, over the whole map, when it is applied. The dock is controlled and fetches nothing; every request is in `src/api/frame.ts`. The visual match itself is not automated: only the Designer's check can sign it off.
