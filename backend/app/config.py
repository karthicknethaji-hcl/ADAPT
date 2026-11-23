"""Settings loaded from the environment file (spec 02 AIS-02, AIS-04; spec 00 section 6).

Rules this module enforces:
- The API key is a SecretStr, so it never appears in a repr, a dump or an error message. It must be
  one line of printable characters: a key with a control character or a space inside is refused,
  because such text can reach an error message in a form that redaction does not recognise.
- Nothing reads the real .env by accident. `Settings()` and `load_settings()` read the process
  environment only; a file is read only when a caller passes one, and only the entry points
  (app.main's `app` and the smoke script) pass ENV_FILE. As a tripwire, setting
  BLUEPRINT_FORBID_REAL_ENV makes any attempt to read the real .env a ConfigError. Tests set it,
  and so must any review or probe session.
- A key in the shell that differs from the key in the env file is a ConfigError, not a silent pick.
  For every other variable the file wins over the shell, and a variable missing from the file falls
  back to the shell.
- The proxy and the CA bundle for the Anthropic connection are explicit settings (ANTHROPIC_PROXY,
  ANTHROPIC_CA_BUNDLE). The gateway ignores ambient proxy and certificate variables.
- APP_HOST must be 127.0.0.1 (FND-14, USR-05). The launcher (`python -m app`) passes the validated
  host and port to uvicorn itself, so a --host flag or UVICORN_HOST cannot move the listener.
  Starting uvicorn directly still bypasses this check: the loopback guard then refuses
  non-loopback requests, but the socket still binds.
- FRONTEND_ORIGIN must be one http or https origin with no wildcard, path or credentials, because
  it becomes the single allowed CORS origin.
- Relative paths resolve against the repository root, not the working directory.
- A missing model name or key is not invented. The gateway reports it when a call needs it.
"""

import logging
import os
from pathlib import Path
from typing import Final, Literal
from urllib.parse import SplitResult, urlsplit

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import (
    BaseSettings,
    DotEnvSettingsSource,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

TaskKind = Literal["generate", "extract", "chat"]

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
REAL_ENV_FILE: Final[Path] = REPO_ROOT / ".env"
# What the entry points read. A name, so tests can point it at a file that does not exist.
ENV_FILE: Final[Path] = REAL_ENV_FILE
FORBID_REAL_ENV_VARIABLE: Final = "BLUEPRINT_FORBID_REAL_ENV"
# A way to run the app against another data folder (a rehearsal on a copy, a scale run) that nothing
# in `.env` can undo. DATA_DIR in the environment does NOT do this: the environment file is read
# before the process environment (see settings_customise_sources), so a DATA_DIR in `.env` wins.
# The M9 rehearsal found that the app had quietly opened the real data folder. The call log moves
# with the data, so a rehearsal never writes into the real log either.
DATA_DIR_OVERRIDE_VARIABLE: Final = "DATA_DIR_OVERRIDE"
LOOPBACK_HOST: Final = "127.0.0.1"
# "utf-8-sig" reads UTF-8 with or without a byte-order mark. Windows PowerShell 5.1 adds the mark
# when it writes with -Encoding utf8, and a file that starts with it would otherwise lose its
# first variable.
ENV_FILE_ENCODING: Final = "utf-8-sig"


class ConfigError(Exception):
    """The environment file or environment holds an invalid value.

    The message names the variables at fault and never repeats a value, so it is safe to print.
    """


def proxy_host_port(url: str) -> str:
    """The host and port of a proxy URL, with any user:password dropped. Safe to print."""
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port
    except ValueError:
        return "(unreadable, withheld)"
    if not host:
        return "(no host, withheld)"
    shown = f"[{host}]" if ":" in host else host  # an IPv6 address needs brackets
    return f"{shown}:{port}" if port else shown


DEFAULT_PORTS: Final = {"http": 80, "https": 443}


def _canonical_origin(parts: SplitResult) -> str:
    """The origin as a browser writes it in an Origin header: lowercase scheme and host. The guard
    compares the header with the configured value as plain text, so a value written any other way
    would refuse every request that carries an Origin. (A default port is checked separately: a
    browser leaves it out.)"""
    host = parts.hostname or ""
    shown = f"[{host}]" if ":" in host else host
    port = "" if parts.port is None else f":{parts.port}"
    return f"{parts.scheme}://{shown}{port}"


class Settings(BaseSettings):
    """Every setting in .env.example. Names match the environment variables, case-insensitively."""

    model_config = SettingsConfigDict(
        env_file_encoding=ENV_FILE_ENCODING,
        env_ignore_empty=True,  # "NAME=" in the file means "not set"
        extra="ignore",
    )

    # --- Anthropic API ---
    anthropic_api_key: SecretStr | None = None
    anthropic_model_generate: str | None = None
    anthropic_model_extract: str | None = None
    anthropic_model_chat: str | None = None
    anthropic_timeout_seconds_generate: float = Field(default=120, gt=0)
    anthropic_timeout_seconds_extract: float = Field(default=180, gt=0)
    anthropic_timeout_seconds_chat: float = Field(default=60, gt=0)
    anthropic_max_retries: int = Field(default=2, ge=0, le=10)
    # The longest the gateway waits before a retry. A Retry-After above it stops the retrying.
    anthropic_retry_wait_max_seconds: float = Field(default=30, gt=0, le=300)
    # The connection to the Anthropic API. Unset means the default: a direct connection that
    # trusts the operating system certificate store. The URL may carry credentials, so it is secret.
    anthropic_proxy: SecretStr | None = None
    anthropic_ca_bundle: Path | None = None
    # Optional call-log fields (AIS-22). None is logged as "Not recorded".
    anthropic_org_label: str | None = None
    anthropic_key_alias: str | None = None
    training_use_blocked_confirmed: bool | None = None

    # --- App ---
    app_host: str = LOOPBACK_HOST
    app_port: int = Field(default=8000, ge=1, le=65535)
    frontend_origin: str = "http://localhost:5173"
    data_dir: Path = Path("data")
    prompt_dir: Path = Path("prompts")
    llm_call_log: Path = Path("data/logs/llm_calls.jsonl")

    # --- Demo and data handling ---
    demo_data_dir: Path = Path("engagements/basf-ptw")
    live_ai_enabled: bool = False  # fails closed: live calls need LIVE_AI_ENABLED=true
    live_ai_on_reference_data: bool = False  # read here, used from M3 (needs initiative context)
    # Discover (M5, R1): lets AI calls run on sources that are not in the synthetic allow-list. It
    # records no clearance; see backend/discover/guard.py. Fails closed.
    live_ai_on_non_synthetic_data: bool = False
    # How many model calls the batch stage of the roles, rules and RACI extraction may make at once.
    # 1 runs them one at a time. The engine lowers it by itself when the API pushes back.
    extract_concurrency: int = Field(default=4, ge=1, le=16)
    # How many model calls the Discover analysis (the evidence units and the page
    # transcriptions) may make at once. 1 runs them one at a time, as before 23 Nov 2026.
    # Raised only after the equivalence tests and the ramp test (docs/checks/
    # performance-implementation-plan.md). The API limits of the key were read on 23 Nov
    # 2026 (2,000,000 output tokens a minute), so they do not bound this number.
    discover_concurrency: int = Field(default=1, ge=1, le=16)
    # How many batches of the fit-gap (the requirement text, the classification) and the reading
    # of the target documents may be asked at once. 1 asks them one after another. The rate
    # limits of the key (23 Nov 2026: 2,000,000 output tokens a minute) do not bound it.
    design_concurrency: int = Field(default=1, ge=1, le=16)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        # Earlier sources win. The default order puts the process environment before the file.
        return (init_settings, dotenv_settings, env_settings, file_secret_settings)

    @field_validator("anthropic_api_key")
    @classmethod
    def _key_is_one_clean_line(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        text = value.get_secret_value().strip()  # a trailing newline from a paste is harmless
        if not text or not text.isascii() or not text.isprintable() or " " in text:
            raise ValueError(
                "must be one line of printable characters with no spaces or control characters"
            )
        return SecretStr(text)

    @field_validator("anthropic_proxy")
    @classmethod
    def _proxy_is_a_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None:
            return None
        text = value.get_secret_value().strip()
        try:
            parts = urlsplit(text)
            ok = parts.scheme in ("http", "https") and bool(parts.hostname)
            _ = parts.port  # raises ValueError for a port that is not a number in range
        except ValueError:
            ok = False
        if not ok:
            raise ValueError("must be a URL such as http://host:port")
        return SecretStr(text)

    @field_validator("anthropic_ca_bundle")
    @classmethod
    def _ca_bundle_relative_to_repo_root(cls, value: Path | None) -> Path | None:
        if value is None or value.is_absolute():
            return value
        return REPO_ROOT / value

    @field_validator("frontend_origin")
    @classmethod
    def _frontend_origin_is_one_origin(cls, value: str) -> str:
        try:
            parts = urlsplit(value)
            _ = parts.port  # raises ValueError for a port that is not a number in range
            ok = (
                parts.scheme in ("http", "https")
                and bool(parts.hostname)
                and "*" not in value
                and parts.path == ""
                and not parts.query
                and not parts.fragment
                and parts.username is None
                and parts.password is None
                and parts.port != DEFAULT_PORTS.get(parts.scheme)
                and value == _canonical_origin(parts)
            )
        except ValueError:
            ok = False
        if not ok:
            raise ValueError(
                "must be one origin written the way a browser sends it, such as "
                "http://localhost:5173: lowercase, no default port (:80 or :443), "
                "no wildcard, path or credentials"
            )
        return value

    @field_validator("app_host")
    @classmethod
    def _loopback_only(cls, value: str) -> str:
        if value != LOOPBACK_HOST:
            raise ValueError(
                f"must be {LOOPBACK_HOST}. The app has no authentication, "
                "so it refuses to listen on any other address"
            )
        return value

    @field_validator("data_dir", "prompt_dir", "llm_call_log", "demo_data_dir")
    @classmethod
    def _relative_to_repo_root(cls, value: Path) -> Path:
        return value if value.is_absolute() else REPO_ROOT / value


def _refuse_the_real_env_file_if_forbidden(env_file: Path | None) -> None:
    if env_file is None or not os.environ.get(FORBID_REAL_ENV_VARIABLE):
        return
    if env_file.resolve() == REAL_ENV_FILE.resolve():
        raise ConfigError(
            f"Reading the real .env is switched off in this process ({FORBID_REAL_ENV_VARIABLE} "
            "is set)."
        )


def _file_values(env_file: Path) -> dict[str, object]:
    """The variables the env file defines, keyed by setting name. Empty values are left out."""
    source = DotEnvSettingsSource(
        Settings,
        env_file=env_file,
        env_file_encoding=ENV_FILE_ENCODING,
        env_ignore_empty=True,
    )
    return dict(source())


def configured_data_dir(env_file: Path | None = None, *, honour_override: bool = True) -> Path:
    """The data folder the app would use: DATA_DIR_OVERRIDE if the process environment sets it (M9),
    else DATA_DIR from the process environment, else from the env file, else the default, made
    absolute against the repository root as the settings do. With `honour_override=False` it is the
    REAL folder the settings name: the one a dev script must refuse to write into.

    Nothing else is validated, so a tool that only needs to know which folder is the real one (the
    dev seed script refuses to write there) can ask while other settings are unfinished. The real
    .env is refused when the tripwire is set, like load_settings."""
    _refuse_the_real_env_file_if_forbidden(env_file)
    if honour_override:
        override = os.environ.get(DATA_DIR_OVERRIDE_VARIABLE, "").strip()
        if override:
            folder = Path(override)
            return folder if folder.is_absolute() else REPO_ROOT / folder
    value: object = os.environ.get("DATA_DIR", "").strip()
    if not value and env_file is not None and env_file.is_file():
        value = _file_values(env_file).get("data_dir")
    path = Path(str(value)) if value else Path(str(Settings.model_fields["data_dir"].default))
    return path if path.is_absolute() else REPO_ROOT / path


def _refuse_a_key_that_disagrees(env_file: Path | None) -> None:
    """A shell key that differs from the file's key is refused, never silently picked."""
    if env_file is None or not env_file.is_file():
        return
    shell_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    file_key = _file_values(env_file).get("anthropic_api_key")
    if shell_key and file_key is not None and str(file_key).strip() != shell_key:
        raise ConfigError(
            "ANTHROPIC_API_KEY is set in the shell and differs from the one in the environment "
            "file. Unset the shell variable, or make the two match."
        )


def _with_data_dir_override(settings: Settings) -> Settings:
    """Use the folder DATA_DIR_OVERRIDE names, if the process environment sets it, for the data and
    for the call log. A relative path is relative to the repository root, like the other paths."""
    raw = os.environ.get(DATA_DIR_OVERRIDE_VARIABLE, "").strip()
    if not raw:
        return settings
    folder = Path(raw)
    folder = folder if folder.is_absolute() else REPO_ROOT / folder
    logging.getLogger(__name__).warning(
        "The data folder is overridden by %s: using %s, not the one in the settings.",
        DATA_DIR_OVERRIDE_VARIABLE,
        folder.name,
    )
    return settings.model_copy(
        update={"data_dir": folder, "llm_call_log": folder / "logs" / "llm_calls.jsonl"}
    )


def load_settings(env_file: Path | None = None) -> Settings:
    """Load settings from the process environment and, if one is given, an environment file.

    Pass ENV_FILE to use the real .env. With no file the process environment alone is read, so a
    caller that forgets the argument cannot open the real .env by accident.
    """
    problems: list[str]
    try:
        _refuse_the_real_env_file_if_forbidden(env_file)
        _refuse_a_key_that_disagrees(env_file)
        return _with_data_dir_override(Settings(_env_file=env_file))
    except UnicodeDecodeError:
        problems = [
            "The environment file is not UTF-8 text. Windows PowerShell 5.1 writes UTF-16 when "
            "you redirect with >. Save the file as UTF-8"
        ]
    except ValidationError as exc:
        # Build the message from the variable name and the rule only. pydantic's own text
        # repeats the offending input, which could be the API key.
        problems = [
            f"{str(error['loc'][0]).upper()}: {error['msg']}" if error["loc"] else error["msg"]
            for error in exc.errors(include_input=False, include_url=False)
        ]
    raise ConfigError("Invalid configuration. " + "; ".join(problems)) from None


def describe_key_source(settings: Settings, env_file: Path | None) -> str:
    """Where the API key came from, for display. Never the key itself."""
    if settings.anthropic_api_key is None:
        return "not set"
    _refuse_the_real_env_file_if_forbidden(env_file)
    if (
        env_file is not None
        and env_file.is_file()
        and "anthropic_api_key" in _file_values(env_file)
    ):
        return "the environment file"
    return "the process environment"
