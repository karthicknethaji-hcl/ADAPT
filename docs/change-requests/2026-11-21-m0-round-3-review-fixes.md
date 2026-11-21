# Change request: second re-review of M0, every finding fixed

**Date:** 21 Nov 2026 | **Milestone:** M0 | **Raised by:** Claude Code | **Specs affected:** 02 (AIS-01, AIS-02, AIS-04, AIS-20, sections 4.5, 4.6, 4.9)
**Status:** All ten findings and the nits of the second re-review of `gateway.py` and `call_log.py` are fixed, in commit `2b45d8b` on `m0-bootstrap`, on Nethaji's instruction "fix all the issues". No spec was edited. Status wording is unchanged from the round-2 change request: AIS-03, AIS-22, USR-05 and FND-14 are PARTIAL, with the gaps named there.

## 1. Findings and fixes

| Finding | What was wrong | Fix |
|---|---|---|
| H-1 | A lone surrogate in a logged field (a server `model`, a caller's `stage` or `unit`) made `complete()` raise a raw `UnicodeEncodeError`, with no log line and the paid reply lost | The call log writes it as a JSON escape (the line stays valid and parses back to the same value). A write error of either kind, `OSError` or `ValueError`, is reported as `log_status` "failed". `GatewayRequest` refuses text that cannot be written as UTF-8, before any call is attempted |
| M-2 | The model name, the `request-id` header and an unexpected `stop_reason` reached messages, the log and the result unbounded and unredacted | The model name and request id are kept only as short plain identifiers (letters, digits and `. _ : / @ -`, up to 200 characters) that do not contain the key; otherwise they read "Not recorded". `stop_reason` text is redacted, cleaned and cut. The same applies to the request id on an error reply |
| L-6 | Server text kept newlines, escape codes and lone surrogates | Every piece of server text shown is redacted, then non-printable characters (including surrogates) become spaces, then it is cut to 300 characters |
| M-1 | With an `https://` proxy, the TLS hop to the proxy built its own context and read `SSL_CERT_FILE` and `SSL_CERT_DIR`, and ignored `ANTHROPIC_CA_BUNDLE` | The proxy is created with the same SSL context as the API connection. An `http://` proxy gets none, because httpcore refuses one. `describe_network()` now states how the proxy hop is protected |
| M-3 | Passing `transport=None` made the SDK skip its own transport setup, so TCP keepalive was lost. Omitting the key would have brought the shell's proxies back, because the SDK mounts them itself | The gateway builds an explicit `HTTPTransport` with `trust_env=False`, the proxy, the verify context, the SDK's connection limits and a copy of the SDK's keepalive options. A test pins the exact arguments passed to the SDK client |
| L-1 | The connect timeout was the whole task time | `Timeout(task time, connect=min(10 s, task time))` |
| L-2 | A changed private attribute made `describe_network()` raise | It returns unconfirmed fields instead |
| L-3 | Racing threads each built a client and dropped the rest | One client per gateway, built under a lock. The window in which `ANTHROPIC_*` variables are hidden is now documented: a fraction of a millisecond, once per gateway |
| L-4 | A torn last log line swallowed the next record; U+0085, U+2028 and U+2029 split one record under `splitlines()` | If the file does not end in a newline the next record starts on a new line. The three characters are written as escapes |
| L-5 | Redaction missed the percent-decoded proxy password and its Basic auth form | Both are added |

Nits fixed: an IPv6 proxy is shown with brackets (`[::1]:8080`); a NUL byte in the CA bundle path is a config error; all `CallLog` objects share one lock; OpenTelemetry tracing is switched off with `open_telemetry=False`, which the SDK documents; a request that cannot be encoded can no longer be logged as a call, because it is refused first.

The tests number 135. Twenty-four are new, one for each finding and each nit.

## 2. Decisions made that no spec states (proposals, as in the earlier change request)

- The model name and request id in the log are "Not recorded" unless they are plain identifiers. A server that sends something else loses those two fields, not the reply.
- `GatewayRequest` refuses text with a lone surrogate. Prompts read from files cannot contain one.
- The connect timeout is at most 10 seconds. The read timeout stays the per-task value.
- The gateway owns the HTTP transport, and so copies the SDK's keepalive options and connection limits. When the SDK changes them, the copies do not follow.
- The SDK's OpenTelemetry tracing is off.
- `NetworkSummary` has a `proxy_tls` line, which the smoke script prints when it is confirmed.

## 3. Not changed, and why

- The SDK's default retries (AIS-03 PARTIAL), the fixed base URL and the GET-only CORS setting are as in the earlier change requests.
- The hidden-variable window cannot be removed while the SDK reads `ANTHROPIC_CUSTOM_HEADERS` in its constructor. It is small and now documented.

## 4. A process hazard: two sessions share one working directory

While this round was being fixed, the main working directory was found on branch `m1a-backend-foundation`, not `m0-bootstrap`. A separate M1 session had switched it and had uncommitted edits in `gateway.py`, `call_log.py`, `config.py` and `main.py`, plus new files (`launcher.py`, `actor.py`, `loopback_guard.py`, `synced_folder.py` and a test). One commit of that session, `9852355`, is on the M1 branch.

To avoid editing a tree another session was changing, and to avoid committing M0 work to the M1 branch, the fixes above were made in a separate git worktree of `m0-bootstrap`, then committed there. The worktree has been removed. Consequences:
- `m0-bootstrap` is now ahead of the point where `m1a-backend-foundation` branched. The M1 branch needs this commit merged in.
- Expect conflicts in the import blocks of `gateway.py` and `call_log.py`: the M1 session moved `LOCAL_ACTOR` from `ai.call_log` to `app.actor`, and this commit still imports it from `ai.call_log`. Keep the M1 import. The rest of this commit does not touch those lines.
- The M1 session's new test that only the gateway imports a network module will accept this commit, because `socket`, `ssl` and `httpx2` are imported only in `gateway.py`.
- The live smoke call has not been re-run on this code: the real `.env` lives in the main working directory, which holds the M1 branch and its changes.
- Before the next milestone starts, decide which session owns the working directory, or give each session its own worktree.

## 5. Needs your decision

1. Where the live smoke call should be re-run on the fixed code, and when. It needs a checkout of `m0-bootstrap` next to the real `.env`, or the M1 branch after the merge.
2. How the two sessions should share the repository from here.
3. The earlier open items: Prettier now or in M1, the `httpx2` pin, and the AIS-20 reading.
