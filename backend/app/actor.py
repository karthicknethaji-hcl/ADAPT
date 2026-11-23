"""The single implicit local user (spec 08 USR-01, USR-03, USR-06; spec 01 FND-14).

There is no login and no user table in v1. Every change is recorded against this one actor. This
module is the only place that defines it; everything else imports it.

USR-01 asks for the local user's initials, name and role, and no spec or seed document gives them.
"Local user" and "LU" were approved by Nethaji for M1 (change request
2026-11-21-m1-foundation-spec-gaps, item 7). On 23 Nov 2026 he asked for his own name instead,
with the role "Discovery consultant", shortened to "Consultant" the same day (change UIR-10, in
2026-11-23-ui-refinements-consolidated-spec). They are dummy display values: constants, not read
from the operating system, and not an identity. There is still no sign-in, and the actor's ID in
every record stays `local`.
"""

from typing import Final

from pydantic import BaseModel, ConfigDict

# The fixed actor ID recorded in call logs, history entries, reviewed_by and owner fields.
LOCAL_ACTOR: Final = "local"
LOCAL_DISPLAY_NAME: Final = "Karthick Nethaji"
LOCAL_INITIALS: Final = "KN"
LOCAL_ROLE: Final = "Consultant"


class Actor(BaseModel):
    """What the account menu shows (USR-01): who is working, by name, initials and role.

    The role is null when none is recorded; the screen then says "Not recorded".
    """

    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    initials: str
    role: str | None = None


def local_actor() -> Actor:
    return Actor(id=LOCAL_ACTOR, name=LOCAL_DISPLAY_NAME, initials=LOCAL_INITIALS, role=LOCAL_ROLE)
