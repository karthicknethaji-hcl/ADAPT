# Change request: host binding, repo layout and gitignore decisions in M0

**Date:** 21 Nov 2026 | **Milestone:** M0 | **Raised by:** Claude Code | **Specs affected:** 01 (FND-14, S-F6), 08 (USR-05, U3), 00 (sections 6, 8), 09 (section 4.4), CLAUDE.md
**Status:** Decisions below were given by Nethaji in chat on 21 Nov 2026 and built as stated. No spec was edited.

## 1. USR-05 is PARTIAL

| | |
|---|---|
| Built | The config loader refuses any `APP_HOST` other than `127.0.0.1` and says that no authentication exists. A test covers it (story U3, config layer only) |
| **The gap** | The documented run command, `uvicorn app.main:app --host 127.0.0.1 --port 8000`, passes the host as a command-line flag. uvicorn takes the host from that flag, not from `APP_HOST`, so `--host 0.0.0.0` on the command line bypasses the check, and so does the `UVICORN_HOST` environment variable, which uvicorn also reads. The scenario that is not met is S-F6 scenario 3 in spec 01, "then it listens on 127.0.0.1 only". Story U3 in spec 08 reads "given the host is set to 0.0.0.0, when the backend starts, then it refuses to start and says no authentication exists". That is met when the host comes from `APP_HOST`, at `load_settings` and at `create_app()` (both tested). It is not shown through a real uvicorn start, which was not run because it would read `.env` |
| Resolution | M1 adds a launcher module that reads the validated `APP_HOST` and starts uvicorn itself. CLAUDE.md "Run" then changes to use it. Until then CLAUDE.md says to always pass `127.0.0.1` |

Related statuses, which the first version of this change request left out:
- **FND-14: PARTIAL.** The loopback check is at config level only. The repository interface, JSON files, uploads folder and the actor on every change are M1.
- **S-F6 scenario 3: PARTIAL.** No test starts a server, and `--host` or `UVICORN_HOST` overrides the check.
- **`APP_PORT` has no effect.** It is read and validated, but uvicorn takes the port from the command line.

## 2. Decisions taken

| Item | Decision |
|---|---|
| Relative paths in `.env` | `DATA_DIR`, `PROMPT_DIR`, `LLM_CALL_LOG` and `DEMO_DATA_DIR` resolve against the repository root, not the working directory. Otherwise the run command (started in `backend/`) would write `data/` under `backend/`. Spec 00 section 6 is silent |
| `.gitignore` | `data/` is anchored as `/data/`: the unanchored form also ignored `tests/data/`, `backend/app/data/` and `frontend/src/data/`, so synthetic fixtures would silently never be committed. `.env.*` is ignored except `.env.example`. `reference/seed/` is ignored |
| `reference/seed/` | Treated as BASF-confidential: no code or test reads it, and ruff excludes it explicitly. CLAUDE.md rule 9 names only `engagements/` and `data/`; Nethaji extends rule 9 himself, so it was not edited |
| `pyproject.toml` | At the repo root, holding tool settings only (ruff, mypy, pytest). It packages nothing |
| Requirements files | `backend/requirements.txt` (runtime) and `backend/requirements-dev.txt` (adds pytest, ruff, mypy, httpx). Top-level packages are pinned; pip resolves the rest |
| Tests location | Root `tests/backend/`, as in spec 09 section 4.4 |
| Ruff scope | Python only. Ruff 0.17 also formats code blocks inside Markdown, which would have rewritten the specs; `*.md`, `reference`, `engagements` and `data` are excluded |
| `app` object | `backend/app/main.py` builds `app` on first access, so importing the module in a test never reads the real `.env`. The documented uvicorn command works unchanged |
| Python and type checker | Python 3.14.2 (the only interpreter installed; every package resolved to a prebuilt wheel for it). mypy in strict mode with the pydantic plugin |
| Branch | `m0-bootstrap`, from `master`. The repository's only existing branch is `master`; it was not renamed |

## 3. Information for spec 00 section 6 and spec 01 section 4
Spec 00 records a non-admin laptop ("no admin needed") and spec 01 (S-F8, DoR) asks whether a browser can be installed on it. The M0 session ran in an elevated process, and the account is in the local Administrators group. Whether that is normal for Nethaji's laptop, or only for this session, is not known; it bears on the open item about a browser for automated visual and accessibility checks.
