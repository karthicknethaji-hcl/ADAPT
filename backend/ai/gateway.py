"""The Anthropic gateway: the only module in the project that imports the SDK (spec 02 AIS-01).

What it guarantees (M0 scope; M3 adds task pipelines, verifiers, run records and the retry policy):
- The key comes from configuration only, is held as a SecretStr and is passed explicitly. The SDK
  also reads ambient ANTHROPIC_* variables (ANTHROPIC_CUSTOM_HEADERS, ANTHROPIC_PROFILE and others)
  even when a key is passed, so every ANTHROPIC_* variable is removed from the process environment
  while the client is built, then restored (AIS-02, AIS-04).
- Requests go to one fixed base URL, https://api.anthropic.com. Redirects are never followed, so a
  prompt cannot be re-sent to another host. Certificate verification is never turned off.
- LIVE_AI_ENABLED must be true, or the gateway refuses before sending anything.
- Every call that reaches the API writes one call-log line, success or failure (AIS-20), including a
  reply that is not a usable message. If the line cannot be written, the reply is withheld (kind
  log_failed): spec 02 allows no model output without a log entry. Errors raised before sending
  (config, disabled) write no line, because no call was made.
- Anything that goes wrong after a request is sent becomes a GatewayError, so no other module sees
  SDK types or raw exceptions. The message names what failed and whether a retry makes sense
  (spec 02 section 4.6).
- Text from the server goes into an error message only as the error type and message fields, cut to
  300 characters and redacted. No key, prompt or reply text is logged or placed in a message.
- SDK debug logging is pinned to WARNING: ANTHROPIC_LOG=debug would log full request bodies.

Not yet controlled (an M3 decision): ambient proxy and certificate variables (HTTPS_PROXY,
SSL_CERT_FILE and similar) are still honoured by the HTTP library.
"""

import contextlib
import json
import logging
import os
import threading
import time
from collections.abc import Iterator
from typing import Final, Literal

import anthropic
import httpx2
from pydantic import BaseModel, ConfigDict, Field, JsonValue

from ai.call_log import (
    LOCAL_ACTOR,
    NOT_RECORDED,
    CallLog,
    CallLogEntry,
    NotRecorded,
    OrgAndKeyAlias,
    TokenUsage,
    canonical_hash,
    utc_timestamp,
)
from app.config import Settings, TaskKind

logger = logging.getLogger(__name__)

ANTHROPIC_API_BASE_URL: Final = "https://api.anthropic.com"
MAX_DETAIL_CHARS: Final = 300

Effort = Literal["low", "medium", "high", "xhigh", "max"]
ErrorKind = Literal[
    "config",  # a setting the call needs is missing; nothing was sent
    "disabled",  # LIVE_AI_ENABLED is not true; nothing was sent
    "authentication",  # HTTP 401
    "permission",  # HTTP 403
    "model_unavailable",  # HTTP 404: wrong model string, or not available to this key's org
    "bad_request",  # HTTP 400, 413, 422
    "rate_limited",  # HTTP 429
    "server",  # HTTP 5xx, including 529 overloaded
    "connection",  # no response: network, proxy or TLS failure
    "timeout",  # no response within the configured time
    "refusal",  # the model declined (stop_reason refusal)
    "truncated",  # the reply stopped at max_tokens
    "log_failed",  # the call went through but its log line could not be written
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


class GatewayResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    text: str
    stop_reason: str
    model_served: str
    input_tokens: int
    output_tokens: int
    request_id: str
    latency_ms: int


class ModelInfo(BaseModel):
    """What the Models API returns for one model string. Capabilities are kept as returned."""

    model_config = ConfigDict(frozen=True)

    id: str
    display_name: str
    max_input_tokens: int | None
    max_tokens: int | None
    capabilities: JsonValue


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
    ) -> None:
        super().__init__(message)
        self.kind: ErrorKind = kind
        self.message = message
        self.retryable = retryable
        self.status_code = status_code
        self.request_id = request_id


class _Reply(BaseModel):
    """The parts of a model reply the gateway uses, checked to be present and well typed."""

    model_config = ConfigDict(frozen=True)

    text: str
    tokens: TokenUsage
    stop_reason: str | None
    model_served: str
    request_id: str


class Gateway:
    def __init__(
        self,
        settings: Settings,
        *,
        call_log: CallLog | None = None,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._call_log = call_log if call_log is not None else CallLog(settings.llm_call_log)
        self._transport = transport  # a test seam: a fake transport. The client settings stay ours
        self._client: anthropic.Anthropic | None = None

    @property
    def call_log(self) -> CallLog:
        return self._call_log

    def complete(self, request: GatewayRequest) -> GatewayResult:
        """Send one prompt. Returns the reply, or raises GatewayError. Logs every call sent."""
        self._require_live()
        model = self._model_for(request.task_kind)
        client = self._get_client()
        started = time.monotonic()
        sent = self._send(client, request, model)
        latency_ms = int((time.monotonic() - started) * 1000)

        reply: _Reply | None = None
        if isinstance(sent, GatewayError):
            failure: GatewayError | None = sent
        else:
            read = self._read(sent)
            if isinstance(read, GatewayError):
                failure = read
            else:
                reply = read
                failure = self._reply_problem(reply, request.max_tokens)

        # Raise only here, outside every except block: an SDK exception holds the request headers,
        # including the key, and must never end up as __context__ of what we raise.
        log_failure = self._record(request, model, reply, failure)
        if failure is not None:
            raise failure
        if log_failure is not None:
            raise log_failure
        if reply is None:  # cannot happen: a missing reply always carries a failure
            raise GatewayError("unexpected", "No reply was produced.")
        return GatewayResult(
            text=reply.text,
            stop_reason=str(reply.stop_reason),
            model_served=reply.model_served,
            input_tokens=reply.tokens.input_tokens,
            output_tokens=reply.tokens.output_tokens,
            request_id=reply.request_id,
            latency_ms=latency_ms,
        )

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

    # --- sending and reading ---

    def _send(
        self, client: anthropic.Anthropic, request: GatewayRequest, model: str
    ) -> anthropic.types.Message | GatewayError:
        try:
            return client.messages.create(
                model=model,
                max_tokens=request.max_tokens,
                messages=[{"role": "user", "content": request.user_text}],
                system=request.system if request.system is not None else anthropic.omit,
                output_config=(
                    {"effort": request.effort} if request.effort is not None else anthropic.omit
                ),
                timeout=self._timeout_for(request.task_kind),
            )
        except anthropic.APIError as exc:
            return self._translate(exc)
        except Exception as exc:  # anything else after sending still becomes a logged GatewayError
            return self._unexpected(exc)

    def _lookup(self, client: anthropic.Anthropic, name: str) -> ModelInfo | GatewayError:
        try:
            info = client.models.retrieve(
                name, timeout=self._settings.anthropic_timeout_seconds_chat
            )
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

    def _read(self, message: object) -> _Reply | GatewayError:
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
            served = message.model
            if not isinstance(served, str):
                raise TypeError("model")
            return _Reply(
                text=text,
                tokens=TokenUsage(
                    input_tokens=message.usage.input_tokens,
                    output_tokens=message.usage.output_tokens,
                ),
                stop_reason=message.stop_reason,
                model_served=served,
                request_id=message._request_id or NOT_RECORDED,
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
            key = self._settings.anthropic_api_key
            if key is None:
                raise GatewayError(
                    "config", "ANTHROPIC_API_KEY is not set in the environment file."
                )
            # follow_redirects=False: never re-send a prompt to a host the server names.
            http_client = anthropic.DefaultHttpxClient(
                follow_redirects=False, transport=self._transport
            )
            with _without_ambient_sdk_settings():
                self._client = anthropic.Anthropic(
                    api_key=key.get_secret_value(),
                    base_url=ANTHROPIC_API_BASE_URL,
                    max_retries=self._settings.anthropic_max_retries,
                    http_client=http_client,
                )
        return self._client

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

    def _timeout_for(self, kind: TaskKind) -> float:
        seconds = {
            "generate": self._settings.anthropic_timeout_seconds_generate,
            "extract": self._settings.anthropic_timeout_seconds_extract,
            "chat": self._settings.anthropic_timeout_seconds_chat,
        }
        return seconds[kind]

    # --- errors ---

    def _redact(self, text: str) -> str:
        key = self._settings.anthropic_api_key
        secret = key.get_secret_value() if key is not None else ""
        return text.replace(secret, "[redacted]") if secret else text

    @staticmethod
    def _shorten(text: str) -> str:
        if len(text) <= MAX_DETAIL_CHARS:
            return text
        return text[: MAX_DETAIL_CHARS - 3] + "..."

    def _describe_cause(self, exc: anthropic.APIError) -> str:
        """The root cause as the SDK wrapped it, for example the TLS or proxy error."""
        root: BaseException = exc
        while root.__cause__ is not None:
            root = root.__cause__
        if root is exc:
            return self._shorten(self._redact(exc.message))
        return f"{type(root).__name__}: {self._shorten(self._redact(str(root)))}"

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
        return self._shorten(self._redact(": ".join(parts)))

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

    def _from_status(self, exc: anthropic.APIStatusError) -> GatewayError:
        status = exc.status_code
        request_id = exc.request_id
        detail = self._api_detail(exc)

        def error(kind: ErrorKind, summary: str, *, retryable: bool = False) -> GatewayError:
            return GatewayError(
                kind,
                f"{summary} (HTTP {status}): {detail}",
                retryable=retryable,
                status_code=status,
                request_id=request_id,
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
        return GatewayError(
            "unexpected", f"Unexpected stop_reason: {stop_reason}.", request_id=request_id
        )

    # --- call log ---

    def _record(
        self,
        request: GatewayRequest,
        model: str,
        reply: _Reply | None,
        failure: GatewayError | None,
    ) -> GatewayError | None:
        """Write the call-log line. Returns a log_failed error if it could not be written."""
        if reply is not None:
            request_id: str | None = reply.request_id
        else:
            request_id = failure.request_id if failure is not None else None
        try:
            self._write_log(request, model, reply, failure, request_id)
        except OSError as exc:
            logger.error(
                "The call log %s could not be written: %s.",
                self._call_log.path,
                type(exc).__name__,
            )
            return GatewayError(
                "log_failed",
                f"The call went through, but the call log could not be written "
                f"({type(exc).__name__}), so the reply was withheld: spec 02 allows no model "
                f"output without a log line. Check that {self._call_log.path.parent} is writable.",
                request_id=request_id,
            )
        return None

    def _write_log(
        self,
        request: GatewayRequest,
        model: str,
        reply: _Reply | None,
        failure: GatewayError | None,
        request_id: str | None,
    ) -> None:
        sent: JsonValue = {
            "system": request.system,
            "messages": [{"role": "user", "content": request.user_text}],
        }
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
            )
        )
