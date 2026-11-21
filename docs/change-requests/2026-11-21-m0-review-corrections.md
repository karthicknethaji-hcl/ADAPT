# Change request: M0 review findings, corrections and deferred items

**Date:** 21 Nov 2026 | **Milestone:** M0 | **Raised by:** Claude Code | **Specs affected:** 02 (AIS-02, AIS-03, AIS-04, AIS-20, section 4.6), 01 (FND-14, S-F6), 08 (U3), 09 (section 4.1)
**Status:** The code and documentation fixes below were chosen by Nethaji ("fix the recommended set") after the `code-reviewer` and `spec-conformance` reviews of M0. No spec was edited. Items under "Deferred" and "Needs your decision" are open.

## 1. Findings fixed in code

| Finding | What was wrong | Fix | Commit |
|---|---|---|---|
| H1 | A failure after a request was sent escaped as a raw exception with no log line: a 200 reply that was an HTML page, a reply missing fields, a lone surrogate in the reply, a call log that could not be written | All of these become a logged `GatewayError`. A lone surrogate is replaced and hashed safely. If the log line cannot be written, the reply is withheld (kind `log_failed`) | 04b2131 |
| H2 | `ANTHROPIC_CUSTOM_HEADERS` in the shell replaced the configured key and injected headers | Every `ANTHROPIC_*` variable is hidden from the SDK while it builds its client, then restored | 04b2131 |
| M1 | A key containing a control character reached an error message in a form that redaction did not recognise | The key is stripped, and refused (naming `ANTHROPIC_API_KEY`, never the value) if it holds a control character, a space or a non-ASCII character | 8090683 |
| M2 | The SDK followed a cross-host 307 redirect and re-sent the whole prompt | Redirects are never followed; a 3xx is an error | 04b2131 |
| M4 | `ANTHROPIC_LOG=debug` printed the prompt | The SDK loggers are pinned to WARNING | 04b2131 |
| M5 | Raw server text, such as a block page that echoed the prompt, was copied into an error message | Only the API's error type and message are used, cut to 300 characters; otherwise "no detail" | 04b2131 |
| M6 | A key already set in the shell replaced the `.env` key while the org label still came from `.env` | The env file wins over the process environment. A variable missing from the file still falls back to the shell. The smoke script prints which one the key came from | 8090683, 3f28234 |
| M7 | A bare `data` or `reference` in the ruff exclusion skipped any folder of that name at any depth | `./data`, `./reference` and `./engagements` match the root folders only; checked with stdin probes | dd246f0 |
| L1 | A UTF-16 `.env` (what Windows PowerShell 5.1 writes with `>`) raised a raw error | A `ConfigError` that says to save as UTF-8. A UTF-8 file with a byte-order mark is read correctly | 8090683 |
| L2 | The SDK exception, whose request headers hold the key, stayed attached to the raised error as its context | Errors are raised outside every except block, and tests assert no cause and no context | 04b2131 |
| L3 | An `end_turn` reply with no text returned success | It is an error | 04b2131 |
| L5 | Any default `Settings()` or `create_app()` read the real `.env`, and `app.main.app` was rebuilt on every access | Nothing reads an env file unless it is passed one; tests point `config.ENV_FILE` at a file that does not exist; `app` is built once | 8090683 |
| Startup path | U3's "refuses to start" was tested only at `load_settings` | `create_app()` with `APP_HOST=0.0.0.0` is tested | 8090683 |

The tests number 86. One is a control that shows the debug-logging test can fail, by switching the logger pin off. Another checks that tests never point at the real `.env`. That the tests did not write to the real call log was checked by hand: it still held 2 lines after the run.

## 2. Corrections to the record

The commit messages are not rewritten. The correct statuses are:
- **5ff4d36** lists FND-14 as covered. It is **PARTIAL**: the loopback check is at config level only.
- **99a7629** reads as if AIS-20 were PARTIAL. AIS-20 is built; **AIS-22 is PARTIAL**.
- **e6087f6**, the gateway docstring and the first version of the call-log change request said that an explicit key beats ambient settings, that SDK errors become `GatewayError`, and that no key, prompt or reply text reaches an error message. Each was false in one case, found in review (H2, H1, M1 and M5). They are now fixed and the text is corrected.
- The host-binding change request put "listens on 127.0.0.1 only" under U3. It belongs to S-F6 scenario 3. It also missed `UVICORN_HOST` and the ineffective `APP_PORT`. Corrected in place.
- The call-log change request understated the SDK's retries and spoke of one live call; the log holds two. Corrected in place.
- The scope change request gave a reason for deferring the style check that does not hold for a hex-only check. Corrected in place.

## 3. Decisions made that no spec states (new, beyond the earlier change requests)

- `localhost` and `::1` are refused for `APP_HOST`. Spec 00 says only "127.0.0.1; never 0.0.0.0".
- `APP_PORT`, `DATA_DIR`, `PROMPT_DIR`, `DEMO_DATA_DIR` and `LIVE_AI_ON_REFERENCE_DATA` are read but unused. `APP_PORT` has no effect on where uvicorn listens.
- The bounds on settings are mine: retries 0 to 10, timeouts above 0, port 1 to 65535.
- An empty value in the env file or environment counts as unset, for every variable.
- The env file wins over the process environment for every variable (M6), and `load_settings` reads a file only when given one.
- The key must be one line of printable ASCII without spaces (M1). Leading and trailing whitespace is stripped.
- Only `end_turn` with some text succeeds. `max_tokens` is `truncated`, `refusal` is `refusal`, and any other stop reason, including `stop_sequence`, is an error.
- The error kinds and their retry advice: 409 reads `unexpected`, 413 and 422 read `bad_request`, every 429 reads retryable. A spend-cap 429 that never recovers is not told apart.
- When the call log cannot be written, the reply is withheld (`log_failed`). This reads spec 02's outcome ("every model output reaches the screen only with a log entry") strictly. A paid reply can be lost to a full disk.
- Server error text is reduced to the API's error type and message, cut to 300 characters.
- Redirects are never followed, and a 3xx is an error.
- CORS allows GET only, from `FRONTEND_ORIGIN`, and `/api/health` has no requirement behind it.
- `Gateway.describe_models()` has no requirement ID. It supports the open items in spec 02 sections 0 and 8.
- The smoke script prints the names of proxy and certificate variables set in the shell, never their values.
- The fixed base URL means a proxy base URL cannot be configured. That bears on the venue-network readiness gate in spec 00 section 9.

## 4. Deferred, not fixed

| Item | Why deferred |
|---|---|
| M8: no Host-header validation, and a wildcard `FRONTEND_ORIGIN` is accepted | M0 serves one route. It matters once M1 adds routes, and fits with the launcher |
| L6: the CLAUDE.md run line uses bare `uvicorn` | Changes with the M1 launcher |
| L4, the rest: `test_structure.py` bans only the `anthropic` import, not other HTTP libraries; several tests assert less than their names say | M1. `httpx2` is now declared in `requirements.txt` and the test environment list now covers every setting |
| Nits: stdout encoding under PowerShell 5.1, unused settings, a per-instance lock in `CallLog`, `GatewayError` not picklable | Not relevant to M0 behaviour |

## 5. Needs your decision

1. **M3, proxy and certificate handling.** The HTTP library honours `HTTPS_PROXY`, `ALL_PROXY`, `SSL_CERT_FILE` and `SSL_CERT_DIR`. A prompt, including BASF text from M3, would travel to whatever proxy the shell names. Options: stop honouring them (a venue network that requires a proxy would then fail), or add an explicit, allow-listed `ANTHROPIC_PROXY` setting. This change makes the situation visible in the smoke output and does not decide it.
2. **Fail closed on the call log.** Confirm that a reply is withheld when its log line cannot be written.
3. **Env file over the shell.** Confirm that the `.env` file should win over a variable of the same name in the shell.
4. **AIS-20.** Confirm that "every call" means every call that reached the API, as in the call-log change request.
5. **Prettier.** In M1 with the style check (assumed), or now.
6. **Two live calls.** The call log holds a second smoke call at 19:54:31 UTC (`req_011ChEmR5n9SNcPdrgYWsWXV`) that the build session did not make. Please say whether you ran it.
7. **Your files.** CLAUDE.md line 3 still says "code not started", and rule 9 does not yet name `reference/seed/`.

## 6. Incident note

During the review, a reviewer's probe built `app.main.app`. That ran the config loader, which opened the real `.env`. The reviewer reports that it printed only a type name and kept no values; this was not independently checked. The cause was finding L5, and it is fixed: no code path opens `.env` unless it is passed the file, and every test points the file at a path that does not exist.
