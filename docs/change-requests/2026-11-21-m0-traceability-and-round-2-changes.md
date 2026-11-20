# Change request: traceability wording, corrections and the second round of M0 changes

**Date:** 21 Nov 2026 | **Milestone:** M0 | **Raised by:** Claude Code | **Specs affected:** 01 (FND-14, S-F6), 02 (AIS-03, AIS-20, AIS-22), 08 (USR-05, U3)
**Status:** Written after Nethaji's second instruction. It supersedes the status wording in the earlier M0 change requests wherever they differ. No spec was edited. The earlier change requests were corrected once in place (commit `0cefc20`, a new commit, not an amend); this round is in new files only.

## 1. Traceability after M0

| ID | Status | What is built | The gap |
|---|---|---|---|
| FND-14 | **PARTIAL** | The config loader refuses an `APP_HOST` other than 127.0.0.1 | The repository interface, JSON files, uploads folder and the actor on every change are M1. The loopback check is not enforced against a `--host` flag or `UVICORN_HOST` |
| USR-05 | **PARTIAL** | The loader refuses a non-loopback `APP_HOST` and says no authentication exists; tested at `load_settings`, at `create_app()` and at the `app` entry point | `uvicorn app.main:app --host 0.0.0.0` bypasses the check, and so does the `UVICORN_HOST` variable. uvicorn takes the host from the flag or that variable, not from `APP_HOST`. The M1 launcher closes this |
| AIS-03 | **PARTIAL** | Task kind, timeout and retry count come from configuration | The retries are the SDK's defaults: HTTP 408, 409, 429 and every 5xx, plus an `x-should-retry` response header obeyed in both directions. Spec 02 section 4.6 itself requires the rate-limit retry that AIS-03 omits, so the two disagree. Wall time can exceed timeout x (retries + 1) because timeouts apply per phase; not measured. There is no policy of our own |
| AIS-20 | Built | One hashes-only line per call that reached the API, success or failure. A failure after sending, such as an HTML page answering 200, also writes a line. The log is checked for writability before sending | "Every call" is read as every call that reached the API. Errors raised before sending (config, disabled, log unwritable) write no line, and say so with `log_status` "not_attempted" |
| AIS-22 | **PARTIAL** | Org label, key alias and the training flag are read from configuration and written to the log | All three are unset in `.env`, so the log reads "Not recorded" for them until Nethaji sets them. The code never sets the training flag to true |
| S-F6 scenario 3 | **PARTIAL** | See USR-05 | No test starts a server |

## 2. Corrections to earlier statements

- **Host binding.** "Listens on 127.0.0.1 only" is **S-F6 scenario 3** in spec 01, not U3. Story U3 in spec 08 is: given the host is set to 0.0.0.0, when the backend starts, it refuses to start and says no authentication exists. That is met when the host comes from `APP_HOST`. `UVICORN_HOST` bypasses the check as well as `--host`. `APP_PORT` is read and validated but has no effect, because uvicorn takes the port from the command line.
- **SDK retries.** The SDK also retries 408 and obeys `x-should-retry`.
- **Live calls.** The log holds two smoke calls, both accounted for. The first was run by the build session on Nethaji's "go" (`req_011ChEmCVL88ooAAYWnFKLEC`); the second he ran himself (`req_011ChEmR5n9SNcPdrgYWsWXV`). No call is unexplained.
- **Commit messages.** Not rewritten. `5ff4d36` lists FND-14 without PARTIAL; `99a7629` reads as if AIS-20 were PARTIAL. The statuses above are the correct ones.

## 3. What changed in this round

| Finding or instruction | Change | Commit |
|---|---|---|
| L5 | `create_app()` with no settings reads the process environment only. The `app` attribute and the smoke script are the only entry points that pass the real `.env`, and a structural test fails if another backend file names it. The tripwire `BLUEPRINT_FORBID_REAL_ENV` turns any attempt to read the real `.env` into a `ConfigError`; the tests set it, and any review or probe session must set it too | `f01e841` |
| M6, **changed** | A key in the shell that differs from the key in `.env` is a `ConfigError` naming the variable and neither value. This replaces the earlier decision that the file silently wins. For every other variable the file still wins over the shell | `f01e841` |
| M3 outcome | `ANTHROPIC_PROXY` and `ANTHROPIC_CA_BUNDLE` are explicit optional settings. See the network-path change request | `f01e841`, `bd582b3` |
| H2, M4, M6 together | The HTTP client is built from an allow-list with `trust_env=False`. Every `ANTHROPIC_*` variable is hidden from the SDK by prefix while it builds, which covers custom headers, profile, base URL and key without a list of names. The SDK's log level is pinned | `bd582b3` |
| H1, **changed** | The call log is checked for writability before anything is sent (error kind `log_unwritable`). If the write fails after a reply, the reply is returned with `log_status` "failed" and is never discarded; a failed call raises its own error marked "failed". This replaces the earlier decision to withhold the reply, and the kind `log_failed` is gone | `bd582b3` |
| M1 | The key is refused at load if it holds a control character or a space. Redaction also covers the backslash-, JSON- and repr-escaped forms of the key and of the proxy URL and its password | `f01e841`, `bd582b3` |
| Smoke output | Prints "Proxy in use", "Certificate trust" and "Certificate verification" only when read back from the client; "TLS verification is on" is gone | `bd582b3` |
| M7 | Already anchored with `./data`, `./reference` and `./engagements` | `dd246f0` |

Two details found by the new tests are worth keeping. The proxy is a separate mount on the client, so reading the default transport said "direct" while a proxy was in use; the summary now asks the client which transport serves the API URL. And a proxy mount takes priority over a fake transport, so a test that set both would have reached the network; the proxy password redaction is tested on the redaction function instead.

## 4. The `.env` incident, exact commands

A reviewer's scratch script `probe8.py` ended with these two lines, run in the scratchpad against the project:

```python
import app.main as m
print(type(m.app).__name__, m.app is m.app)
```

At that time `m.app` built the app with `create_app()`, which called `load_settings()` with the real `.env` as its default. Every other probe used `Settings(_env_file=None)` or a temporary file. The reviewer reports the line printed only a type name and an identity check, consistent with its finding that `m.app is m.app` was false; the raw output was not seen. The cause is fixed (section 3, L5), and the tripwire makes a repeat an error.

## 5. Needs your decision

1. **Prettier:** default is M1, with the style check and the frontend test stack. The M0 scope was "tsc and ESLint only".
2. **AIS-20 "no line" reading:** default is that every call that reached the API writes a line, failures included, and an error raised before anything is sent writes none.
3. **`httpx2`:** see the unspecified-decisions change request.
