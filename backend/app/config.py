"""Settings loaded from the environment file (spec 02 AIS-02, AIS-04; spec 00 section 6).

Rules this module enforces:
- The API key is a SecretStr, so it never appears in a repr, a dump or an error message. It must be
  one line of printable characters: a key with a control character or a space inside is refused,
  because such text can reach an error message in a form that redaction does not recognise.
- The environment file wins over the process environment. Otherwise a key already set in the shell
  would silently replace the key in .env while the org label and training flag still came from .env.
  A variable missing from the file still falls back to the process environment.
- Nothing reads the real .env by accident: `Settings()` reads the process environment only, and
  `load_settings()` reads a file only when it is given one (callers pass ENV_FILE).
- APP_HOST must be 127.0.0.1 (FND-14, USR-05). This is the config-level check only. A --host flag
  or the UVICORN_HOST variable given to uvicorn bypasses it; M1 adds a launcher to close that gap.
- Relative paths resolve against the repository root, not the working directory.
- A missing model name or key is not invented. The gateway reports it when a call needs it.
"""

from pathlib import Path
from typing import Final, Literal

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import (
    BaseSettings,
    DotEnvSettingsSource,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

TaskKind = Literal["generate", "extract", "chat"]

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
ENV_FILE: Final[Path] = REPO_ROOT / ".env"
LOOPBACK_HOST: Final = "127.0.0.1"
# "utf-8-sig" reads UTF-8 with or without a byte-order mark. Windows PowerShell 5.1 adds the mark
# when it writes with -Encoding utf8, and a file that starts with it would otherwise lose its
# first variable.
ENV_FILE_ENCODING: Final = "utf-8-sig"


class ConfigError(Exception):
    """The environment file or environment holds an invalid value.

    The message names the variables at fault and never repeats a value, so it is safe to print.
    """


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


def load_settings(env_file: Path | None = None) -> Settings:
    """Load settings from the process environment and, if one is given, an environment file.

    Pass ENV_FILE to use the real .env. With no file the process environment alone is read, so a
    caller that forgets the argument cannot open the real .env by accident.
    """
    problems: list[str]
    try:
        return Settings(_env_file=env_file)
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
    if env_file is not None and env_file.is_file():
        file_values = DotEnvSettingsSource(
            Settings,
            env_file=env_file,
            env_file_encoding=ENV_FILE_ENCODING,
            env_ignore_empty=True,
        )()
        if "anthropic_api_key" in file_values:
            return "the environment file"
    return "the process environment"
