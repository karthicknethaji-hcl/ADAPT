# 03 Home and Initiatives Spec: Blueprint Studio

**Version:** 0.1 draft for review | **Date:** 20 Nov 2026 | **Owner:** Nethaji | **Status:** Not approved

**Labels:** [F] fact from a named source | [P] proposal | [U] unknown

**Numbering:** the file number is an ID, not the build order. The order to read and build in is in `README_Execution_Order.md` (and 09, section 4.1).

**Depends on:** `01_Foundation_Spec.md` v0.2 (shell, tokens, badges, states, persistence). This spec adds only what is specific to Home.

## 0. Sources and gaps

**Sources used**
- Prototype `Main.dc.html`, Home screen markup and logic [F]
- Solution document v0.5, section 8 (the SWIFT PTW reference initiative) [F]
- Spec 01 v0.2 [F]

**Not settled by the sources**
- The rule that puts an initiative under "Needs Your Attention" is only partly visible in the prototype [U].
- What the search box matches (name only, or name and industry) is not shown [U].
- The prototype's three invented sample initiatives are replaced by the SWIFT PTW reference initiative [F: chat].

## 1. Problem, user, outcome

**Problem [P].** A consultant runs several discovery exercises. At the start of a session they need to see where each one stands, what needs their decision, and open the right one, without hunting.

**User [F].** One HCLTech consultant, using the app locally, several times a week [P: frequency unknown, U].

**Outcome.** From Home, the consultant can tell in one look which initiative needs them, and open it in one click.

**Leading indicators the app can record:** count of initiatives, count of open items, and which initiatives have a decision waiting. Baselines [U]. No figure is invented.

## 2. Fixed, open, and who decides

| Item | Status | Decider |
|---|---|---|
| Layout: title, New Initiative action, summary, filters, cards or list | Fixed: as in the prototype [F] | Nethaji |
| Sort options: Recently Updated, Name, Furthest Along | Fixed [F] | Nethaji |
| Phase filter: All Phases and the five phases | Fixed [F] | Nethaji |
| Reference initiative cannot be deleted or renamed | **Proposed** [P] | Nethaji |
| Search matches name and industry | **Proposed** [P] | Nethaji |
| Attention rule | **Proposed** in 5.2 [P] | Nethaji |

## 3. Requirements

- **HOM-01** Home shows the title "Initiatives", the line "Everything you are working on, in one place.", and a New Initiative button [F: prototype].
- **HOM-02** When no initiative exists, Home shows the empty state "No Initiatives Yet", a one-sentence explanation of what an initiative holds, and the action "Create Your First Initiative" [F: prototype].
- **HOM-03** With initiatives, Home shows three counts (Initiatives, Deliverables Generated, Open Items) and a "Where They Are" summary: for each phase, how many initiatives are currently in it, plus how many are in progress [F: prototype].
- **HOM-04** A "Needs Your Attention" panel lists initiatives that are waiting on the user, each with its name and what is needed (5.2) [F: prototype; P: rule].
- **HOM-05** The user can filter by phase (All Phases, Frame, Discover, Design and Validate, Decide, Deliver), search, sort (Recently Updated, Name, Furthest Along), and switch between Cards and List [F: prototype].
- **HOM-06** A card shows the initiative name, industry, current phase, a five-segment progress indicator, last updated, open item count, and "Next: <next action>". A reference initiative also carries the **Reference run** badge (spec 01, FND-07) [F: prototype; P: badge replaces "Sample"].
- **HOM-07** The List view shows the same data in columns: Name, Industry, Progress, Updated, Open Items, with the actions Rename and Delete [F: prototype].
- **HOM-08** When search or filter matches nothing, Home says "No initiatives match. Clear the search or the phase filter." and offers a way to clear both [F: prototype].
- **HOM-09** Opening an initiative resumes at the screen its state calls for: the create form if nothing is generated, otherwise Overview [F: prototype logic, simplified; P].
- **HOM-10** Rename is inline, with Save and Cancel. An empty name is refused with a message [F: prototype; P: refusal].
- **HOM-11** Delete shows a confirm dialog that names the initiative, says it removes its capability map, documents, findings and deliverables, and that this cannot be undone [F: prototype]. A deleted initiative's uploads are removed from disk [P].
- **HOM-12** The SWIFT PTW reference initiative is present on first run and is loaded from the reference data. It cannot be deleted or renamed; those menu items are disabled with the reason [P].
- **HOM-13** Counts, phase status, "Next" and attention are derived from stored initiative data. None is typed in by hand [F: project principles].
- **HOM-14** Everything on Home is reachable and operable by keyboard, with the view switch announced as pressed or not pressed [F: prototype uses `aria-pressed`].

## 4. Stories (Gherkin)

### H1 First visit
```
Given no initiative exists
When I open Home
Then I see "No Initiatives Yet" and "Create Your First Initiative"
And I do not see the counts, filters or cards

Given I choose "Create Your First Initiative"
Then the New Initiative form opens
```
**DoR:** Ready. The reference initiative (HOM-12) means this state appears only after it is removed from disk or in a clean build without reference data [P].

### H2 See where everything stands
```
Given three initiatives exist
When I open Home
Then I see Initiatives 3, Deliverables Generated and Open Items as counts
And "Where They Are" shows how many initiatives sit in each phase

Given an initiative has no recorded open items
Then its open items show "Not recorded", not 0

Given an initiative is waiting on my decision
Then it appears in "Needs Your Attention" with what is needed
```
**DoR:** Ready for counts. **Not ready** for the attention rule until 5.2 is approved.

### H3 Find an initiative
```
Given several initiatives exist
When I filter to Discover
Then only initiatives currently in Discover are shown

When I search for text that matches nothing
Then I see "No initiatives match. Clear the search or the phase filter."

When I sort by Furthest Along
Then initiatives are ordered by how far they have progressed

When I switch to List
Then the same initiatives show as rows with Name, Industry, Progress, Updated and Open Items
```
**DoR:** Ready.

### H4 Open an initiative
```
Given an initiative with no generated map
When I open it
Then the New Initiative form opens with what I already entered

Given an initiative with a generated map
When I open it
Then Overview opens
```
**DoR:** Ready.

### H5 Rename and delete
```
Given a user-created initiative
When I choose Rename, enter a new name and Save
Then the card shows the new name and "Updated just now"

When I Save an empty name
Then I see a message and the name is unchanged

When I choose Delete
Then a dialog names the initiative and says the deletion cannot be undone
And choosing Cancel changes nothing

When I confirm Delete
Then the initiative and its uploaded files are removed
```
**DoR:** Ready.

### H6 Reference initiative
```
Given the app starts for the first time
Then the SWIFT PTW reference initiative is on Home
And it shows the Reference run badge

When I open its menu
Then Rename and Delete are disabled with the reason

When I open it
Then every screen it shows carries the Reference run badge
```
**DoR:** **Not ready until** the reference data load is specified in spec 10. Display is ready.

## 5. Design notes

### 5.1 Components used (from spec 01, 5.5)
Page, Panel, StatTile, ProgressBar, Chip, Button (primary, secondary, tertiary, danger), Select, TextInput, SegmentedControl, InitiativeCard, DataTable (List view, semantic table per FND-22), KebabMenu, ConfirmDialog, Toast, EmptyState, ProgressStrip. No new component is proposed.

### 5.2 Rules [P]
**Phase status.** Each initiative stores a status per phase: done, current, todo [F: prototype data shape]. The card's progress strip shows these five.

**Current phase** is the first phase marked current; if none, the furthest done phase [P].

**Next action** follows the prototype's chain, derived from stored state [F: prototype]:
Generate the capability map, then Confirm the baseline, then Add documents, then Analyse the documents, then Review the findings, then Choose a target solution, then Review the fit-gap.

**Needs Your Attention.** In the prototype, the live initiative's attention text is its next action [F: prototype code]. I propose a narrower rule [P]: show an initiative when its next action is one the user decides or starts (Confirm the baseline, Review the findings, Choose a target solution, Review the fit-gap), and name that action. If none qualifies, the panel is hidden, not shown empty. If you prefer the prototype's behaviour (every initiative's next action), say so; it removes the rule.

**Open items** counts units with the kind open item that are not closed. If the initiative has not reached Discover, the count shows "Not recorded".

**Updated** is the time of the last saved change to the initiative, shown as "Updated just now", "Updated 2 days ago" and so on [F: prototype wording].

**Sort.** Recently Updated by last saved change, newest first. Name A to Z. Furthest Along by phase index, then by progress within the phase [P].

### 5.3 UX laws applied
| Law | Decision |
|---|---|
| Hick's | Three sort options, one phase filter, two views |
| Jakob's | Cards and list, filter and sort, kebab menu are familiar patterns |
| Miller's | Summary groups into three counts, five phases |
| Von Restorff | "Needs Your Attention" is the one panel that stands out |
| Zeigarnik | The progress strip shows unfinished work on every card |
| Fitts's | All controls are at least 44 px high [F: prototype CSS] |
| Common Region | Panels group the summary, attention and the list |

### 5.4 States
| State | Behaviour |
|---|---|
| Empty | H1 |
| Loading | If initiative data takes longer than 400 ms to load, show skeleton cards, not a blank page |
| Partial | An initiative whose file fails to read shows a card marked "Could not be read" with the file name; the other initiatives still load |
| Error | Home cannot read the data folder: say so, name the path, offer Retry |
| No match | HOM-08 |
| Reference run | Badge on the card and on every screen of that initiative |
| Rejected, stale, approved | Not applicable on Home |

## 6. Data

**Index.** Home reads a small index file listing each initiative with the fields it shows, so it does not open every initiative file [P]. The index is rebuilt from the initiative files if missing or out of date.

```json
{
  "id": "ini-a1b2c3d4",
  "name": "...",
  "industry": "...",
  "reference": false,
  "updated_at": "2026-11-20T12:00:00Z",
  "phases": ["done", "current", "todo", "todo", "todo"],
  "counts": { "deliverables": null, "open_items": null },
  "next": "Confirm the baseline",
  "attention": null
}
```
A `null` count renders "Not recorded". The record stays valid if a field is added later.

## 7. Non-goals
- Creating an initiative (spec 04, Frame).
- The Overview screen (spec 07).
- Sharing, archiving, duplicating, or exporting an initiative.
- Multi-user views or filtering by owner.
- Any figure for time saved.

## 8. Traceability

| Requirement | Problem or outcome | Story | Source |
|---|---|---|---|
| HOM-01, 02 | Start the day oriented | H1 | Prototype [F] |
| HOM-03, 04, 13 | See where everything stands | H2 | Prototype [F] |
| HOM-05, 08 | Find the right initiative | H3 | Prototype [F] |
| HOM-06, 07 | Compare initiatives | H2, H3 | Prototype [F] |
| HOM-09 | Open in one click | H4 | Prototype [F] |
| HOM-10, 11 | Keep Home tidy | H5 | Prototype [F] |
| HOM-12 | Fallback for the demo | H6 | Chat decision [F] |
| HOM-14 | Accessible | H3 | Spec 01 FND-17 |

## 9. Assumptions and open items

**Assumptions**
- The index file is small enough to read on every Home load; the number of initiatives is expected to stay in the tens [P, U].

**Open items**
| Item | Owner |
|---|---|
| Approve the attention rule (5.2) | Nethaji |
| Search matches name and industry? | Nethaji |
| Reference initiative: cannot rename or delete? | Nethaji |
| How the reference data is loaded | Spec 10 |
| Check in a browser: keyboard flow, kebab menu arrow keys, delete dialog focus trap | Engineer |

## 10. Decisions for you to approve
1. The attention rule in 5.2.
2. Search matches name and industry.
3. The reference initiative cannot be renamed or deleted.

**Status note, 20 Nov:** the decisions in section 10 were taken as accepted when you said "go ahead". Please correct me if that was not your intent.
