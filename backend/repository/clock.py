"""The clock the repository and the review rules use, as a function so tests can fix it."""

from collections.abc import Callable
from datetime import UTC, datetime

Clock = Callable[[], str]


def utc_now() -> str:
    """UTC ISO-8601 with milliseconds and a Z suffix, the same form as the call log."""
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
