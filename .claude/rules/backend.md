---
paths:
  - "backend/**"
---
# Backend standards (Python)

- Type hints on every function signature and return. Pydantic models for every API payload and every stored record; no loose dicts across module boundaries.
- Layers: routers are thin; logic lives in services; storage goes through the repository interface; the AI gateway is the only module that imports the Anthropic SDK.
- Small functions with one job. Verifiers and builders are pure and deterministic: same input, same output; sort keys and stable ordering in anything written or exported.
- Errors: raise typed exceptions; never bare `except`; never swallow an error silently. An API error body names what failed, what was kept, and whether to retry.
- Files: use `pathlib`; write atomically (temporary file, then rename); UTF-8 everywhere; UTC ISO-8601 timestamps.
- Logging with the standard library; never log secrets, API keys, or document text beyond what the call log specifies.
- Formatting and linting with ruff; fix what it reports, do not silence it without a comment saying why. Choose and record a type checker in M0; it must pass.
- Tests with pytest. Golden-count tests use the reference data; verifier tests include planted faults; each test names the story ID it covers. Tests are deterministic and do not call the live API (use recorded responses).
- No premature abstraction: duplicate once, abstract on the third use.
- Do not add dependencies without saying why; prefer the standard library and the packages already chosen.
