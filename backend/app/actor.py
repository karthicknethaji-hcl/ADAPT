"""The single implicit local user (spec 08 USR-01, USR-03, USR-06; spec 01 FND-14).

There is no login and no user table in v1. Every change is recorded against this one actor. This
module is the only place that defines it; everything else imports it.

USR-01 asks for the local user's initials and name, and no spec, seed document or earlier decision
gives them. "Local user" and "LU" were approved by Nethaji for M1 (change request
2026-11-21-m1-foundation-spec-gaps, item 7). They are constants, not read from the operating
system, so no real person's name appears on screen or in a record by accident.
"""

from typing import Final

from pydantic import BaseModel, ConfigDict

# The fixed actor ID recorded in call logs, history entries, reviewed_by and owner fields.
LOCAL_ACTOR: Final = "local"
LOCAL_DISPLAY_NAME: Final = "Local user"
LOCAL_INITIALS: Final = "LU"


class Actor(BaseModel):
    """What the account menu shows (USR-01): who is working, by name and initials."""

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    initials: str


def local_actor() -> Actor:
    return Actor(id=LOCAL_ACTOR, name=LOCAL_DISPLAY_NAME, initials=LOCAL_INITIALS)
