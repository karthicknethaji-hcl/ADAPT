# 08 User Management Skeleton Spec: Blueprint Studio

**Version:** 0.1 draft for review | **Date:** 20 Nov 2026 | **Owner:** Nethaji | **Status:** Not approved

**Labels:** [F] fact from a named source | [P] proposal | [U] unknown

**Numbering:** the file number is an ID, not the build order. The order to read and build in is in `README_Execution_Order.md` (and 09, section 4.1).

**Status of this spec: documentation only. It is not implemented in v1** [F: chat]. It records what is visible, what is reserved, and what a later build would need, so the demo is honest and a later build has a place to start.

## 0. Sources and gaps

**Sources used**
- Chat decisions: no authentication, single user, local; Profile, Settings (was Preferences) and Sign Out visible but not actionable; "Restart Prototype" removed [F]
- Prototype: avatar menu with Profile, Preferences, Restart Prototype, Sign Out; stub screens for Profile and Preferences and a "You've Signed Out" screen [F]
- Seed doc 09 section 1: engagement roles Author, Reviewer, Approver, Auditor [F]; doc 10 section 4: commercial and IP notes [F]
- Spec 01: FND-01 (account menu), FND-14 (local, no auth) [F]

**Not settled**
- The future authentication method, user store, roles and permissions are not decided [U]. Nothing below commits to one.
- Whether the product ever becomes multi-user is [U] (seed doc 10 section 4: internal and external commercialisation are separate products).

## 1. Problem, user, outcome

**Problem [P].** The demo must not mislead the audience into thinking sign-in or user settings work. A later multi-user version must be able to add them without reworking every record.

**User [F].** v1: one local consultant. Later: Author, Reviewer, Approver, and an external Auditor who has no tool access [F: seed doc 09].

**Outcome for v1.** The account items are visible and clearly not available; no record needs migrating when users are added later.

## 2. Fixed, open, and who decides

| Item | Status | Decider |
|---|---|---|
| Profile, Settings, Sign Out visible, not actionable | Fixed [F: chat] | Nethaji |
| No login, no user table, no hosting in v1 | Fixed [F: chat] | Nethaji |
| Owner and actor fields reserved on every record | **Proposed** [P] | Engineer |
| Future roles and permissions | **Open** | Nethaji |
| Future authentication method | **Open** | Nethaji |

## 3. Requirements (v1)

- **USR-01** The account menu is the user card at the foot of the left rail. It shows the single local user's initials, name and role (dummy display values: "KN", "Karthick Nethaji", "Discovery consultant"; a blank role says "Not recorded"), and opens a menu above it with Profile, Settings and Sign Out as disabled, each saying "Not available in this version". No other account control appears, and none is in the top bar [F: chat; spec 01 FND-01; changed 23 Nov 2026, UIR-09 to UIR-11].
- **USR-02** There is no Sign Out screen, no Profile screen, no Settings screen and no "Restart Prototype". The prototype's stub screens are not built [F: chat].
- **USR-03** The app has one implicit local user with a fixed ID, `local`. Every change records this actor in `created_by`, `reviewed_by` and `approved_by` where the record has them [F: chat; P: field names, spec 01 section 6].
- **USR-04** Every initiative carries an `owner` field set to `local` [P].
- **USR-05** The backend listens on 127.0.0.1 only. If it is configured to listen elsewhere, it refuses to start and says that no authentication exists [F: spec 01 FND-14; P: refusal].
- **USR-06** The call log and the version records name the actor as `local` [F: spec 02 AIS-20].

## 4. Stories (Gherkin)

### U1 Account items are honest (USR-01, 02)
```
Given the app is open
When I open the account menu
Then I see my initials and name
And Profile, Settings and Sign Out are disabled
And each says "Not available in this version"

Given I click Sign Out
Then nothing happens
And no Signed Out screen appears
```
**DoR:** Ready.

### U2 Actor is recorded (USR-03, 04, 06)
```
Given I edit a step
Then the change records actor "local"

Given I create an initiative
Then its owner is "local"
```
**DoR:** Ready.

### U3 No exposure without authentication (USR-05)
```
Given the host is set to 0.0.0.0
When the backend starts
Then it refuses to start
And the message says that no authentication exists
```
**DoR:** Ready.

## 5. Skeleton for a later build (documentation only, not scheduled)

### 5.1 Roles from the seed [F: seed doc 09]
| Role | Does | Tool access |
|---|---|---|
| Author | Uploads, answers, triggers generation, edits | Yes |
| Reviewer | Accepts, edits, rejects, comments; may work from an exported pack | Yes, or via pack |
| Approver | Approves gates; the only role that can freeze a version | Yes |
| Auditor (external) | Works outside the tool on an audit pack; results imported | None |

The product stakeholders (PM, Designer, Engineer) are not users of the tool [F: seed doc 09, project rule].

### 5.2 Future options, for information only
| Option | What it means | Open question |
|---|---|---|
| Stay local, single user | No change | The default |
| Local accounts | Users stored in the app | Password handling and storage [U] |
| Company sign-in | Use HCLTech's identity system | Which one, and who approves [U] |
No option is recommended here; the choice needs a decision about whether the product ever leaves the laptop.

### 5.3 What a later build would touch
Replace `local` with a real identity in `created_by`, `reviewed_by`, `approved_by`, `owner`; add a user store and permissions; make the Approver role enforce the gate freeze; build Profile, Settings and Sign Out screens; add session handling; move the data layer to a database behind the existing repository interface [F: solution doc; spec 01 FND-14].

## 6. Non-goals
- Any login, session, password, token or user table in v1.
- Profile, Settings and Sign Out behaviour.
- Roles or permissions enforcement.
- Hosting or multi-user use.

## 7. Traceability

| Requirement | Problem or outcome | Story | Source |
|---|---|---|---|
| USR-01, 02 | Do not mislead the audience | U1 | Chat [F] |
| USR-03, 04, 06 | Add users later without migration | U2 | Chat, spec 01 [F] |
| USR-05 | Never expose an unauthenticated app | U3 | Spec 01 FND-14 [F] |

## 8. Assumptions and open items
**Assumptions**
- v1 never runs anywhere except the consultant's own machine.

**Open items**
| Item | Owner |
|---|---|
| Whether the product ever becomes multi-user | Nethaji |
| Authentication method and roles | Nethaji, when decided |

## 9. Decisions for you to approve
1. Fixed actor ID `local` and `owner` field now (USR-03, 04).
2. The startup refusal when the host is not 127.0.0.1 (USR-05).
