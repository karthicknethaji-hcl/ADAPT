# Change request: M1 Foundation, spec gaps and decisions needed before repository and review code

**Date:** 21 Nov 2026 | **Milestone:** M1 (M1a first) | **Raised by:** Claude Code | **Specs affected:** 01 (FND-03, FND-09, FND-11, sections 5.2, 5.3 and 6), 05 (DIS-16, DIS-25), 06 (section 5.2, DSV-14), 08 (USR-01, USR-03)
**Status:** Awaiting decision from Nethaji. **No repository, review or token code is written until the items below are decided.** No spec was edited.
**Written against:** M0 commit `0cefc20` on `m0-bootstrap`. M0 is not confirmed final; this is re-checked at the rebase gate.

## 1. Unit shape (FND-09, section 6) against the requirement record (spec 06, section 5.2)

**What the specs say.** FND-09 says every unit stores the section 6 fields. Spec 06 section 5.2 defines the requirement and fit-gap record differently: no top-level `source_id`, `location` or `excerpt`; a `sources` list; a nested `fit_gap` that holds basis, confidence, provenance and verification; an `edited` flag; its own `history`. DSV-14 lets the user edit Disposition, Gap Type and Must-Have. Section 6 has no place for fields like these.

**Problem.** Either the requirement record is a different record type, or the base unit needs a place for kind-specific fields. That is not for M1 to decide.

**Proposed for M1a (default).**
- `Unit` as in section 6, with unknown fields passed through, at the top level and in nested objects. A test proves unknown fields survive a read, a review action and a write with identical values. Key order in the file may differ, because files are written with sorted keys.
- The repository checks structure only: the file parses as a JSON object; the section 6 base keys are present with the right JSON types; basis, confidence, provenance, verification and review hold a listed value; `id` and `kind` are path-safe (the path rules are tested separately, in the M1a plan).
- The repository does **not** decide whether a unit is valid. It does not check quotes, that a source exists, that links resolve, that a source or location is non-empty, or that confidence is plausible. Those belong to the verifiers (spec 02).
- Listed enum values count as structure, because the review service and the counts cannot work on an unknown value. Say if even that should be left to the verifiers.
- Whether the requirement record is a unit goes to M7, with spec 06.

## 2. `created_by` (section 6) against USR-03

**What the specs say.** The section 6 example sets `created_by` to a prompt reference (`prompt:p1.extract_units@v1`). USR-03 says every change records `local` in `created_by`, `reviewed_by` and `approved_by` where the record has them. The example's prompt ID matches neither spec 02 section 4.2 (`p03.extract_steps`) nor the registry; I treat it as illustrative.

**Proposed.** `created_by` holds the prompt reference and version for Automated units and `local` for Manual units. `reviewed_by` is `local`. Every history entry carries `actor: "local"`. `approved_by` does not exist on any record until the gate in M7. `owner` on an initiative is `local` (USR-04).

## 3. Review actions: the list, Reset, a reason on Reject, Restore

**What the specs say.**
- FND-11 and spec 05 section 2: Accept, Edit (reason required), Reject, Reset, Comment.
- DIS-16: Accept, Edit, Reject, **Restore**, Reset Review. FND-11 has no Restore.
- A reason is required on **Edit** only: FND-11, DIS-16, DIS-25, DSV-14. FRM-17 also requires one for editing, adding, moving or removing a Frame node.
- **Nothing in the specs requires a reason on Reject.** S-F5 scenario 2 ("When I choose Reject, then it stays visible, marked rejected") has no reason step.

**What the prototype does** (read from `Blueprint_Studio_prototype.dc.html`; not run in a browser).
- Reject is a single click with no reason. Edit has a required "Reason for the Change".
- **Restore** appears on a rejected step and only removes the rejection.
- **Reset Review** appears once any decision exists, and it clears the accepted, rejected **and edited** marks. In the prototype, Reset therefore also reverts an edit to the original. The rule below does not.

**Decision as given by Nethaji (21 Nov): Reset changes review state only.** Review returns to not reviewed. Provenance stays "Edited" if the unit was edited. The edited content stays. A history entry is written. This differs from the prototype, where Reset reverts the edit; please reconfirm that this is intended. With this rule, nothing in M1 returns an edited unit to its original text; the original stays in history.

**Reason on Reject, as proposed by Nethaji.** A required reason on a human Reject, recorded in its history entry. Verifier rejections carry the verifier's reason instead (FND-10).
- This is stricter than FND-11, DIS-16, DIS-25 and the prototype.
- It changes S-F5 scenario 2, DIS-16 and DIS-25, and it is a prototype change (Reject would open a reason field). Spec 09 section 3.2 would list it.
- It adds a step to bulk review (336 units and 111 RACI rows in the reference data).
- **Per CLAUDE.md, I will not build behaviour that contradicts a spec.** If you want it, please update S-F5 scenario 2, DIS-16 and DIS-25. Until then the review service takes an optional note on Reject and records it when given.

**Restore.** Not built in M1a. It is defined in DIS-16 and the prototype, not in FND-11. It is needed in M5. Please decide whether it is a separate action from Reset (in the prototype it is) and where it is specified.

## 4. History entry, editable fields, and `version`

**What the specs say.** Section 6 shows `history: []` with no entry shape. FND-11 requires that an edit keeps the original. Spec 06 shows its own `history: []`. The meaning of `version` in section 6 is not defined.

**Proposed.**
- Entry shape: `{at, actor, action, note, review_before, review_after, before, after}`. `at` is UTC ISO-8601 with milliseconds and a Z suffix. `action` is `accept`, `edit`, `reject`, `reset` or `comment`. `note` is the reason or the comment text. `before` and `after` hold the changed fields for an edit and are null otherwise.
- An edit needs a non-empty reason. It sets review to `edited`, provenance to `Edited`, and `reviewed_by` and `reviewed_at`.
- Protected from edit: `id`, `kind`, `source_id`, `location`, `excerpt`, `review`, `provenance`, `verification`, `created_by`, `reviewed_by`, `reviewed_at`, `history`. The excerpt stays verbatim so the quote verifier keeps working.
- Editable: `label` and any pass-through field. Who may edit which kind-specific field is for the module specs.
- `version` is left untouched.
- Transitions: the specs do not say which review transitions are allowed. Proposed: Accept, Edit, Reject and Comment are allowed from any review state (the prototype lets Accept act on a rejected step). Reset is refused when review is already `not_reviewed`. An action that would change nothing, such as Accept on an accepted unit, is refused with a typed error.
- A rejected unit, and a unit whose verification is `rejected`, are reported as not counted by one pure function. The coverage rules themselves belong to M5 and M6.

## 5. Tokens: gaps in section 5.2, and a visible difference from the prototype (FND-18, FND-19, 5.2, 5.3)

**What the prototype uses.** The chip rule sets a white fill, a 1.5 px border `#D0D5E8` and text `#000`. Variants change the border: green `#007873`, red `#A32D2D`, blue `#0F5FDC`, neutral dashed `#6b6b68`. Amber adds fill `#FAEEDA` with border `#C8870A`. Purple has fill `#EEEDFE`, border `#8C69F0` and text `#411482`.

**What section 5.2 lacks.** It lists none of `#FAEEDA`, `#8C69F0` or `#E1F5EE`. `#E1F5EE` appears once in the stylesheet and I have not traced where. Its text token is `#3d3d3a`, not black.

**Proposed new tokens. All are marked "proposed" in the tokens file until the Designer confirms:**
- amber tint `#FAEEDA`
- purple border `#8C69F0`
- green tint `#E1F5EE`

**Visible difference from the prototype (to be listed in the catalogue and in spec 09 section 3.2).** Chip text changes from black (`#000`) to the Text token (`#3d3d3a`) wherever the chip has no text colour of its own. FND-19 forbids a raw colour and black is not a token. The text is slightly lighter. The purple chip keeps `#411482`. The alternative is to add black as a token; the Designer decides.

**Allowed colour pairs.** The tokens file will carry a list of allowed text-on-background and border-on-background pairs. The style check fails any component that uses a pair outside the list. The list and its contrast ratios are computed by script in M1b. The Designer confirms it. No ratio is asserted here beyond those in spec 01 section 5.2.

**Spacing scale.** Still [U]. It is derived from the prototype's gaps and paddings in M1b, as spec 01 section 5.7 item 5 says.

## 6. Phase bar status labels (FND-03)

**What the specs say.** FND-03 shows "a status chip" with no values. The prototype uses Not Started, In Progress and Approved (and Needs Review on items). Spec 03 stores each phase as `done`, `current` or `todo`.

**Problem.** The mapping from stored state to label is not decided. In particular, `done` in spec 03 does not obviously mean "Approved".

**Proposed.** In M1b, `PhaseBar` accepts the three prototype labels as a prop, with no mapping from stored state. The mapping is for spec 03 and spec 04 (M2 and M4).

## 7. Note on USR-01: no source for the local user's name and initials

USR-01 requires "the single local user's initials and name". No spec, seed document or chat decision gives them. Nethaji approved "Local user" and "LU" as constants in `backend/app/actor.py` for M1. The spec still needs a line saying so.

## Decisions needed

| Item | Decision | Default | Blocks |
|---|---|---|---|
| 1 | Pass-through fields and a structure-only repository | As proposed | Repository code |
| 2 | `created_by` against USR-03 | As proposed | Review code |
| 3 | Reset as given; reconfirm against the prototype. Reason on Reject (needs your spec edit). Restore not built | Reset as given. Reject takes an optional note until the specs change | Review code |
| 4 | History shape, editable fields, `version` untouched, allowed transitions | As proposed | Review code |
| 5 | The three proposed tokens, the chip text change, the allowed-pair list | As proposed, pending the Designer | M1b |
| 6 | Phase labels as a prop, mapping deferred | As proposed | M1b |
| 7 | A line in the spec for the local user's name | "Local user" and "LU" | Nothing |
