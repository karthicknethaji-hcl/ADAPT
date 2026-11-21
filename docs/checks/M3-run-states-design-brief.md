# Design brief: how a run looks when it is not simply running

**For:** the Designer and Nethaji | **Date:** 21 Nov 2026 | **Status:** The states below are **proposed, not approved**. They are built and shown in the catalogue (`/catalogue`, the RunCard entry) so they can be judged on screen. Nothing in M4 onward should build on them until they are approved or changed.

## The user and the moment

A consultant has pressed Generate or Analyse and is watching a run that calls a model and checks what comes back. It takes seconds to minutes. They are in a meeting or about to be. The one thing they cannot afford is to be unsure whether what they see is **a live run, a replay, finished or still going**. Spec 02 and the project rules make this the product's central promise: the model proposes, scripts verify, nothing partial is shown as complete.

## What the prototype already settles

One state: **running**. A card at most 720 px wide, a title, one line, the named stages (Done, In progress, Waiting), and Cancel. The product builds that exactly (`docs/checks/M3-prototype-comparison.md`).

## What the prototype does not draw, and what is proposed

| State | When | Proposed look | Why |
|---|---|---|---|
| Cancelling | the user chose Cancel, and the run has not stopped yet | the Cancel button stays, disabled, reading "Cancelling…", with one small line saying it stops at the next safe point | A request already sent to the model cannot be recalled, so Cancel can take up to a minute or two. Pressing a button and seeing nothing is the failure to avoid |
| Failed | an API error, a timeout, a reply that did not fit | the same card: stages kept, the failed one with a red cross, the ones after it "Not run"; an error banner under the list naming **what failed and what was kept**; **Retry** (every failure offers it, AIS-13; one a repeat may not fix says so beside it) and **Open reference data** | AIS-13. The consultant needs the cause, the loss and the next step in one place |
| Partial | the user stopped it after some units were verified | a warning banner: "Stopped by you: this result is partial", and what was kept | AIS-12: nothing partial is shown as complete |
| Cancelled | stopped, nothing kept | an information banner: "Stopped by you. Nothing was kept." | |
| Completed with a warning | it finished, with something worth saying | the card as running, with the warning in a banner, for example "Every unit was rejected, so none was kept." | Spec 02 section 4.6 |
| Counts | any run that counts units | one line under the list: Proposed, Verified, Rejected; a count not yet known reads "Not recorded" | AIS-11, FND-06 |
| Badge | always | **Live** or **Reference run**, at the right of the title | FND-07: a replay is never mistaken for a live run |

## Laws and rules applied

- **Honest state (the project's central rule):** the badge, the line (a live run never says "Replaying a recorded run"), and counts that say "Not recorded" before they are known.
- **Visibility of system status:** every stage has a word; a failed stage says Failed; stages that did not run say Not run, never Waiting.
- **Meaning is never colour alone (WCAG 1.4.1):** a failed stage has a cross and the word Failed; a stopped stage has a dashed edge and the word Stopped.
- **Error recovery:** an error says what failed, what was kept, and offers Retry (AIS-13). A failure a repeat may not fix, such as a rejected key, still offers it and adds "A repeat may fail the same way until the cause is fixed."
- **Fitts and the 44 px rule:** every control is 44 px high.

## What is faked

Nothing is faked. The card takes plain props (title, mode, status, stages, counts, error, warnings). The backend's run record has the same facts, but no frontend code turns one into the other yet: that mapper, and the client that reads the record, are built with the first screen that shows a run (M4). The catalogue's examples are synthetic.

## Questions for you

1. **Where does the badge go?** Proposed: at the right of the title. The prototype draws none.
2. **Where do the counts go?** Proposed: one line under the list. The prototype draws none.
3. **Is the failure composition right?** A banner inside the card, under the list, with Retry and Open reference data. An alternative is to replace the list with the banner. The list is kept so the consultant can see which stage failed.
4. **"Open reference data" or another word?** It opens the loaded SWIFT PTW data. It is not a replay, so it is not worded "Use Reference run" (Nethaji, 21 Nov).
5. **Should "Not run" and "Waiting" look different?** Proposed: the same marker, different words.

## What is not decided here

Whether a replay of a recorded run is offered after a failure, and which recording it plays (M3 builds the replay mechanism and tests it with synthetic recordings; nothing from BASF is recorded). That is Nethaji's decision with M4.
