# Prompts (M4 drafts)

Two prompts and the shared pieces they use. All are version 1, drafts, untested. Nothing here has been run against the model.

- `p04.generate_capability_map`: builds a four-level capability map from the New Initiative inputs. Industry agnostic. Chooses a recognised public framework if one fits, otherwise says none.
- `p12.refine_map`: proposes changes to the map from a chat request. Proposals only; the user applies them.
- `_shared/`: rules used by several prompts, and engagement profiles. A prompt includes a fragment with `{{shared:<name>}}` and the profile with `{{engagement_profile}}`.
- `registry.json`: the active version of each prompt.

**Placeholders.** `{{name}}` is filled by the system from stored data. Empty optional inputs are filled with "Not provided". `{{level2_range}}`, `{{level3_range}}` and `{{level4_range}}` come from `meta.json`.

**Tests.** Each prompt has `tests/`. `cases.json` holds synthetic inputs with expected checks. `planted_faults.json` (p04) is for the structure verifier, not the model. No BASF or client content belongs in this folder.

**Placement.** Copy this folder to `prompts/` in the repository. Build the loader and verifiers in M3.
