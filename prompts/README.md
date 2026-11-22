# Prompts (M4, M5 and M6 drafts)

Nineteen prompts and the shared pieces they use. All are version 1, drafts, untested. Nothing here has been run against the model.

**M4 (Frame)**
- `p04.generate_capability_map`: four-level map from the New Initiative inputs. Industry agnostic; uses a recognised public framework if one fits, otherwise says none.
- `p12.refine_map`: proposes changes to the map from chat.

**M5 (Discover, part 1)**
- `p02.transcribe_page`: transcribes an image page exactly, with unreadable parts listed.
- `p03.extract_evidence_units`: splits pages into evidence units (one statement, exact quote, location). The base layer.
- `p03.propose_stages_and_lanes`: stages and lanes from the units; labelled Inferred unless a source names them.
- `p03.extract_steps`: steps with exact-word labels; order only where a source states it.
- `p06.map_units_to_capabilities`: places units on the confirmed map; steps inherit their link.
- `p07.derive_open_items`: finds only "not supplied" documents and differences. Code computes every other open item.
- `p07.draft_workshop_questions`: turns chosen open items into answerable questions, checking for duplicates.
- `p12.refine_process`, `p12.refine_questions`: chat proposals for the process map and the questions.

**M6 (Discover, part 2)**
- `p08.extract_roles`: roles as the sources name them, with tier, qualification, authority, duties and signature lines.
- `p08.assign_raci`: letters per step and role, each earned by a cited trigger; C and I always Inferred with a quoted verb.
- `p08.extract_rules`: the wide rules register, with a Must-Have proposal (criteria and trigger words) on every rule. Version 2 is active (23 Nov 2026): a rule must be a complete sentence, headings, labels and half sentences are not rules, and a sentence spread over consecutive units is cited and joined in order. Version 1 is kept.
- `p12.refine_roles`: chat proposals for letters, roles and rules.
- `p09.suggest_targets`: example solution categories and, only where confident, products, marked General knowledge and Verify externally.

Role conflicts are found by `p07.derive_open_items`; there is no separate conflict prompt.

**M7 (Design and validate)**
- `p10.draft_requirements`: turns rules into neutral requirement statements that add no actor, number or time limit.
- `p10.classify_fit_gap`: classifies each requirement against the target documents only (Standard Fit, Configurable, Local Process Change, Unsupported, Not Evidenced), with exact trigger words. Silence is Not Evidenced.
- `p12.refine_fitgap`: chat proposals for the fit-gap and requirements.
- `p09.suggest_targets` (updated): now uses findings built by code, names the kind of solution (COTS and others), orders without ranking, never says a product meets the target state, and carries a knowledge-may-be-out-of-date flag.

**Shared pieces**
- `_shared/`: rules included by `{{shared:<name>}}`: inputs-are-data, no-invented-facts (M4 only), evidence-rules (M5 and M6), must-have-criteria (rules and role refinement), excluded-content, json-only-output. `{{engagement_profile}}` is replaced by the profile. Profiles for confidential engagements belong in `engagements\<id>\profile\`, not here.
- `_shared/tests/`: a synthetic equipment-loan procedure (three sources, one conflict, two missing forms, one target-only source) and a small flow-diagram image, used by the tests. No BASF or client content.
- `registry.json`: the active version of each prompt.

**Placeholders.** `{{name}}` is filled by the system from stored data. Empty optional inputs read "Not provided". `{{sources_table}}` lists each source with id, file, role, issue and precedence rank.

**Computed by code, never asked of the model:** counts, roll-ups, coverage, reconciliation, run records, handovers, the step-to-capability link, and the five open-item types the system finds itself.

**Tests.** Each prompt has `tests/cases.json` (synthetic inputs with expected checks). Where a prompt feeds a verifier there is `planted_faults.json`. Comparison with the approved BASF data happens from `engagements\` at test time, as an honest overlap, never as a target.

**Placement.** Copy this folder over `prompts/` in the repository. Build the loader and verifiers in M3.
