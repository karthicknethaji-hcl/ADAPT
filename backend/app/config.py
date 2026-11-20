"""Settings loaded from the environment file (spec 02 AIS-02, AIS-04; spec 00 section 6).

Rules this module enforces:
- The API key is a SecretStr, so it never appears in a repr, a dump or an error message.
- APP_HOST must be 127.0.0.1 (FND-14, USR-05). This is the config-level check only. A --host
  flag given to uvicorn on the command line bypasses it; M1 adds a launcher that closes that gap.
- Relative paths resolve against the repository root, not the working directory.
- A missing model name or key is not invented. The gateway reports it when a call needs it.
"""

from pathlib import Path
from typing import Final, Literal

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

TaskKind = Literal["generate", "extract", "chat"]

REPO_ROOT: Final[Path] = Path(__file__).resolve().parents[2]
ENV_FILE: Final[Path] = REPO_ROOT / ".env"
LOOPBACK_HOST: Final = "127.0.0.1"


class ConfigError(Exception):
    """The environment file or environment holds an invalid value.

    The message names the variables at fault and never repeats a value, so it is safe to print.
    """


class Settings(BaseSettings):
    """Every setting in .env.example. Names match the environment variables, case-insensitively."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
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


def load_settings(env_file: Path | None = ENV_FILE) -> Settings:
    """Load settings from the environment and the env file. Pass None to skip the file."""
    try:
        return Settings(_env_file=env_file)
    except ValidationError as exc:
        # Build the message from the variable name and the rule only. pydantic's own text
        # repeats the offending input, which could be the API key.
        problems = [
            f"{str(error['loc'][0]).upper()}: {error['msg']}" if error["loc"] else error["msg"]
            for error in exc.errors(include_input=False, include_url=False)
        ]
    raise ConfigError("Invalid configuration. " + "; ".join(problems)) from None
