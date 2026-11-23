"""The Anthropic gateway: the only module in the project that imports the SDK (spec 02 AIS-01).

What it guarantees:
- The HTTP transport is built here from an allow-list, not from the shell. Its inputs are the fixed
  base URL and the optional ANTHROPIC_PROXY and ANTHROPIC_CA_BUNDLE settings. The transport and the
  client use trust_env=False, so HTTPS_PROXY, ALL_PROXY, SSL_CERT_FILE, netrc and the like are
  ignored, including for the TLS hop to an https:// proxy. With no setting the connection is direct
  and trusts the operating system certificate store, which is what the library does by default on
  Windows. The SDK's own keepalive socket options are copied, because passing a transport makes
  the SDK skip its own transport setup. describe_network() reads back what is really used.
- The SDK reads ambient ANTHROPIC_* variables (custom headers, profile, base URL, key) even when a
  key is passed, so every variable that starts with ANTHROPIC_ is removed from the process
  environment while the SDK client is built, then restored. That takes a fraction of a millisecond
  and happens once per gateway; another thread reading those variables at that moment would see
  them missing. The SDK's log level, which it takes from ANTHROPIC_LOG, is pinned to WARNING, and
  its OpenTelemetry tracing is switched off (AIS-02, AIS-04).
- Redirects are never followed, so a prompt cannot be re-sent to another host.
- LIVE_AI_ENABLED must be true, or the gateway refuses before sending anything.
- The call log is checked for writability BEFORE anything is sent (kind log_unwritable). Every
  attempt that reaches the API then writes one line, success or failure (AIS-20), including a reply
  that is not a usable message. If that write fails after a reply, the reply is still returned, with
  log_status "failed"; it is never discarded. Errors raised before sending write no line.
- The retry policy is this module's own (spec 02 AIS-03, section 4.6); the SDK's retrying is off.
  A timeout, a lost connection, a server error (5xx, including overload) and a rate limit are
  retried, up to ANTHROPIC_MAX_RETRIES more times. The wait is the server's Retry-After when it
  sends one, else 2, 4, 8 seconds and so on, never more than ANTHROPIC_RETRY_WAIT_MAX_SECONDS. A
  Retry-After longer than that stops the retrying instead of cutting the wait short. Nothing else
  is retried: a refusal, a reply cut at max_tokens, a bad request, a rejected key, a wrong model.
  The wait can be ended by the caller (a Cancel), and it makes no call while it waits.
- A reply can be asked for in a JSON schema (structured output). The API accepts only part of JSON
  Schema, so the schema sent is a reduced copy (reduce_schema); the full schema is checked on the
  reply by the verifier library (AIS-07), not here. An image is sent as base64 before the text.
- Anything that goes wrong after a request is sent becomes a GatewayError, so no other module sees
  SDK types or raw exceptions. The message names what failed and whether a retry makes sense
  (spec 02 section 4.6).
- Everything the server sends is treated as untrusted. Error text enters a message only as the
  error type and message fields. The model name and the request id are kept only if they are short
  plain identifiers that do not contain the key, and read "Not recorded" otherwise. Server text is
  redacted, stripped of control characters and lone surrogates, and cut to 300 characters. No key,
  proxy credential, prompt or reply text is logged or placed in a message.
"""

import base64
import contextlib
import hashlib
import json
import logging
import math
import os
import re
import socket
import ssl
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Final, Literal
from urllib.parse import unquote, urlsplit

import anthropic
import httpx2
from anthropic.types import ImageBlockParam, OutputConfigParam, TextBlockParam
from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator, model_validator

from ai.admission import Admission
from ai.call_log import (
    NOT_RECORDED,
    CallLog,
    CallLogEntry,
    NotRecorded,
    OrgAndKeyAlias,
    TokenUsage,
    canonical_hash,
    utc_timestamp,
)
from app.actor import LOCAL_ACTOR
from app.config import Settings, TaskKind

logger = logging.getLogger(__name__)

ANTHROPIC_API_BASE_URL: Final = "https://api.anthropic.com"
MAX_DETAIL_CHARS: Final = 300
CONNECT_TIMEOUT_SECONDS: Final = 10.0  # the SDK's own default is 5; the read timeout is per task
RETRY_BASE_SECONDS: Final = 2.0  # the first wait; each later wait doubles
WAIT_SLICE_SECONDS: Final = 0.25  # a wait is made in slices this long, so Cancel is heard
# The API takes an image of up to 10 MB as base64, which is about 7.5 MB of file. Refused earlier.
MAX_IMAGE_BYTES: Final = 7_000_000
MAX_IMAGES: Final = 20
# The Messages API refuses a request over 32 MB, and images travel as base64, a third larger than
# the files. 20 MB of files is about 26.7 MB sent, which leaves room for the prompt text. Without a
# total, 20 images of 7 MB each would be refused by the API after the call was already counted.
MAX_TOTAL_IMAGE_BYTES: Final = 20_000_000
# A model name or request id is kept only if it looks like one. Anything else is "Not recorded".
_PLAIN_IDENTIFIER: Final = re.compile(r"[A-Za-z0-9._:/@-]{1,200}")

# The rate-limit headers the log keeps (performance work, 23 Nov 2026): the name without the
# prefix, and only a short plain value. The server controls these, so anything else is dropped.
_RATE_LIMIT_PREFIX: Final = "anthropic-ratelimit-"
_RATE_LIMIT_VALUE: Final = re.compile(r"[A-Za-z0-9._:+/ -]{1,64}")
MAX_RATE_LIMIT_HEADERS: Final = 16

Effort = Literal["low", "medium", "high", "xhigh", "max"]
LogStatus = Literal["not_attempted", "written", "failed"]
ErrorKind = Literal[
    "config",  # a setting the call needs is missing or unusable; nothing was sent
    "disabled",  # LIVE_AI_ENABLED is not true; nothing was sent
    "log_unwritable",  # the call log cannot be written; nothing was sent
    "authentication",  # HTTP 401
    "permission",  # HTTP 403
    "model_unavailable",  # HTTP 404: wrong model string, or not available to this key's org
    "bad_request",  # HTTP 400, 413, 422
    "rate_limited",  # HTTP 429
    "server",  # HTTP 5xx, including 529 overloaded
    "connection",  # no response: network, proxy or TLS failure
    "timeout",  # no response within the configured time
    "cancelled",  # the caller cancelled while the gateway waited to retry; no call was made
    "refusal",  # the model declined (stop_reason refusal)
    "truncated",  # the reply stopped at max_tokens
    "unexpected",  # anything else, including a reply that is not a usable message
]

_SDK_LOGGERS: Final = ("anthropic", "httpx2")
_ENV_LOCK = threading.Lock()


def _quiet_sdk_loggers() -> None:
    """Keep the SDK's loggers at WARNING. At DEBUG they print whole request bodies."""
    for name in _SDK_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)


_quiet_sdk_loggers()  # the SDK sets these loggers from ANTHROPIC_LOG when it is imported


@contextlib.contextmanager
def _without_ambient_sdk_settings() -> Iterator[None]:
    """Hide every ANTHROPIC_* variable from the SDK while it builds a client, then restore them."""
    with _ENV_LOCK:
        saved = {
            name: value
            for name, value in os.environ.items()
            if name.upper().startswith("ANTHROPIC_")
        }
        for name in saved:
            del os.environ[name]
        try:
            yield
        finally:
            os.environ.update(saved)


def _keepalive_options() -> list[tuple[int, int, int | bool]]:
    """TCP keepalive socket options, copied from the SDK's own default transport.

    The SDK applies these only when it builds the transport itself. Without them a long call
    across a firewall that drops idle flows can die silently and end as a read timeout.
    """
    options: list[tuple[int, int, int | bool]] = [(socket.SOL_SOCKET, socket.SO_KEEPALIVE, True)]
    interval = getattr(socket, "TCP_KEEPINTVL", None)
    if interval is not None:
        options.append((socket.IPPROTO_TCP, interval, 60))
    elif sys.platform == "darwin":
        options.append((socket.IPPROTO_TCP, getattr(socket, "TCP_KEEPALIVE", 0x10), 60))
    count = getattr(socket, "TCP_KEEPCNT", None)
    if count is not None:
        options.append((socket.IPPROTO_TCP, count, 5))
    idle = getattr(socket, "TCP_KEEPIDLE", None)
    if idle is not None:
        options.append((socket.IPPROTO_TCP, idle, 60))
    return options


def _format_host_port(host: str, port: int | None) -> str:
    shown = f"[{host}]" if ":" in host else host  # an IPv6 address needs brackets
    return f"{shown}:{port}" if port else shown


class ImageInput(BaseModel):
    """One image sent with a prompt, for example a page that has no text layer (AIS-16)."""

    model_config = ConfigDict(frozen=True)

    media_type: Literal["image/jpeg", "image/png", "image/gif", "image/webp"]
    data: bytes = Field(min_length=1, max_length=MAX_IMAGE_BYTES)


class GatewayRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    task_kind: TaskKind
    stage: str
    unit: str | None = None
    prompt_id: str
    prompt_version: int
    system: str | None = None
    user_text: str
    max_tokens: int = Field(gt=0)
    effort: Effort | None = None
    #: The prompt's full output schema. The reply is asked for in a reduced copy of it.
    output_schema: dict[str, JsonValue] | None = None
    images: tuple[ImageInput, ...] = Field(default=(), max_length=MAX_IMAGES)

    @field_validator("stage", "unit", "prompt_id", "system", "user_text")
    @classmethod
    def _text_can_be_written_as_utf8(cls, value: str | None) -> str | None:
        # A lone surrogate cannot be sent or logged. Refuse it here, before any call is attempted.
        if value is not None:
            try:
                value.encode("utf-8")
            except UnicodeEncodeError:
                raise ValueError("must be text that can be written as UTF-8") from None
        return value

    @model_validator(mode="after")
    def _images_fit_in_one_request(self) -> GatewayRequest:
        if sum(len(image.data) for image in self.images) > MAX_TOTAL_IMAGE_BYTES:
            raise ValueError("the images together are too large for one request")
        return self


class GatewayResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str
    stop_reason: str
    model_served: str
    input_tokens: int
    output_tokens: int
    request_id: str
    latency_ms: int
    #: How many calls were made, the first included.
    attempts: int
    # "failed" means the reply is real and returned, but its call-log line could not be written.
    log_status: Literal["written", "failed"]
    #: Tokens written to and read from the prompt cache, when the API reported them.
    cache_creation_input_tokens: int | None = None
    cache_read_input_tokens: int | None = None
    #: The `anthropic-ratelimit-*` headers of the reply (name without the prefix).
    rate_limit: dict[str, str] = Field(default_factory=dict)


class ModelInfo(BaseModel):
    """What the Models API returns for one model string. Capabilities are kept as returned."""

    model_config = ConfigDict(frozen=True)

    id: str
    display_name: str
    max_input_tokens: int | None
    max_tokens: int | None
    capabilities: JsonValue


class NetworkSummary(BaseModel):
    """What the HTTP client will really use, read back from the client. None: not confirmed."""

    model_config = ConfigDict(frozen=True)

    proxy: str | None
    trust: str | None
    verification: str | None
    # How the connection to the proxy itself is protected, when there is a proxy.
    proxy_tls: str | None = None


class GatewayError(Exception):
    """A call failed or could not be made. `message` is safe to show and to log."""

    def __init__(
        self,
        kind: ErrorKind,
        message: str,
        *,
        retryable: bool = False,
        status_code: int | None = None,
        request_id: str | None = None,
        log_status: LogStatus = "not_attempted",
        retry_after: float | None = None,
        attempts: int = 0,
        rate_limit: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.kind: ErrorKind = kind
        self.message = message
        self.retryable = retryable
        self.status_code = status_code
        self.request_id = request_id
        self.log_status: LogStatus = log_status
        #: Seconds the server asked us to wait (Retry-After), when it said.
        self.retry_after = retry_after
        #: How many calls were made before this error was raised (0 when nothing was sent).
        self.attempts = attempts
        #: The rate-limit headers the server sent with the error, when it sent any.
        self.rate_limit: dict[str, str] = rate_limit or {}


class _Reply(BaseModel):
    """The parts of a model reply the gateway uses, checked to be present and well typed."""

    model_config = ConfigDict(frozen=True)

    text: str
    tokens: TokenUsage
    stop_reason: str | None
    model_served: str
    request_id: str
    rate_limit: dict[str, str] = Field(default_factory=dict)


def rate_limit_snapshot(headers: object) -> dict[str, str]:
    """The `anthropic-ratelimit-*` headers as {name without prefix: value}. A header whose value
    is not short and plain is dropped, and at most MAX_RATE_LIMIT_HEADERS are kept. Never raises."""
    try:
        items = list(headers.items())  # type: ignore[attr-defined]
    except AttributeError, TypeError:
        return {}
    found: dict[str, str] = {}
    for name, value in sorted(items, key=lambda pair: str(pair[0])):
        key = str(name).lower()
        if not key.startswith(_RATE_LIMIT_PREFIX) or not isinstance(value, str):
            continue
        short = key[len(_RATE_LIMIT_PREFIX) :]
        if short and _RATE_LIMIT_VALUE.fullmatch(value) and len(found) < MAX_RATE_LIMIT_HEADERS:
            found[short] = value
    return found


def _content(request: GatewayRequest) -> str | list[ImageBlockParam | TextBlockParam]:
    """The user message: the text alone, or the images first and then the text."""
    if not request.images:
        return request.user_text
    blocks: list[ImageBlockParam | TextBlockParam] = [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": image.media_type,
                "data": base64.b64encode(image.data).decode("ascii"),
            },
        }
        for image in request.images
    ]
    blocks.append({"type": "text", "text": request.user_text})
    return blocks


def _retry_after_seconds(exc: anthropic.APIStatusError) -> float | None:
    """The Retry-After header as seconds, if it is a plain non-negative number. A date, a negative
    number, infinity or text is ignored: the server controls this value."""
    try:
        raw = exc.response.headers.get("retry-after")
        seconds = float(raw) if raw is not None else None
    except AttributeError, TypeError, ValueError:
        return None
    if seconds is None or not math.isfinite(seconds) or seconds < 0:
        return None
    return seconds


# What the API refuses in a schema (structured outputs). Removed from the copy that is sent; the
# full schema still checks the reply (AIS-07), so nothing is relaxed in what the product accepts.
_UNSUPPORTED_KEYWORDS: Final = frozenset(
    {
        "$schema",
        "title",
        "minLength",
        "maxLength",
        "minimum",
        "maximum",
        "multipleOf",
        "maxItems",
        "pattern",
        "format",
    }
)
_SCHEMA_MAPS: Final = ("properties", "$defs", "definitions", "patternProperties")
_SCHEMA_VALUES: Final = (
    "items",
    "additionalProperties",
    "anyOf",
    "allOf",
    "oneOf",
    "not",
    "if",
    "then",
    "else",
    "contains",
    "prefixItems",
)


def reduce_schema(schema: JsonValue) -> JsonValue:
    """A copy of a prompt's output schema that the API accepts.

    Removed: keywords the API refuses (_UNSUPPORTED_KEYWORDS), and a minItems above 1 (lowered to
    1). A nullable type such as ["string", "null"] becomes an anyOf of the type and null. Everything
    else is kept: types, enums, required, additionalProperties false. The reply is then checked
    against the FULL schema by the verifier library, so this reduction never loosens what is
    accepted."""
    if isinstance(schema, list):
        return [reduce_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    reduced: dict[str, JsonValue] = {}
    for key, value in schema.items():
        if key in _UNSUPPORTED_KEYWORDS:
            continue
        if key in _SCHEMA_MAPS and isinstance(value, dict):
            reduced[key] = {name: reduce_schema(sub) for name, sub in value.items()}
        elif key in _SCHEMA_VALUES:
            reduced[key] = reduce_schema(value)
        elif key == "minItems" and isinstance(value, int) and value > 1:
            reduced[key] = 1
        else:
            reduced[key] = value
    kinds = reduced.get("type")
    if isinstance(kinds, list) and "null" in kinds:
        others = [kind for kind in kinds if kind != "null"]
        if not others:
            return {"type": "null"}
        branch: dict[str, JsonValue] = {
            k: v for k, v in reduced.items() if k not in ("type", "enum")
        }
        branch["type"] = others[0] if len(others) == 1 else others
        values = reduced.get("enum")
        if isinstance(values, list):
            branch["enum"] = [item for item in values if item is not None]
        return {"anyOf": [branch, {"type": "null"}]}
    return reduced


class Gateway:
    def __init__(
        self,
        settings: Settings,
        *,
        call_log: CallLog | None = None,
        transport: httpx2.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        admission: Admission | None = None,
    ) -> None:
        self._settings = settings
        self._sleep = sleep  # a test seam: no test waits for real
        # One gate for every stage that calls through this gateway (performance work, 23 Nov 2026).
        self._admission = admission if admission is not None else Admission(sleep=sleep)
        self._call_log = call_log if call_log is not None else CallLog(settings.llm_call_log)
        self._transport = transport  # a test seam: a fake transport. The client settings stay ours
        self._client: anthropic.Anthropic | None = None
        self._client_lock = threading.Lock()
        self._http_client: httpx2.Client | None = None
        self._ca_context: ssl.SSLContext | None = None

    @property
    def call_log(self) -> CallLog:
        return self._call_log

    def complete(
        self,
        request: GatewayRequest,
        *,
        run_id: str | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> GatewayResult:
        """Send one prompt, retrying as the policy says. Returns the reply, or raises GatewayError.

        Every attempt that reaches the API writes a call-log line. `run_id` links the lines to a run
        record. `should_stop` is asked between attempts and during a wait; when it says yes the
        gateway stops with kind "cancelled" and makes no further call."""
        self._require_live()
        model = self._model_for(request.task_kind)
        client = self._get_client()
        unwritable = self._log_problem()
        if unwritable is not None:
            raise unwritable  # before anything is sent
        attempt = 0
        own_pause = 0.0
        while True:
            attempt += 1
            # A new request waits while the API has pushed back, for every worker (admission
            # control). A pause this caller already waited out itself is not waited out twice.
            if not self._admission.wait(should_stop, ignore_until=own_pause):
                raise GatewayError(
                    "cancelled",
                    "Stopped before the call was sent. No further call was made.",
                    attempts=attempt - 1,
                )
            outcome = self._attempt(client, request, model, attempt, run_id, should_stop)
            if isinstance(outcome, GatewayResult):
                return outcome
            outcome.attempts = attempt
            wait = self._retry_wait(outcome, attempt)
            if wait is None:
                raise outcome  # raised here, outside every except block: see _attempt
            own_pause = self._admission.pause(wait)
            stopped = self._wait(wait, should_stop)
            if stopped is not None:
                stopped.attempts = attempt
                raise stopped

    def _attempt(
        self,
        client: anthropic.Anthropic,
        request: GatewayRequest,
        model: str,
        attempt: int,
        run_id: str | None,
        should_stop: Callable[[], bool] | None = None,
    ) -> GatewayResult | GatewayError:
        """One call, then one log line. Returns the result or the error; raises nothing."""
        started = time.monotonic()
        sent = self._send(client, request, model, should_stop)
        latency_ms = int((time.monotonic() - started) * 1000)

        reply: _Reply | None = None
        if isinstance(sent, GatewayError):
            failure: GatewayError | None = sent
        else:
            read = self._read(sent[0], sent[1], sent[2])
            if isinstance(read, GatewayError):
                failure = read
            else:
                reply = read
                failure = self._reply_problem(reply, request.max_tokens)

        # An SDK exception holds the request headers, including the key, and must never end up as
        # __context__ of what we raise: _send and _read have already turned it into a GatewayError,
        # and the caller raises that outside every except block.
        # The headers say how much of each budget is left; a nearly empty one slows every worker.
        self._admission.note_headers(self._rate_limit_of(reply, failure))
        log_status = self._record(request, model, reply, failure, attempt, run_id, latency_ms)
        if failure is not None:
            failure.log_status = log_status
            return failure
        if reply is None:  # cannot happen: a missing reply always carries a failure
            return GatewayError("unexpected", "No reply was produced.", log_status=log_status)
        return GatewayResult(
            text=reply.text,
            stop_reason=str(reply.stop_reason),
            model_served=reply.model_served,
            input_tokens=reply.tokens.input_tokens,
            output_tokens=reply.tokens.output_tokens,
            request_id=reply.request_id,
            latency_ms=latency_ms,
            attempts=attempt,
            log_status=log_status,
            cache_creation_input_tokens=reply.tokens.cache_creation_input_tokens,
            cache_read_input_tokens=reply.tokens.cache_read_input_tokens,
            rate_limit=reply.rate_limit,
        )

    def _retry_wait(self, failure: GatewayError, attempt: int) -> float | None:
        """Seconds to wait before the next attempt, or None if there is not to be one."""
        if not failure.retryable or attempt > self._settings.anthropic_max_retries:
            return None
        limit = self._settings.anthropic_retry_wait_max_seconds
        if failure.retry_after is not None:
            # The server said how long. Waiting less would only be refused again, so a wait over
            # the limit ends the retrying and the user retries when they choose.
            return failure.retry_after if failure.retry_after <= limit else None
        return min(RETRY_BASE_SECONDS * 2.0 ** (attempt - 1), limit)

    def _wait(self, seconds: float, should_stop: Callable[[], bool] | None) -> GatewayError | None:
        """Wait in short slices so a Cancel is heard. Returns an error if it was cancelled."""
        remaining = seconds
        while True:
            if should_stop is not None and should_stop():
                return GatewayError(
                    "cancelled", "Stopped while waiting to retry. No further call was made."
                )
            if remaining <= 0:
                return None
            piece = min(remaining, WAIT_SLICE_SECONDS)
            self._sleep(piece)
            remaining -= piece

    def describe_models(self) -> list[ModelInfo]:
        """Look up each distinct configured model string. Uses no tokens; nothing is logged."""
        self._require_live()
        names = sorted(
            {
                name
                for name in (
                    self._settings.anthropic_model_generate,
                    self._settings.anthropic_model_extract,
                    self._settings.anthropic_model_chat,
                )
                if name
            }
        )
        if not names:
            raise GatewayError(
                "config",
                "No model is configured. Set ANTHROPIC_MODEL_GENERATE, ANTHROPIC_MODEL_EXTRACT "
                "and ANTHROPIC_MODEL_CHAT in the environment file.",
            )
        client = self._get_client()
        found: list[ModelInfo] = []
        for name in names:
            looked_up = self._lookup(client, name)
            if isinstance(looked_up, GatewayError):
                raise looked_up
            found.append(looked_up)
        return found

    def describe_network(self) -> NetworkSummary:
        """Read back what the HTTP client will use. A field is None when it cannot be confirmed."""
        self._get_client()
        try:
            return self._read_network()
        except AttributeError, TypeError, ValueError:  # the library's internals changed shape
            return NetworkSummary(proxy=None, trust=None, verification=None)

    def _read_network(self) -> NetworkSummary:
        # Ask the client which transport serves the API URL. It is the transport this gateway
        # built; a fake transport in a test has no connection pool, so nothing is confirmed then.
        route = getattr(self._http_client, "_transport_for_url", None)
        transport = route(httpx2.URL(ANTHROPIC_API_BASE_URL)) if callable(route) else None
        pool = getattr(transport, "_pool", None)
        if pool is None:
            return NetworkSummary(proxy=None, trust=None, verification=None)

        context = getattr(pool, "_ssl_context", None)
        proxy_url = getattr(pool, "_proxy_url", None)
        proxy: str | None = None
        proxy_tls: str | None = None
        if proxy_url is not None:
            proxy = _format_host_port(
                proxy_url.host.decode("ascii", errors="replace"), proxy_url.port
            )
            if proxy_url.scheme == b"https":
                same = context is not None and getattr(pool, "_proxy_ssl_context", None) is context
                proxy_tls = (
                    "https: TLS to the proxy uses the same certificate trust as the API connection"
                    if same
                    else "https: TLS to the proxy does NOT use this gateway's certificate trust"
                )
            else:
                proxy_tls = "http: the connection to the proxy itself is not encrypted"
        elif type(pool).__name__ == "ConnectionPool":
            proxy = "none (direct connection)"

        trust: str | None = None
        verification: str | None = None
        if isinstance(context, ssl.SSLContext):
            enforced = context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
            verification = (
                "certificates required and hostname checked"
                if enforced
                else "NOT FULLY ENFORCED: certificates or hostname are not both checked"
            )
            if context is self._ca_context:
                trust = f"CA bundle file {self._settings.anthropic_ca_bundle}"
            elif type(context).__module__.split(".")[0] == "truststore":
                trust = "operating system certificate store (truststore)"
            else:
                trust = f"library default ({type(context).__name__})"
        return NetworkSummary(
            proxy=proxy, trust=trust, verification=verification, proxy_tls=proxy_tls
        )

    # --- sending and reading ---

    def _send(
        self,
        client: anthropic.Anthropic,
        request: GatewayRequest,
        model: str,
        should_stop: Callable[[], bool] | None = None,
    ) -> tuple[anthropic.types.Message, dict[str, str], str | None] | GatewayError:
        """Ask the model and read the reply as a stream (23 Nov 2026).

        A reply of 15,000 tokens takes minutes. Sent as one answer, the connection is silent all
        that time, and on 23 Nov 2026 two calls that ran past about 3 minutes were ended by the
        path to the API with a server error. A stream keeps data moving, and the read timeout then
        applies between events, not to the whole reply. The reply is still used only once it is
        complete and has passed every check: pieces of it are never used on their own. A Cancel is
        heard between events and closes the stream, so the model stops writing."""
        output_config: OutputConfigParam = {}
        if request.effort is not None:
            output_config["effort"] = request.effort
        if request.output_schema is not None:
            reduced = reduce_schema(request.output_schema)
            assert isinstance(reduced, dict)
            output_config["format"] = {"type": "json_schema", "schema": {**reduced}}
        try:
            with client.messages.stream(
                model=model,
                max_tokens=request.max_tokens,
                messages=[{"role": "user", "content": _content(request)}],
                system=request.system if request.system is not None else anthropic.omit,
                output_config=output_config if output_config else anthropic.omit,
                timeout=self._timeout_for(request.task_kind),
            ) as stream:
                for _event in stream:
                    if should_stop is not None and should_stop():
                        return GatewayError(
                            "cancelled",
                            "Stopped while the model was writing. The reply was not used.",
                        )
                final = stream.get_final_message()
                return final, rate_limit_snapshot(stream.response.headers), stream.request_id
        except anthropic.APIError as exc:
            return self._translate(exc)
        except Exception as exc:  # anything else after sending still becomes a logged GatewayError
            return self._unexpected(exc)

    def _lookup(self, client: anthropic.Anthropic, name: str) -> ModelInfo | GatewayError:
        try:
            info = client.models.retrieve(name, timeout=self._timeout_for("chat"))
        except anthropic.APIError as exc:
            return self._translate(exc)
        except Exception as exc:
            return self._unexpected(exc)
        try:
            capabilities: JsonValue = (
                json.loads(info.capabilities.to_json()) if info.capabilities is not None else None
            )
            return ModelInfo(
                id=info.id,
                display_name=info.display_name,
                max_input_tokens=info.max_input_tokens,
                max_tokens=info.max_tokens,
                capabilities=capabilities,
            )
        except AttributeError, TypeError, ValueError:
            return GatewayError("unexpected", "The model lookup reply is missing fields.")

    def _read(
        self,
        message: object,
        rate_limit: dict[str, str] | None = None,
        request_id: str | None = None,
    ) -> _Reply | GatewayError:
        """Check that the reply is a message with the fields the gateway needs."""
        if not isinstance(message, anthropic.types.Message):
            return GatewayError(
                "unexpected",
                "The API returned something that is not a message, "
                "for example a proxy or login page.",
            )
        try:
            text = "".join(block.text for block in message.content if block.type == "text")
            # A lone surrogate is not valid Unicode and cannot be stored or hashed. Replace it.
            text = text.encode("utf-8", errors="replace").decode("utf-8")
            return _Reply(
                text=text,
                tokens=TokenUsage(
                    input_tokens=message.usage.input_tokens,
                    output_tokens=message.usage.output_tokens,
                    cache_creation_input_tokens=message.usage.cache_creation_input_tokens,
                    cache_read_input_tokens=message.usage.cache_read_input_tokens,
                ),
                stop_reason=message.stop_reason,
                # The server controls these two. Keep them only if they are plain identifiers.
                model_served=self._plain_identifier(message.model) or NOT_RECORDED,
                request_id=self._plain_identifier(request_id) or NOT_RECORDED,
                rate_limit=rate_limit or {},
            )
        except AttributeError, TypeError, ValueError:  # a pydantic ValidationError is a ValueError
            return GatewayError(
                "unexpected", "The API reply is missing fields a message must have."
            )

    def _reply_problem(self, reply: _Reply, max_tokens: int) -> GatewayError | None:
        problem = self._stop_problem(reply.stop_reason, max_tokens, reply.request_id)
        if problem is not None:
            return problem
        if reply.text == "":
            return GatewayError(
                "unexpected", "The model returned no text.", request_id=reply.request_id
            )
        return None

    def _plain_identifier(self, value: object) -> str | None:
        """The value if it is a short plain identifier that does not hold a secret, else None."""
        if not isinstance(value, str) or _PLAIN_IDENTIFIER.fullmatch(value) is None:
            return None
        return value if self._redact(value) == value else None

    # --- configuration ---

    def _require_live(self) -> None:
        if not self._settings.live_ai_enabled:
            raise GatewayError(
                "disabled",
                "Live AI is switched off. Set LIVE_AI_ENABLED=true in the environment file "
                "to allow model calls.",
            )

    def _get_client(self) -> anthropic.Anthropic:
        _quiet_sdk_loggers()
        if self._client is None:
            with self._client_lock:  # one client per gateway, even with racing threads
                if self._client is None:
                    self._client = self._build_client()
        return self._client

    def _build_client(self) -> anthropic.Anthropic:
        key = self._settings.anthropic_api_key
        if key is None:
            raise GatewayError("config", "ANTHROPIC_API_KEY is not set in the environment file.")
        # The transport is always passed. Without one the SDK mounts the shell's proxies itself.
        http_client = anthropic.DefaultHttpxClient(
            transport=self._build_transport(),
            trust_env=False,
            follow_redirects=False,  # never re-send a prompt to a host the server names
        )
        with _without_ambient_sdk_settings():
            client = anthropic.Anthropic(
                api_key=key.get_secret_value(),
                base_url=ANTHROPIC_API_BASE_URL,
                max_retries=0,  # the gateway's own retry policy decides, and logs each attempt
                http_client=http_client,
                open_telemetry=False,  # no tracing of requests, now or if a tracer is installed
            )
        self._http_client = http_client
        return client

    def _build_transport(self) -> httpx2.BaseTransport:
        """The transport, from an allow-list: the settings below and nothing in the shell."""
        if self._transport is not None:
            return self._transport  # the test seam
        ca_bundle = self._settings.anthropic_ca_bundle
        if ca_bundle is not None:
            loaded = self._load_ca_bundle(ca_bundle)
            if isinstance(loaded, GatewayError):
                raise loaded
            self._ca_context = loaded
        # With no bundle this is the library default, the operating system store on Windows. One
        # context is used for the API connection and for the TLS hop to an https:// proxy.
        context = self._ca_context or httpx2.create_ssl_context(verify=True, trust_env=False)
        proxy_setting = self._settings.anthropic_proxy
        proxy: httpx2.Proxy | None = None
        if proxy_setting is not None:
            url = proxy_setting.get_secret_value()
            # httpcore refuses an SSL context for an http:// proxy, so only an https:// one gets it.
            proxy = httpx2.Proxy(
                url, ssl_context=context if urlsplit(url).scheme == "https" else None
            )
        return httpx2.HTTPTransport(
            verify=context,
            trust_env=False,
            proxy=proxy,
            # No connection is kept for the next call. On 22 Nov 2026 every call that started within
            # 5 seconds of the previous one (the keep-alive window) failed at once with "connection"
            # and was retried: the path to the API closes a connection after its reply, and a
            # reused one is dead. A fresh connection costs one handshake per call.
            limits=httpx2.Limits(
                max_connections=anthropic.DEFAULT_CONNECTION_LIMITS.max_connections,
                max_keepalive_connections=0,
            ),
            socket_options=_keepalive_options(),
        )

    @staticmethod
    def _load_ca_bundle(path: Path) -> ssl.SSLContext | GatewayError:
        try:
            return ssl.create_default_context(cafile=str(path))
        except ssl.SSLError, OSError, ValueError:  # ValueError: a NUL byte in the path
            return GatewayError(
                "config",
                "ANTHROPIC_CA_BUNDLE does not point to a readable PEM certificate file.",
            )

    def _log_problem(self) -> GatewayError | None:
        try:
            self._call_log.check_writable()
        except OSError as exc:
            return GatewayError(
                "log_unwritable",
                f"The call log cannot be written ({type(exc).__name__}), so nothing was sent. "
                f"Check that {self._call_log.path.parent} exists and is writable.",
            )
        return None

    def _model_for(self, kind: TaskKind) -> str:
        names = {
            "generate": self._settings.anthropic_model_generate,
            "extract": self._settings.anthropic_model_extract,
            "chat": self._settings.anthropic_model_chat,
        }
        name = names[kind]
        if not name:
            raise GatewayError(
                "config", f"ANTHROPIC_MODEL_{kind.upper()} is not set in the environment file."
            )
        return name

    def _timeout_for(self, kind: TaskKind) -> httpx2.Timeout:
        seconds = {
            "generate": self._settings.anthropic_timeout_seconds_generate,
            "extract": self._settings.anthropic_timeout_seconds_extract,
            "chat": self._settings.anthropic_timeout_seconds_chat,
        }[kind]
        # Read, write and pool wait up to the task's time; connecting gives up much sooner, so a
        # blocked network fails in seconds, not after the full time on every attempt.
        return httpx2.Timeout(seconds, connect=min(CONNECT_TIMEOUT_SECONDS, seconds))

    # --- errors ---

    def _secret_texts(self) -> list[str]:
        """Every text that must never appear in output: the key, the proxy URL and its password,
        in each form a library might print them (raw, percent-decoded, base64 as a Basic header,
        backslash-escaped, JSON-escaped, repr-escaped)."""
        secrets: list[str] = []
        key = self._settings.anthropic_api_key
        if key is not None:
            secrets.append(key.get_secret_value())
        proxy = self._settings.anthropic_proxy
        if proxy is not None:
            url = proxy.get_secret_value()
            secrets.append(url)
            parts = urlsplit(url)
            passwords = {p for p in (parts.password, unquote(parts.password or "")) if p}
            secrets.extend(sorted(passwords))
            if parts.username:
                user = unquote(parts.username)
                for password in sorted(passwords):
                    credentials = f"{user}:{password}".encode()
                    secrets.append(base64.b64encode(credentials).decode("ascii"))
        forms: set[str] = set()
        for secret in secrets:
            forms.add(secret)
            forms.add(secret.encode("unicode_escape").decode("ascii"))
            forms.add(json.dumps(secret)[1:-1])
            forms.add(repr(secret)[1:-1])
        return sorted((form for form in forms if form), key=len, reverse=True)

    def _redact(self, text: str) -> str:
        for secret in self._secret_texts():
            text = text.replace(secret, "[redacted]")
        return text

    @staticmethod
    def _tidy(text: str) -> str:
        """Make server text safe to show: one line, printable characters only, at most 300."""
        cleaned = "".join(character if character.isprintable() else " " for character in text)
        if len(cleaned) <= MAX_DETAIL_CHARS:
            return cleaned
        return cleaned[: MAX_DETAIL_CHARS - 3] + "..."

    def _describe_cause(self, exc: anthropic.APIError) -> str:
        """The root cause as the SDK wrapped it, for example the TLS or proxy error."""
        root: BaseException = exc
        while root.__cause__ is not None:
            root = root.__cause__
        if root is exc:
            return self._tidy(self._redact(exc.message))
        return f"{type(root).__name__}: {self._tidy(self._redact(str(root)))}"

    def _api_detail(self, exc: anthropic.APIStatusError) -> str:
        """Only the error type and message the API sent, never a raw body such as a block page."""
        parts: list[str] = []
        body = exc.body
        if isinstance(body, dict):
            error = body.get("error")
            if isinstance(error, dict):
                parts = [
                    value
                    for field in ("type", "message")
                    if isinstance(value := error.get(field), str)
                ]
        if not parts:
            return "no detail"
        return self._tidy(self._redact(": ".join(parts)))

    def _unexpected(self, exc: Exception) -> GatewayError:
        # The type name only: the text of an unknown exception is not known to be safe to show.
        return GatewayError("unexpected", f"{type(exc).__name__} while calling the API.")

    def _translate(self, exc: anthropic.APIError) -> GatewayError:
        if isinstance(exc, anthropic.APITimeoutError):
            return GatewayError(
                "timeout",
                f"No reply within the configured time. {self._describe_cause(exc)}",
                retryable=True,
            )
        if isinstance(exc, anthropic.APIConnectionError):
            return GatewayError(
                "connection",
                f"Could not reach the API. {self._describe_cause(exc)}",
                retryable=True,
            )
        if isinstance(exc, anthropic.APIStatusError):
            return self._from_status(exc)
        return GatewayError("unexpected", f"{type(exc).__name__} while calling the API.")

    @staticmethod
    def _status_of(exc: anthropic.APIStatusError) -> int:
        """The HTTP status, or the one an error named inside a stream stands for. An overload or
        a rate limit that arrives as an event of an open stream has status 200 on the response."""
        status = exc.status_code
        if status >= 400:
            return status
        body = exc.body
        error = body.get("error") if isinstance(body, dict) else None
        named = (
            error.get("type")
            if isinstance(error, dict)
            else body.get("type")
            if isinstance(body, dict)
            else None
        )
        return {
            "overloaded_error": 529,
            "api_error": 500,
            "rate_limit_error": 429,
            "timeout_error": 504,
        }.get(named if isinstance(named, str) else "", status)

    def _from_status(self, exc: anthropic.APIStatusError) -> GatewayError:
        status = self._status_of(exc)
        request_id = self._plain_identifier(exc.request_id)
        detail = self._api_detail(exc)

        retry_after = _retry_after_seconds(exc)

        def error(kind: ErrorKind, summary: str, *, retryable: bool = False) -> GatewayError:
            return GatewayError(
                kind,
                f"{summary} (HTTP {status}): {detail}",
                retryable=retryable,
                status_code=status,
                request_id=request_id,
                retry_after=retry_after if retryable else None,
                rate_limit=rate_limit_snapshot(getattr(exc.response, "headers", None)),
            )

        if status == 401:
            return error(
                "authentication", "The API rejected the credentials. Check ANTHROPIC_API_KEY"
            )
        if status == 403:
            return error("permission", "The API denied this request")
        if status == 404:
            return error(
                "model_unavailable",
                "Model or endpoint not found. The model string may be wrong, "
                "or not available to this key's organisation",
            )
        if status in (400, 413, 422):
            return error("bad_request", "The API rejected the request")
        if status == 429:
            return error("rate_limited", "Rate limited", retryable=True)
        if status >= 500:
            return error("server", "The API had a server problem", retryable=True)
        return error("unexpected", "Unexpected response")

    def _stop_problem(
        self, stop_reason: str | None, max_tokens: int, request_id: str
    ) -> GatewayError | None:
        if stop_reason == "end_turn":
            return None
        if stop_reason == "refusal":
            return GatewayError(
                "refusal",
                "The model declined the request (stop_reason refusal). No usable reply.",
                request_id=request_id,
            )
        if stop_reason == "max_tokens":
            return GatewayError(
                "truncated",
                f"The reply was cut off at max_tokens ({max_tokens}). It is not complete.",
                request_id=request_id,
            )
        shown = self._tidy(self._redact(str(stop_reason)))  # the server controls this text
        return GatewayError(
            "unexpected", f"Unexpected stop_reason: {shown}.", request_id=request_id
        )

    # --- call log ---

    def _record(
        self,
        request: GatewayRequest,
        model: str,
        reply: _Reply | None,
        failure: GatewayError | None,
        attempt: int,
        run_id: str | None,
        latency_ms: int | None = None,
    ) -> Literal["written", "failed"]:
        """Write the call-log line. Never raises: a failed write is reported as "failed"."""
        if reply is not None:
            request_id: str | None = reply.request_id
        else:
            request_id = failure.request_id if failure is not None else None
        try:
            self._write_log(request, model, reply, failure, request_id, attempt, run_id, latency_ms)
        except OSError, ValueError:  # ValueError covers a field that cannot be encoded
            logger.error("The call log %s could not be written.", self._call_log.path)
            return "failed"
        return "written"

    @staticmethod
    def _rate_limit_of(reply: _Reply | None, failure: GatewayError | None) -> dict[str, str]:
        if reply is not None:
            return reply.rate_limit
        return failure.rate_limit if failure is not None else {}

    def _write_log(
        self,
        request: GatewayRequest,
        model: str,
        reply: _Reply | None,
        failure: GatewayError | None,
        request_id: str | None,
        attempt: int,
        run_id: str | None,
        latency_ms: int | None = None,
    ) -> None:
        sent: dict[str, JsonValue] = {
            "system": request.system,
            "messages": [{"role": "user", "content": request.user_text}],
        }
        # Added only when present, so a request without them hashes as it always did.
        if request.images:
            sent["images"] = [hashlib.sha256(image.data).hexdigest() for image in request.images]
        if request.output_schema is not None:
            sent["schema"] = request.output_schema
        training_flag = self._settings.training_use_blocked_confirmed
        confirmed: bool | NotRecorded = NOT_RECORDED if training_flag is None else training_flag
        self._call_log.append(
            CallLogEntry(
                timestamp=utc_timestamp(),
                user=LOCAL_ACTOR,
                stage=request.stage,
                unit=request.unit or NOT_RECORDED,
                model=reply.model_served if reply is not None else model,
                prompt_id=request.prompt_id,
                prompt_version=request.prompt_version,
                input_hash=canonical_hash(sent),
                output_hash=(
                    canonical_hash({"text": reply.text}) if reply is not None else NOT_RECORDED
                ),
                tokens=reply.tokens if reply is not None else NOT_RECORDED,
                cost=NOT_RECORDED,
                org_and_key_alias=OrgAndKeyAlias(
                    org=self._settings.anthropic_org_label or NOT_RECORDED,
                    key_alias=self._settings.anthropic_key_alias or NOT_RECORDED,
                ),
                training_use_blocked_confirmed=confirmed,
                status="ok" if failure is None else "error",
                error_type=failure.kind if failure is not None else NOT_RECORDED,
                request_id=request_id or NOT_RECORDED,
                attempt=attempt,
                run_id=run_id or NOT_RECORDED,
                latency_ms=latency_ms,
                rate_limit=self._rate_limit_of(reply, failure) or None,
            )
        )
