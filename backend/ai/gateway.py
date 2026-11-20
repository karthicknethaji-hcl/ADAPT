"""The Anthropic gateway: the only module in the project that imports the SDK (spec 02 AIS-01).

What it guarantees (M0 scope; M3 adds task pipelines, verifiers, run records and the retry policy):
- The key comes from configuration only, is held as a SecretStr and is passed explicitly. Ambient
  ANTHROPIC_AUTH_TOKEN, ANTHROPIC_BASE_URL and profile settings cannot replace it (AIS-02, AIS-04).
- Requests go to one fixed base URL, https://api.anthropic.com. TLS verification is never touched.
- LIVE_AI_ENABLED must be true, or the gateway refuses before sending anything.
- Every call that reaches the API writes one call-log line, success or failure (AIS-20). Errors
  raised before sending (config, disabled) write none, because no call was made.
- SDK errors are translated into GatewayError, so no other module sees SDK types. The message names
  what failed and whether a retry makes sense (spec 02 section 4.6).
- No key, prompt or reply text is logged or placed in an error message.
"""

import json
import time
from typing import Final, Literal

import anthropic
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

ANTHROPIC_API_BASE_URL: Final = "https://api.anthropic.com"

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
    "unexpected",  # anything else
]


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


class Gateway:
    def __init__(
        self,
        settings: Settings,
        *,
        call_log: CallLog | None = None,
        http_client: anthropic.DefaultHttpxClient | None = None,
    ) -> None:
        self._settings = settings
        self._call_log = call_log if call_log is not None else CallLog(settings.llm_call_log)
        self._http_client = http_client  # a test seam: a client with a fake transport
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
        try:
            message = client.messages.create(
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
            error = self._translate(exc)
            self._log(request, model, status="error", error=error, tokens=None, text=None)
            raise error from None  # the SDK exception holds request headers, so it is not chained

        latency_ms = int((time.monotonic() - started) * 1000)
        text = "".join(block.text for block in message.content if block.type == "text")
        request_id = message._request_id or NOT_RECORDED
        tokens = TokenUsage(
            input_tokens=message.usage.input_tokens, output_tokens=message.usage.output_tokens
        )
        problem = self._stop_problem(message.stop_reason, request.max_tokens, request_id)
        self._log(
            request,
            message.model,
            status="ok" if problem is None else "error",
            error=problem,
            tokens=tokens,
            text=text,
            request_id=request_id,
        )
        if problem is not None:
            raise problem
        return GatewayResult(
            text=text,
            stop_reason=str(message.stop_reason),
            model_served=message.model,
            input_tokens=tokens.input_tokens,
            output_tokens=tokens.output_tokens,
            request_id=request_id,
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
            try:
                info = client.models.retrieve(
                    name, timeout=self._settings.anthropic_timeout_seconds_chat
                )
            except anthropic.APIError as exc:
                raise self._translate(exc) from None
            capabilities: JsonValue = (
                json.loads(info.capabilities.to_json()) if info.capabilities is not None else None
            )
            found.append(
                ModelInfo(
                    id=info.id,
                    display_name=info.display_name,
                    max_input_tokens=info.max_input_tokens,
                    max_tokens=info.max_tokens,
                    capabilities=capabilities,
                )
            )
        return found

    # --- configuration ---

    def _require_live(self) -> None:
        if not self._settings.live_ai_enabled:
            raise GatewayError(
                "disabled",
                "Live AI is switched off. Set LIVE_AI_ENABLED=true in the environment file "
                "to allow model calls.",
            )

    def _get_client(self) -> anthropic.Anthropic:
        if self._client is None:
            key = self._settings.anthropic_api_key
            if key is None:
                raise GatewayError(
                    "config", "ANTHROPIC_API_KEY is not set in the environment file."
                )
            self._client = anthropic.Anthropic(
                api_key=key.get_secret_value(),
                base_url=ANTHROPIC_API_BASE_URL,
                max_retries=self._settings.anthropic_max_retries,
                http_client=self._http_client,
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

    def _describe_cause(self, exc: anthropic.APIError) -> str:
        """The root cause as the SDK wrapped it, for example the TLS or proxy error."""
        root: BaseException = exc
        while root.__cause__ is not None:
            root = root.__cause__
        if root is exc:
            return self._redact(exc.message)
        return f"{type(root).__name__}: {self._redact(str(root))}"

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
        return GatewayError("unexpected", f"{type(exc).__name__}: {self._redact(exc.message)}")

    def _from_status(self, exc: anthropic.APIStatusError) -> GatewayError:
        status = exc.status_code
        request_id = exc.request_id
        detail = self._redact(exc.message)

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

    def _log(
        self,
        request: GatewayRequest,
        model: str,
        *,
        status: Literal["ok", "error"],
        error: GatewayError | None,
        tokens: TokenUsage | None,
        text: str | None,
        request_id: str | None = None,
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
                model=model,
                prompt_id=request.prompt_id,
                prompt_version=request.prompt_version,
                input_hash=canonical_hash(sent),
                output_hash=canonical_hash({"text": text}) if text is not None else NOT_RECORDED,
                tokens=tokens if tokens is not None else NOT_RECORDED,
                cost=NOT_RECORDED,
                org_and_key_alias=OrgAndKeyAlias(
                    org=self._settings.anthropic_org_label or NOT_RECORDED,
                    key_alias=self._settings.anthropic_key_alias or NOT_RECORDED,
                ),
                training_use_blocked_confirmed=confirmed,
                status=status,
                error_type=error.kind if error is not None else NOT_RECORDED,
                request_id=request_id or (error.request_id if error else None) or NOT_RECORDED,
            )
        )
