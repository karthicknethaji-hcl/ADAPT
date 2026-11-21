# Change request: call log, environment and gateway gaps found in M0

**Date:** 21 Nov 2026 | **Milestone:** M0 | **Raised by:** Claude Code | **Specs affected:** 02 (AIS-03, AIS-20, AIS-22, sections 0, 4.5, 4.6, 8), 00 (section 6)
**Status:** Decisions below were given by Nethaji in chat on 21 Nov 2026 and built as stated. No spec was edited. The specs need updating to match; that is Nethaji's step.

## 1. Requirement status after M0

| ID | Status | What is built | The gap |
|---|---|---|---|
| AIS-01 | Built | One gateway module imports the SDK; a structural test fails if any other backend file does | None |
| AIS-02 | Built | Key, model names, timeouts and retries come from the environment file; a missing key or model is a config error naming the variable | The first version let a variable of the same name in the shell replace the `.env` key (review finding M6) and let ambient `ANTHROPIC_*` variables reach the SDK (H2). Both are fixed; see the review-corrections change request |
| AIS-03 | **PARTIAL** | Task kind, timeout and retry count come from configuration | Retries use the SDK defaults, not a policy of our own. The SDK also retries HTTP 408, 409, 429 and every status of 500 or more, and it obeys an `x-should-retry` response header in both directions. Spec 02 section 4.6 itself requires the rate-limit retry that AIS-03 leaves out, so the two parts of the spec disagree. Wall time can exceed timeout x (retries + 1), because the timeout applies per phase of the request; this was not measured. The "wait before retry" in spec 02 section 4.6 is the SDK's own backoff. `GatewayError.retryable` is advice only: every 429 reads retryable, including a spend-cap 429 that never recovers. The retry policy is M3 |
| AIS-04 | Built | Key held as a SecretStr, passed explicitly, redacted from any message; tests plant the key in API and network error text and check it never reaches the log or an error | The first version could still leak through a key containing a control character (M1), SDK debug logging (M4) and raw server text (M5). All three are fixed; see the review-corrections change request |
| AIS-20 | Built, with the extensions in section 2 | One hashes-only line per call that reached the API, success or failure | See section 2, "Calls that write no line". The first version wrote no line when a call failed after sending in an unexpected way, such as a 200 reply that was an HTML page (review finding H1). That is fixed, and when a line cannot be written the reply is withheld (error kind `log_failed`) |
| AIS-22 | **PARTIAL** | Organisation label, key alias and the training-use flag are read from configuration and written to the log | Nethaji has not set the three values in `.env` (M0 did not read or change `.env`), so the log reads "Not recorded" for all three until he does. The code never sets the training flag to true; it only passes through what configuration says. Spec 00 section 6 names no variables for them |

## 2. Decisions taken (spec 02 section 4.5 and spec 00 section 6 to be updated)

| Item | Decision |
|---|---|
| New environment variables | `ANTHROPIC_ORG_LABEL`, `ANTHROPIC_KEY_ALIAS`, `TRAINING_USE_BLOCKED_CONFIRMED`. All optional. Unset or empty means "Not recorded". Added to `.env.example` as names only |
| `org_and_key_alias` | An object `{org, key_alias}`, each part "Not recorded" when unset (spec 4.5 gives the field name but no shape) |
| Fields added for failed calls | `status` (`ok` or `error`), `error_type` (the gateway error kind, or "Not recorded" when status is ok) and `request_id` |
| `tokens` | An object `{input_tokens, output_tokens}`, or "Not recorded" when the call returned no usage. Cache token counts are not recorded |
| `cost` | "Not recorded" always (decision 4 in spec 02 section 9) |
| Hashes | SHA-256, as hex, of canonical JSON: sorted keys, compact separators, non-ASCII kept as UTF-8. Input hash covers `{"system": <text or null>, "messages": [{"role": "user", "content": <text>}]}`. Output hash covers `{"text": <all text blocks joined>}`. A call with no reply writes "Not recorded" for the output hash |
| Smoke call prompt | `prompt_id` `smoke.ping`, version 0, text defined in `backend/ai/smoke.py`. It is not one of the 17 prompts in spec 02 section 4.2 and is not in `prompts/` (CLAUDE.md rule 5a) |
| `user` | The constant `local`, defined in `backend/ai/call_log.py`. M1 formalises the actor (USR-03, USR-06) |
| Timestamp | UTC ISO-8601 with milliseconds and a Z suffix |
| Calls that write no line | Errors raised before anything is sent (`config`, `disabled`) and model lookups. Spec 02 AIS-20 says "every call"; this reads it as every call that reached the model. Please confirm |
| Atomic writes | The call log is append-only, one write per line. The backend rule "write atomically, temporary file then rename" cannot apply to an append log |
| `LIVE_AI_ENABLED` | Code default is false (fails closed), while `.env.example` carries `true` as spec 00 section 6 gives it. A `.env` without the variable refuses live calls |
| `LIVE_AI_ON_REFERENCE_DATA` | Read but unused until M3, because it needs initiative context |

## 3. Findings for the open items in spec 02 sections 0 and 8

Checked against the installed `anthropic` 2.12.0 with a fake transport, then by a live smoke call run by the build session on 21 Nov 2026 (request id `req_011ChEmCVL88ooAAYWnFKLEC`). The call log holds a second identical call three minutes later (`req_011ChEmR5n9SNcPdrgYWsWXV`), which Nethaji ran himself. Both calls are accounted for: the first was run by the build session on his "go", the second by him. There is no unexplained call. The live call passed, with TLS verification on, from the network this laptop was on at the time.
- `messages.create` accepts `output_config.effort` (low, medium, high, xhigh, max), a per-request `timeout` and `system`. `models.retrieve` returns `max_input_tokens`, `max_tokens` and `capabilities`.
- The typed exceptions (400, 401, 403, 404, 429, 5xx, connection, timeout) exist and map as described in the gateway.
- The SDK takes its credential from an explicit `api_key` over ambient `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`, `ANTHROPIC_PROFILE` and federation variables. **This was incomplete.** Review found that `ANTHROPIC_CUSTOM_HEADERS` is merged after the credential and could replace it and add headers. The gateway now hides every `ANTHROPIC_*` variable while the SDK builds its client, and also fixes `base_url`.
- The installed client sends the explicit key as `Authorization: Bearer`, not `x-api-key`. The live call confirmed the API accepts it.
- The bundled SDK documentation describes the 1.x line; 2.12.0 is current on PyPI and depends on `httpx2`.
- **Verified live:** the key's organisation can use `claude-sonnet-5-5`. The Models API reports `max_input_tokens` 1,000,000 and `max_tokens` 128,000, and lists `image_input`, `pdf_input` and `structured_outputs` as supported. Thinking types `adaptive` and `between_tools` are supported; `enabled` and `disabled` are not. The chat call returned `end_turn` with 19 input and 5 output tokens in 2,368 ms.
- **Not verified, still open for M3:** the structured output and vision input call forms themselves. The capabilities are reported as supported, but no call using them was made.

## 4. Observed for M3 (no M0 effect)
- Spec 02 section 4.6 has no row for `stop_reason: refusal`. The gateway raises kind `refusal` and logs it. The SDK documentation recommends server-side fallbacks for Sonnet 5.5; whether to use them is an M3 decision.
- Prompt IDs read `p03.extract_steps` in section 4.2 and `p3.extract_steps` in the run record example in section 4.4.

## 5. Needed from Nethaji
Confirm the "no line" reading of AIS-20 in section 2 and update specs 00 and 02 to match.
