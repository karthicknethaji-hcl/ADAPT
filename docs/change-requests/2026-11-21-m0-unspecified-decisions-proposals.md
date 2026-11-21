# Change request: decisions M0 made that no spec states, as proposals

**Date:** 21 Nov 2026 | **Milestone:** M0 | **Raised by:** Claude Code | **Specs affected:** 00 (section 6), 01 (FND-14), 02 (sections 3, 4.5, 4.6, 4.9), 08 (USR-05)
**Status:** Each item is a **proposal** for Nethaji to fold into the specs, or to reject, in which case the code changes. M0 built each as written here, so the code and the specs differ until he decides. No spec was edited.

## First, one that will break in M1

**CORS allows GET only.** `create_app()` allows the method GET from `FRONTEND_ORIGIN`. The first POST, PUT, PATCH or DELETE route in M1 will fail its browser preflight, and the symptom is a blocked request, not an error in the route. **Proposal:** when M1 adds the first non-GET route, allow the methods the routes use, with `Content-Type` as an allowed header, and keep the single allowed origin. Never `*`. The health route is not in any spec; it is a scaffold route.

## Proposals

| # | Decision in the code | Proposed rule for the spec | Where |
|---|---|---|---|
| 1 | `localhost` and `::1` are refused for `APP_HOST` | "`APP_HOST` must be exactly 127.0.0.1" | 00 section 6, 08 USR-05 |
| 2 | `APP_PORT`, `DATA_DIR`, `PROMPT_DIR`, `DEMO_DATA_DIR` and `LIVE_AI_ON_REFERENCE_DATA` are read but unused. `APP_PORT` does not change where uvicorn listens | State which settings are read by which milestone; `APP_PORT` is for the M1 launcher | 00 section 6 |
| 3 | Bounds: retries 0 to 10, timeouts above 0, port 1 to 65535 | Adopt or replace with your own | 02 AIS-03 |
| 4 | An empty value in `.env` counts as unset, for every variable | "A variable with no value is not set" | 00 section 6 |
| 5 | The `.env` file wins over a variable of the same name in the shell, except `ANTHROPIC_API_KEY`: a shell key that differs from the file key is an error | As stated | 02 AIS-02 |
| 6 | The key is stripped, and refused if it holds a control character, a space or a non-ASCII character | As stated | 02 AIS-04 |
| 7 | Relative paths in `.env` resolve against the repository root | As stated | 00 section 6 |
| 8 | Only `end_turn` with some text succeeds. `max_tokens` is `truncated`, `refusal` is `refusal`, any other stop reason is an error, and an empty reply is an error | Add rows for these to the failure table | 02 section 4.6 |
| 9 | Error kinds and retry advice: 401 authentication, 403 permission, 404 model unavailable, 400/413/422 bad request, 429 rate limited (retryable), 5xx server (retryable), 409 and other statuses unexpected. A spend-cap 429 that never recovers is not told apart | Adopt, or give the table | 02 section 4.6 |
| 10 | The call log is checked for writability before sending. If the write fails after a reply, the reply is returned with `log_status` "failed". Errors raised before sending write no line | Replace "every call" with "every call that reached the API", and add the pre-send check | 02 AIS-20 |
| 11 | Redirects are never followed, and a 3xx is an error | As stated | 02 section 4.9 |
| 12 | The HTTP client ignores the shell: `trust_env=False`, so proxy and certificate variables, netrc and the Windows registry proxy are not used. Only `ANTHROPIC_PROXY` and `ANTHROPIC_CA_BUNDLE` apply. The defaults are a direct connection and the operating system certificate store | As stated. See the network-path change request | 02 section 4.9, 00 section 6 |
| 13 | Every `ANTHROPIC_*` variable in the shell is hidden from the SDK while it builds its client, and the SDK's log level is pinned to WARNING | As stated | 02 AIS-02 |
| 14 | Server error text is reduced to the API's error type and message, cut to 300 characters, or "no detail" | As stated | 02 section 4.6 |
| 15 | New settings: `ANTHROPIC_ORG_LABEL`, `ANTHROPIC_KEY_ALIAS`, `TRAINING_USE_BLOCKED_CONFIRMED`, `ANTHROPIC_PROXY`, `ANTHROPIC_CA_BUNDLE` | Add the five names to the environment file | 00 section 6 |
| 16 | The tripwire `BLUEPRINT_FORBID_REAL_ENV`, set by the tests and by review sessions, makes reading the real `.env` an error | Add to the data-handling rules | CLAUDE.md data and security |
| 17 | `Gateway.describe_models()` and `Gateway.describe_network()` have no requirement ID | Assign IDs, or keep them as the smoke test's tools | 02 |
| 18 | The smoke call uses `prompt_id` `smoke.ping`, version 0, defined in the smoke module, and `stage` "smoke" | As stated | 02 section 4.5 |
| 19 | The smoke script prints the proxy, certificate trust and verification mode read back from the client, only when confirmed | As stated | 02 |
| 20 | `app.main.app` is built once on first access and is the one entry point that reads `.env` | As stated | M1 launcher |

## About `httpx2`

`httpx2` is the HTTP client library that `anthropic` 2.12.0 is built on: its package metadata says "The next generation HTTP client", lists a project page at `github.com/pydantic/httpx2`, and `anthropic` requires it. It is installed as a dependency of `anthropic`, which is why the tests could import it without it being declared anywhere: they use `httpx2.MockTransport`, `httpx2.Response` and `httpx2.ConnectError` to fake the network. I have not checked who maintains it beyond that metadata.

I did **not** add it to `backend/requirements-dev.txt`. I did add `httpx2==2.16.2` to `backend/requirements.txt` (commit `04b2131`), because `gateway.py` imports it for the type of its test-seam `transport` argument. That was a dependency declaration made without your confirmation. **Proposal:** keep it, since the gateway imports it directly. If you would rather not declare it, remove the pin and type that argument as an opaque object instead; nothing else changes.
